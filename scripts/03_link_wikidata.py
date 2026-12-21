"""Phase 4 — link authors and languages to Wikidata, with a human check in the middle.

Run from the repo root (on Windows use .venv\\Scripts\\python):
    .venv/bin/python scripts/03_link_wikidata.py find     # 1. search Wikidata, write the two CSVs
    (a team member checks data/links/author_links.csv and fills in checked_by)
    .venv/bin/python scripts/03_link_wikidata.py build    # 2. write rdf/links_wikidata.ttl

`find`   picks 50 authors (most editions first, all co-authors included), looks the names up on
         Wikidata (exact label or alias via SPARQL, wbsearchentities for any not found) and scores the candidates: is it a human, is the occupation a writer, and
         did the candidate write books whose titles are in OUR data? Only suggests; it links nothing.
         Re-running keeps every row that already has a checked_by.
`build`  writes owl:sameAs ONLY for author rows where a person filled in checked_by.
         Languages are matched by exact ISO 639 code, which identifies a language uniquely.
"""
import re
import sys
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests
from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import OWL, RDF

LIB = Namespace("http://example.org/library#")
SDO = Namespace("https://schema.org/")
WD = Namespace("http://www.wikidata.org/entity/")  # http, not https: this is Wikidata's real entity IRI

API = "https://www.wikidata.org/w/api.php"
SPARQL = "https://query.wikidata.org/sparql"
HEADERS = {"User-Agent": "semantic-library-course-project/1.0 (python-requests)"}

BOOKS = Path("rdf/books.ttl")
AUTHOR_CSV = Path("data/links/author_links.csv")
LANGUAGE_CSV = Path("data/links/language_links.csv")
OUT = Path("rdf/links_wikidata.ttl")

N_AUTHORS = 50
WRITER_WORDS = ("writer", "novelist", "author", "poet", "playwright", "mangaka", "essayist",
                "journalist", "dramaturge", "screenwriter", "economist", "philosopher")


def get(url, params):
    """GET with polite retries (Wikidata answers 429/503 when it is busy)."""
    for attempt in range(5):
        r = requests.get(url, params=params, headers=HEADERS, timeout=60)
        if r.status_code not in (429, 500, 502, 503, 504):
            r.raise_for_status()
            return r.json()
        time.sleep(min(int(r.headers.get("Retry-After", 0) or 0), 30) or 2 ** (attempt + 1))
    r.raise_for_status()


def sparql(query):
    rows = get(SPARQL, {"query": query, "format": "json"})["results"]["bindings"]
    return [{k: v["value"] for k, v in row.items()} for row in rows]


def norm(title):
    """Title key for matching: drop the '(Series #1)' suffix, accents, case and punctuation."""
    title = re.sub(r"\(.*?\)", "", title)
    title = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode().lower()
    return re.sub(r"^(the|a|an) ", "", re.sub(r"[^a-z0-9]+", " ", title).strip())


# ------------------------------------------------------------------------------------ find
def pick_authors(g):
    """Authors as (uri, name, titles): all co-authors, then those with the most editions."""
    authors = []
    coauthors = {a for b in g.subjects(RDF.type, LIB.BookEdition)
                 if len(list(g.objects(b, SDO.author))) > 1 for a in g.objects(b, SDO.author)}
    title = URIRef("http://purl.org/dc/terms/title")
    for a in g.subjects(RDF.type, LIB.Author):
        titles = [str(g.value(b, title)) for b in g.subjects(SDO.author, a)]
        authors.append((a not in coauthors, -len(titles), str(a), str(g.value(a, SDO.name)), titles))
    return [(uri, name, titles) for _, _, uri, name, titles in sorted(authors)[:N_AUTHORS]]


def search(names):
    """Candidate QIDs per name: people whose label or alias is exactly that name (one query for all
    names). The search API is rate-limited, so it is only the fallback for names with no hit."""
    variants = {}  # also try 'Kurt Vonnegut Jr.' without the 'Jr.'
    for name in names:
        for v in {name, re.sub(r",? Jr\.?$", "", name)}:
            variants.setdefault(v, name)
    values = " ".join(f'"{v}"@{lang}' for v in variants for lang in ("en", "mul"))
    found = {name: [] for name in names}
    for r in sparql("""SELECT DISTINCT ?p ?n WHERE { VALUES ?n { %s }
                       ?p rdfs:label|skos:altLabel ?n ; wdt:P31 wd:Q5 }""" % values):
        ids, qid = found[variants[r["n"]]], r["p"].rsplit("/", 1)[-1]
        if qid not in ids:
            ids.append(qid)
    for name in [n for n, ids in found.items() if not ids]:
        hits = get(API, {"action": "wbsearchentities", "search": name, "language": "en",
                         "type": "item", "limit": 7, "format": "json"})["search"]
        found[name] = [h["id"] for h in hits]
        print(f"  no exact name match, used the search API: {name} -> {len(hits)} hits")
    return found


