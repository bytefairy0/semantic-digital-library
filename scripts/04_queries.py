"""Phase 5 — run the 12 competency-question queries and check every answer against an expected result.

Run from the repo root:
    .venv/bin/python scripts/04_queries.py            # all 12 CQs against GraphDB (SPARQLWrapper)
    .venv/bin/python scripts/04_queries.py --local    # CQ1-CQ9 with RDFLib on the Turtle files (no GraphDB)
(Windows: .venv\\Scripts\\python)

Expected answers are computed independently of the RDF, *before* looking at query results:
  CQ1-CQ9   from data/clean/books_clean.csv with pandas (the same rules the ontology encodes)
  CQ10-CQ12 from a direct query to Wikidata for our 50 verified QIDs (data/links/author_links.csv),
            i.e. not through the federated SERVICE call being tested.

Outputs
  report/query_results/cqNN.csv              full result table of each query
  report/phase5_results.md                   CQ | file | expected | actual | PASS/FAIL table for the report
  report/phase5_reasoning_evidence.md        members of each derived class: asserted / GraphDB OWL2-RL / + HermiT
"""
import sys
import time
from pathlib import Path

import pandas as pd
import requests
from rdflib import Graph
from SPARQLWrapper import JSON, SPARQLWrapper

ENDPOINT = "http://localhost:7200/repositories/semantic-library"
HERMIT_GRAPH = "http://example.org/library/graph/hermit-inferences"
WIKIDATA = "https://query.wikidata.org/sparql"
USER_AGENT = "SemanticDigitalLibrary-StudentProject/1.0 (AI311 KRR course project; rdflib/SPARQLWrapper)"
DATA = "http://example.org/library/"
Q = Path("queries")
OUT = Path("report/query_results")

CQ_TYPE = {1: "local", 2: "local", 3: "local", 4: "local", 5: "local", 6: "reasoning", 7: "reasoning",
           8: "reasoning", 9: "local", 10: "federated", 11: "federated", 12: "federated + reasoning"}


# ----------------------------------------------------------------------------- query backends
class GraphDB:
    name = "GraphDB (SPARQLWrapper)"

    def __init__(self):
        self.sw = SPARQLWrapper(ENDPOINT)
        self.sw.setReturnFormat(JSON)
        self.sw.agent = USER_AGENT

    def select(self, query, infer=True):
        self.sw.setQuery(query)
        self.sw.clearParameter("infer")
        self.sw.addParameter("infer", "true" if infer else "false")
        res = self.sw.queryAndConvert()
        cols = res["head"]["vars"]
        return pd.DataFrame([{c: b.get(c, {}).get("value") for c in cols} for b in res["results"]["bindings"]],
                            columns=cols)


class Local:
    name = "RDFLib (local Turtle files)"

    def __init__(self):
        self.g = Graph()
        for f in ["ontology/library.owl", "rdf/books.ttl", "rdf/links_wikidata.ttl", "rdf/inferred_hermit.ttl"]:
            self.g.parse(f)

    def select(self, query, infer=True):
        res = self.g.query(query)
        cols = [str(v) for v in res.vars]
        return pd.DataFrame([{c: (None if v is None else str(v)) for c, v in zip(cols, row)} for row in res],
                            columns=cols)


def wikidata(query):
    r = requests.post(WIKIDATA, data={"query": query}, timeout=120,
                      headers={"Accept": "application/sparql-results+json", "User-Agent": USER_AGENT})
    r.raise_for_status()
    b = r.json()["results"]["bindings"]
    return pd.DataFrame([{k: v["value"] for k, v in row.items()} for row in b])


# ----------------------------------------------------------------------------- expected answers
def load_csv():
    d = pd.read_csv("data/clean/books_clean.csv", dtype=str, keep_default_na=False)
    d["pages"] = d.num_pages.astype(int)
    d["rating"] = d.average_rating.astype(float)
    d["nrat"] = d.ratings_count.astype(int)
    d["edition"] = DATA + "edition/" + d.bookID
    d["authors_list"] = d.verified_authors.str.split("/")
    return d