def candidate_facts(qids):
    """Label, description, occupations, dates, citizenship and sitelinks of each human candidate."""
    rows = sparql("""
    SELECT ?p ?label ?desc ?links (MIN(YEAR(?b)) AS ?born) (MIN(YEAR(?d)) AS ?died)
           (GROUP_CONCAT(DISTINCT ?occL; separator="; ") AS ?occ)
           (GROUP_CONCAT(DISTINCT ?cL; separator="; ") AS ?citizenship)
    WHERE { VALUES ?p { %s } ?p wdt:P31 ?type ; wikibase:sitelinks ?links .
      FILTER(?type IN (wd:Q5, wd:Q16334295, wd:Q127843))
      OPTIONAL { ?p rdfs:label ?label FILTER(LANG(?label) = "en") }
      OPTIONAL { ?p schema:description ?desc FILTER(LANG(?desc) = "en") }
      OPTIONAL { ?p wdt:P569 ?b } OPTIONAL { ?p wdt:P570 ?d }
      OPTIONAL { ?p wdt:P106/rdfs:label ?occL FILTER(LANG(?occL) = "en") }
      OPTIONAL { ?p wdt:P27/rdfs:label ?cL FILTER(LANG(?cL) = "en") }
    } GROUP BY ?p ?label ?desc ?links""" % " ".join(f"wd:{q}" for q in qids))
    return {r["p"].rsplit("/", 1)[-1]: r for r in rows}


def candidate_works(qids):
    """Normalised titles of the works Wikidata lists for each candidate (P50 author, P800 notable work)."""
    rows = sparql("""
    SELECT DISTINCT ?p ?t WHERE { VALUES ?p { %s }
      { ?w wdt:P50 ?p } UNION { ?p wdt:P800 ?w }
      ?w rdfs:label ?t FILTER(LANG(?t) IN ("en", "es", "fr", "de", "it", "pt", "mul")) }"""
                  % " ".join(f"wd:{q}" for q in qids))
    works = {}
    for r in rows:
        works.setdefault(r["p"].rsplit("/", 1)[-1], set()).add(norm(r["t"]))
    return works


def title_match(title, works):
    """Same title, or a volume of a series: 'Death Note Vol. 4: Love' matches 'Death Note'."""
    t = norm(title)
    series = re.split(r" (?:vol|volume|tome) \d", t)[0]
    return bool(t) and (t in works or (series != t and series in works))


def is_writer(fact):
    text = f"{fact.get('occ', '')} {fact.get('desc', '')}".lower()
    return any(w in text for w in WRITER_WORDS)


def find_authors(g):
    authors = pick_authors(g)
    by_name = search([name for _, name, _ in authors])
    found = [by_name[name] for _, name, _ in authors]
    with ThreadPoolExecutor(3) as pool:  # a few at a time, to stay polite to Wikidata
        qids = sorted({q for ids in found for q in ids})
        chunks = [qids[i:i + 60] for i in range(0, len(qids), 60)]
        facts = {k: v for part in pool.map(candidate_facts, chunks) for k, v in part.items()}
        writers = [q for q in qids if q in facts and is_writer(facts[q])]
        chunks = [writers[i:i + 15] for i in range(0, len(writers), 15)]
        works = {k: v for part in pool.map(candidate_works, chunks) for k, v in part.items()}

    old = read_checked()
    rows = []
    for (uri, name, titles), ids in zip(authors, found):
        ranked = []
        for q in ids:
            if q in facts and is_writer(facts[q]):
                matches = sorted({t for t in titles if title_match(t, works.get(q, set()))})
                ranked.append((len(matches), int(facts[q]["links"]), q, matches))
        ranked.sort(reverse=True)
        row = {"author_uri": uri, "name": name, "qid": "", "checked_by": "", "confidence": "NO MATCH"}
        if ranked:
            _, _, q, matches = ranked[0]
            f = facts[q]
            rivals = [r for r in ranked[1:] if r[0] > 0]  # another candidate who also wrote our books
            row.update({
                "qid": q,
                "confidence": "high" if matches and not rivals else "CHECK CAREFULLY",
                "wikidata_label": f.get("label", "") or name, "description": f.get("desc", ""),
                "born": f.get("born", ""), "died": f.get("died", ""),
                "citizenship": f.get("citizenship", ""),
                "our_books_found_on_wikidata": " | ".join(matches[:3]),
                "wikidata_url": f"https://www.wikidata.org/wiki/{q}",
                "other_candidates": " | ".join(
                    f"{r[2]} {facts[r[2]].get('desc', '')}" for r in ranked[1:4]),
            })
        row["example_book_in_our_data"] = titles[0]
        rows.append({**row, **old.get(uri, {})})

    df = pd.DataFrame(rows).fillna("")
    AUTHOR_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(AUTHOR_CSV, index=False, encoding="utf-8-sig")  # -sig: Excel then shows accents correctly
    print(f"{AUTHOR_CSV}: {len(df)} authors, {len(qids)} candidates looked at")
    print(df.confidence.value_counts().to_string())


def find_languages(g):
    """ISO 639-1 (P218) for 2-letter codes, ISO 639-3 (P220) for 3-letter ones."""
    langs = {str(c): (str(s), str(g.value(s, URIRef("http://www.w3.org/2000/01/rdf-schema#label"))))
             for s, c in g.subject_objects(LIB.languageCode)}
    values = lambda n: " ".join(f'"{c}"' for c in langs if len(c) == n)
    found = sparql("""
    SELECT DISTINCT ?l ?code ?label WHERE {
      { VALUES ?code { %s } ?l wdt:P218 ?code } UNION { VALUES ?code { %s } ?l wdt:P220 ?code }
      ?l rdfs:label ?label FILTER(LANG(?label) = "en") }""" % (values(2), values(3)))
    rows = []
    for code, (uri, label) in sorted(langs.items()):
        hits = [r for r in found if r["code"] == code]
        same = [r for r in hits if r["label"].lower() == label.lower()]
        best = same if len(same) == 1 else hits
        ok = len(best) == 1
        rows.append({"language_uri": uri, "code": code, "name": label,
                     "qid": best[0]["l"].rsplit("/", 1)[-1] if ok else "",
                     "wikidata_label": best[0]["label"] if ok else "",
                     "checked_by": "exact ISO 639 code match" if ok else "",
                     "all_items_with_this_code": " | ".join(f"{r['l'].rsplit('/', 1)[-1]} {r['label']}" for r in hits)})
    df = pd.DataFrame(rows)
    df.to_csv(LANGUAGE_CSV, index=False, encoding="utf-8-sig")
    print(f"{LANGUAGE_CSV}: {(df.qid != '').sum()} of {len(df)} languages matched")


# ------------------------------------------------------------------------------------ build
def read_csv(path):
    # errors="replace": Excel may re-save in another encoding; the columns we use are plain ASCII
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig", encoding_errors="replace")


def read_checked():
    if not AUTHOR_CSV.exists():
        return {}
    df = read_csv(AUTHOR_CSV)
    return {r["author_uri"]: r for r in df.to_dict("records") if r["checked_by"].strip()}


def build(g):
    authors, languages = read_csv(AUTHOR_CSV), read_csv(LANGUAGE_CSV)
    out = Graph()
    for prefix, ns in [("owl", OWL), ("wd", WD)]:
        out.bind(prefix, ns)
    problems = []
    for df, col, cls in [(authors, "author_uri", LIB.Author), (languages, "language_uri", LIB.Language)]:
        done = df[df.checked_by.str.strip() != ""]
        for uri, qid in zip(done[col].str.strip(), done.qid.str.strip()):
            if not re.fullmatch(r"Q[1-9]\d*", qid):
                problems.append(f"{uri}: '{qid}' is not a QID")
            elif (URIRef(uri), RDF.type, cls) not in g:
                problems.append(f"{uri}: not in {BOOKS}")
            else:
                out.add((URIRef(uri), OWL.sameAs, WD[qid]))
        dup = done[done.qid.duplicated(keep=False)]
        problems += [f"{q}: used for more than one row" for q in dup.qid.unique()]
        print(f"{cls.split('#')[-1]:9s} rows: {len(df)}, checked: {len(done)}, not linked: {len(df) - len(done)}")
    if problems:
        print("PROBLEMS, nothing written:\n  " + "\n  ".join(problems))
        sys.exit(1)
    out.serialize(OUT, format="turtle", encoding="utf-8")
    print(f"{OUT}: {len(out)} owl:sameAs links")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    step = sys.argv[1] if len(sys.argv) > 1 else ""
    if step not in ("find", "build"):
        sys.exit("Usage: 03_link_wikidata.py find | build")
    g = Graph().parse(BOOKS, format="turtle")
    if step == "find":
        find_authors(g)
        find_languages(g)
    else:
        build(g)


if __name__ == "__main__":
    main()