def expected_answers(d, with_federated):
    """Return {cq: (description, comparable_value)}; comparable_value is compared with the query result."""
    e = {}
    by_author = d.explode("authors_list")
    e[1] = ("editions with author J.K. Rowling",
            set(by_author[by_author.authors_list == "J.K. Rowling"].edition))
    e[2] = ("editions by Gallimard in French",
            set(d[(d.publisher == "Gallimard") & (d.language_code == "fr")].edition))
    n_pub = by_author.groupby("authors_list").publisher.nunique()
    e[3] = ("authors with > 1 publisher", set(n_pub[n_pub > 1].index))
    e[4] = ("editions published in 2000", set(d[d.publication_date.str.startswith("2000")].edition))
    top = d[d.nrat >= 1000].assign(i=d.bookID.astype(int)).sort_values(
        ["rating", "nrat", "i"], ascending=[False, False, True]).head(10)
    e[5] = ("top-10 editions by rating (>= 1,000 ratings), in order", list(top.edition))
    e[6] = ("editions with >= 2 verified authors", set(d[d.authors_list.str.len() >= 2].edition))
    e[7] = ("count of Long (>= 500 p) and Compact (< 500 p) editions",
            {"LongEdition": int((d.pages >= 500).sum()), "CompactEdition": int((d.pages < 500).sum())})
    e[8] = ("editions with rating >= 4.0 and >= 1,000 ratings",
            set(d[(d.rating >= 4.0) & (d.nrat >= 1000)].edition))
    sel = d[d.bookID == "1"].iloc[0]
    same = d[(d.language_code == sel.language_code) & (d.bookID != "1")
             & d.authors_list.apply(lambda a: bool(set(a) & set(sel.authors_list)))]
    e[9] = ("editions sharing an author with edition/1, same language", set(same.edition))

    if with_federated:
        links = pd.read_csv("data/links/author_links.csv", encoding="utf-8-sig")
        links = links[links.checked_by.notna() & (links.checked_by.astype(str).str.strip() != "")]
        qid_to_name = dict(zip(links.qid, links.name))
        values = " ".join(f"wd:{q}" for q in links.qid)
        pre = "PREFIX wd: <http://www.wikidata.org/entity/> PREFIX wdt: <http://www.wikidata.org/prop/direct/> "
        uk = wikidata(pre + f"SELECT DISTINCT ?wd WHERE {{ VALUES ?wd {{ {values} }} ?wd wdt:P27 wd:Q145 }}")
        uk_names = {qid_to_name[u.rsplit("/", 1)[1]] for u in uk.get("wd", [])}
        e[10] = (f"editions by linked UK-citizen authors ({len(uk_names)} authors, direct Wikidata query)",
                 set(by_author[by_author.authors_list.isin(uk_names)].edition))
        aw = wikidata(pre + "PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#> "
                      f"SELECT ?wd (COUNT(DISTINCT ?a) AS ?n) WHERE {{ VALUES ?wd {{ {values} }} ?wd wdt:P166 ?a . "
                      "?a rdfs:label ?l FILTER(LANG(?l) = 'en') } GROUP BY ?wd")
        e[11] = ("linked authors with awards -> number of awards (direct Wikidata query)",
                 {qid_to_name[w.rsplit("/", 1)[1]]: int(n) for w, n in zip(aw.get("wd", []), aw.get("n", []))})
        born = wikidata(pre + f"SELECT DISTINCT ?wd (YEAR(?b) AS ?y) WHERE {{ VALUES ?wd {{ {values} }} ?wd wdt:P569 ?b }}")
        born_names = {qid_to_name[w.rsplit("/", 1)[1]] for w, y in zip(born.get("wd", []), born.get("y", []))
                      if 1900 <= int(y) <= 1950}
        hr = by_author[(by_author.rating >= 4.0) & by_author.authors_list.isin(born_names)]
        e[12] = (f"rating >= 4.0 editions by linked authors born 1900-1950 ({len(born_names)} authors)",
                 set(hr.edition))
    return e


def actual_value(cq, df):
    if cq in (3,):
        return set(df["name"])
    if cq == 5:
        return list(df["edition"])
    if cq == 7:
        return {c.split("#")[1]: int(n) for c, n in zip(df["category"], df["editions"])}
    if cq == 9:
        return set(df["other"])
    if cq == 11:
        return {n: int(c) for n, c in zip(df["name"], df["awards"])}
    return set(df["edition"])


def show(v):
    if isinstance(v, (set, list)):
        return f"{len(v)} rows"
    if isinstance(v, dict) and all(isinstance(x, int) for x in v.values()) and len(v) <= 3:
        return ", ".join(f"{k} {n}" for k, n in v.items())
    if isinstance(v, dict):
        return f"{len(v)} authors, {sum(v.values())} awards"
    return str(v)


# ----------------------------------------------------------------------------- reasoning evidence
DERIVED = ["ShortEdition", "MediumEdition", "LongEdition", "CompactEdition", "HighlyRatedEdition", "PopularEdition",
           "RecommendedEdition", "MultiAuthorEdition", "EnglishEdition", "NonEnglishEdition"]


def reasoning_evidence(db):
    """Two tables for the report.
    1. Derived classes: members asserted in the books graph vs. after adding the HermiT graph.
    2. GraphDB's own OWL2-RL inference, include-inferred OFF vs ON, on things only OWL2-RL derives
       (schema:Book via BookEdition ⊑ schema:Book; the inverse property lib:authoredEdition).
    Note: OWL2-RL's EnglishEdition (618, measured in Phase 4) can no longer be shown separately: once the
    HermiT graph states those memberships explicitly, GraphDB does not store them as inferred as well."""
    count = "SELECT (COUNT(DISTINCT ?x) AS ?n) WHERE {{ {} }}"
    rows = []
    for c in DERIVED:
        cls = f"<http://example.org/library#{c}>"
        in_books = int(db.select(count.format(f"GRAPH <http://example.org/library/graph/books> {{ ?x a {cls} }}"),
                                 infer=False)["n"][0])
        full = int(db.select(count.format(f"?x a {cls}"))["n"][0])
        rows.append((c, in_books, full))
    rl = []
    for label, pattern in [("members of schema:Book (BookEdition ⊑ schema:Book)", "?x a <https://schema.org/Book>"),
                           ("members of schema:Person (Author ⊑ schema:Person) \\*", "?x a <https://schema.org/Person>"),
                           ("authors with lib:authoredEdition (inverse of schema:author) \\*",
                            "?x <http://example.org/library#authoredEdition> ?b")]:
        off = int(db.select(count.format(pattern), infer=False)["n"][0])
        on = int(db.select(count.format(pattern), infer=True)["n"][0])
        rl.append((label, off, on))

    lines = ["# Phase 5 — reasoning evidence", "",
             "## 1. Derived classes: nothing asserted, everything inferred by HermiT", "",
             "| Class | Asserted in books.ttl | After HermiT (graph hermit-inferences) |", "|---|---|---|"]
    lines += [f"| {c} | {a} | {f} |" for c, a, f in rows]
    lines += ["", "No edition is asserted to be in any derived class. GraphDB's OWL2-RL rules cannot evaluate data",
              "ranges, cardinality or complement, so these come from HermiT (rdf/inferred_hermit.ttl).",
              "(OWL2-RL alone does infer EnglishEdition = 618, measured in Phase 4 before the HermiT graph existed.)",
              "", "## 2. GraphDB's own OWL2-RL inference (Include inferred OFF vs ON)", "",
              "| Pattern | Inferred OFF | Inferred ON |", "|---|---|---|"]
    lines += [f"| {l} | {off} | {on} |" for l, off, on in rl]
    lines += ["", "\\* 336 = our 286 authors + the 50 Wikidata IRIs, which owl:sameAs makes the "
              "same individuals as our authors."]
    Path("report/phase5_reasoning_evidence.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\nReasoning evidence — derived classes (in books.ttl / after HermiT):")
    for c, a, f in rows:
        print(f"  {c:20s} {a:4d} {f:4d}")
    print("GraphDB OWL2-RL (infer OFF / ON):")
    for l, off, on in rl:
        print(f"  {l:56s} {off:5d} {on:5d}")


# ----------------------------------------------------------------------------- main
def main():
    sys.stdout.reconfigure(encoding="utf-8")
    local = "--local" in sys.argv
    if local:
        db = Local()
        cqs = range(1, 10)
    else:
        try:
            requests.get(ENDPOINT + "/size", timeout=10).raise_for_status()
        except requests.RequestException:
            sys.exit(f"GraphDB endpoint {ENDPOINT} is not reachable. Start GraphDB and run setup_graphdb.py, "
                     "or use --local for CQ1-CQ9.")
        db = GraphDB()
        cqs = range(1, 13)
    print(f"Backend: {db.name}")

    d = load_csv()
    print("Computing expected answers (CSV" + ("" if local else " + direct Wikidata") + ")...")
    expected = expected_answers(d, with_federated=not local)

    OUT.mkdir(parents=True, exist_ok=True)
    rows, ok_all = [], True
    for cq in cqs:
        f = Q / f"cq{cq:02d}.rq"
        question = f.read_text(encoding="utf-8").splitlines()[0].lstrip("# ").split(": ", 1)[1]
        if CQ_TYPE[cq].startswith("federated"):
            time.sleep(10)  # be polite to Wikidata: ~60 s of query time per minute per client
        t = time.time()
        df = db.select(f.read_text(encoding="utf-8"))
        secs = time.time() - t
        df.to_csv(OUT / f"cq{cq:02d}.csv", index=False)
        desc, want = expected[cq]
        got = actual_value(cq, df)
        ok = got == want
        ok_all &= ok
        rows.append((cq, CQ_TYPE[cq], f.name, question, desc, show(want), show(got), "PASS" if ok else "FAIL"))
        print(f"  CQ{cq:<2d} {CQ_TYPE[cq]:22s} expected {show(want):28s} actual {show(got):28s} "
              f"{'PASS' if ok else 'FAIL'}  ({secs:.1f}s)")
        if not ok and isinstance(want, set):
            print(f"      missing: {sorted(want - got)[:5]}  extra: {sorted(got - want)[:5]}")
        elif not ok and isinstance(want, dict):
            diff = {k: (want.get(k), got.get(k)) for k in set(want) | set(got) if want.get(k) != got.get(k)}
            print(f"      differences (expected, actual): {dict(list(diff.items())[:6])}")

    md = [f"# Phase 5 — competency-question results ({db.name})", "",
          f"Run on {time.strftime('%Y-%m-%d %H:%M')}. Full result tables: `report/query_results/cqNN.csv`.", "",
          "| CQ | Type | Query file | Question | Expected (how computed) | Expected | Actual | Result |",
          "|---|---|---|---|---|---|---|---|"]
    md += [f"| CQ{r[0]} | {r[1]} | `queries/{r[2]}` | {r[3]} | {r[4]} | {r[5]} | {r[6]} | **{r[7]}** |" for r in rows]
    name = "report/phase5_results_local.md" if local else "report/phase5_results.md"
    Path(name).write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"\nResults table: {name}")

    if not local:
        reasoning_evidence(db)
    print(f"OVERALL: {'PASS' if ok_all else 'FAIL'}")
    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    main()
