"""Phase 3 — validate the converted RDF (rdf/books.ttl) against the CSV and the ontology.

Run from the repo root (after 02_convert_to_rdf.py):
    .venv/bin/python scripts/check_rdf.py            # checks rdf/books.ttl against books_clean.csv
    .venv/bin/python scripts/check_rdf.py --pilot    # checks rdf/books_pilot.ttl against pilot_50.csv
(On Windows use .venv\\Scripts\\python.)

1. Counts       editions, authors, publishers, languages, ISBN and rating nodes (SPARQL over the RDF).
2. IRIs         every lib:/schema:/dcterms: term used in the data is declared in library.owl.
3. Round trip   every CSV row is read back from the RDF and compared field by field.
4. Spot check   5 editions printed as Turtle, for a human to compare with the CSV.
5. Reasoner     library.owl + data loaded into HermiT: must be consistent, and every derived class
                must get exactly the members the CSV says it should.
Output is also saved to report/phase3_validation.txt (or ..._pilot.txt).
"""
import io
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

import pandas as pd
from owlready2 import OwlReadyInconsistentOntologyError, World, sync_reasoner
from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF

LIB = Namespace("http://example.org/library#")
DATA = "http://example.org/library/"
SDO = Namespace("https://schema.org/")

PREFIXES = """PREFIX lib: <http://example.org/library#>
PREFIX schema: <https://schema.org/>
PREFIX dcterms: <http://purl.org/dc/terms/>
"""


def count(g, cls):
    q = PREFIXES + f"SELECT (COUNT(DISTINCT ?x) AS ?n) WHERE {{ ?x a {cls} }}"
    return int(next(iter(g.query(q)))[0])


def check_counts(g, df):
    print("=== 1. Counts ===")
    print(f"  triples                {len(g)}")
    rows = [("BookEdition", "lib:BookEdition", len(df)),
            ("Author", "lib:Author", None), ("Publisher", "lib:Publisher", df.publisher.nunique()),
            ("Language", "lib:Language", df.language_code.nunique()),
            ("RatingSummary", "lib:RatingSummary", len(df))]
    ok = True
    for name, cls, expected in rows:
        n = count(g, cls)
        flag = "" if expected is None else ("  OK" if n == expected else f"  MISMATCH (CSV: {expected})")
        ok &= expected is None or n == expected
        print(f"  {name:22s} {n}{flag}")
    q = PREFIXES + "SELECT ?s (COUNT(DISTINCT ?i) AS ?n) WHERE { ?i lib:hasScheme ?s } GROUP BY ?s"
    for s, n in g.query(q):
        print(f"  {s.split('#')[-1]:22s} {n} identifier nodes")
    return ok


def check_iris(g):
    print("\n=== 2. IRIs used in the data are declared in library.owl ===")
    tbox = Graph().parse("ontology/library.owl", format="xml")
    declared = set(tbox.subjects()) | {OWL.NamedIndividual, OWL.Ontology, OWL.AllDifferent}
    used = {p for p in g.predicates() if str(p).startswith((str(LIB), str(SDO), str(DCTERMS)))}
    used |= {o for o in g.objects(None, RDF.type) if isinstance(o, URIRef)}
    used |= set(g.objects(None, LIB.hasScheme))
    missing = sorted(str(u) for u in used if u not in declared and str(u).startswith((str(LIB), str(SDO), str(DCTERMS))))
    print(f"  {len(used)} ontology terms used; undeclared: {missing or 'none'}")
    return not missing


def check_round_trip(g, df):
    print("\n=== 3. Round trip: every CSV row read back from the RDF ===")
    q = PREFIXES + """
    SELECT ?id ?title ?pages ?date ?rating ?nrat ?nrev ?i13 ?i10 ?pub ?lang
           (GROUP_CONCAT(DISTINCT ?aname; separator="/") AS ?authors)
    WHERE {
      ?b a lib:BookEdition ; lib:goodreadsId ?id ; dcterms:title ?title ; schema:numberOfPages ?pages ;
         schema:datePublished ?date ; schema:publisher/schema:name ?pub ;
         schema:inLanguage/lib:languageCode ?lang ; lib:hasISBN13/lib:identifierValue ?i13 ;
         lib:hasRatingSummary ?r .
      ?r schema:ratingValue ?rating ; schema:ratingCount ?nrat ; schema:reviewCount ?nrev .
      OPTIONAL { ?b lib:hasISBN10/lib:identifierValue ?i10 }
      OPTIONAL { ?b schema:author/schema:name ?aname }
    } GROUP BY ?id ?title ?pages ?date ?rating ?nrat ?nrev ?i13 ?i10 ?pub ?lang"""
    rdf = {str(r.id): r for r in g.query(q)}
    problems = []
    for row in df.itertuples(index=False):
        r = rdf.get(row.bookID)
        if r is None:
            problems.append(f"{row.bookID}: not found in RDF")
            continue
        checks = {
            "title": (str(r.title), row.title),
            "pages": (int(r.pages), int(row.num_pages)),
            "date": (str(r.date)[:10], row.publication_date),
            "rating": (str(r.rating), row.average_rating),
            "ratings_count": (int(r.nrat), int(row.ratings_count)),
            "reviews": (int(r.nrev), int(row.text_reviews_count)),
            "isbn13": (str(r.i13), row.isbn13),
            "isbn10": (str(r.i10) if r.i10 else "", row.isbn),
            "publisher": (str(r.pub), row.publisher),
            "language": (str(r.lang), row.language_code),
            "authors": (sorted(str(r.authors).split("/")), sorted(row.verified_authors.split("/"))),
        }
        problems += [f"{row.bookID} {k}: RDF={a!r} CSV={b!r}" for k, (a, b) in checks.items() if a != b]
    print(f"  {len(df)} rows x 11 fields compared; mismatches: {len(problems)}")
    for p in problems[:20]:
        print(f"    {p}")
    return not problems


def spot_check(g, df):
    print("\n=== 4. Spot check (5 editions as Turtle - compare with the CSV by eye) ===")
    picks = []
    for cond in [df.bookID == "1", df.verified_authors.str.contains("/"), df.language_code == "ja",
                 df.language_code == "fr", df.num_pages.astype(int) < 20]:
        hit = df[cond & ~df.bookID.isin(picks)]
        if len(hit):
            picks.append(hit.iloc[0].bookID)
    for bid in picks[:5]:
        row = df[df.bookID == bid].iloc[0]
        b = URIRef(f"{DATA}edition/{bid}")
        sub = Graph(namespace_manager=g.namespace_manager)
        for t in g.triples((b, None, None)):
            sub.add(t)
        for t in g.triples((URIRef(f"{DATA}edition/{bid}/rating"), None, None)):
            sub.add(t)
        print(f"\n  CSV: {row.bookID} | {row.title} | {row.verified_authors} | {row.publisher} | "
              f"{row.language_code} | {row.num_pages} p | {row.average_rating} ({row.ratings_count}) | "
              f"{row.publication_date} | {row.isbn} / {row.isbn13}")
        ttl = sub.serialize(format="turtle")
        print("\n".join("    " + line for line in ttl.splitlines() if line and not line.startswith("@prefix")))


EXPECTED = {  # derived class -> rule on the CSV (same thresholds as the ontology)
    "ShortEdition": lambda d: d.pages < 200,
    "MediumEdition": lambda d: (d.pages >= 200) & (d.pages < 500),
    "LongEdition": lambda d: d.pages >= 500,
    "CompactEdition": lambda d: d.pages < 500,
    "HighlyRatedEdition": lambda d: d.rating >= 4.0,
    "PopularEdition": lambda d: d.nrat >= 1000,
    "RecommendedEdition": lambda d: (d.rating >= 4.0) & (d.nrat >= 1000),
    "MultiAuthorEdition": lambda d: d.verified_authors.str.contains("/"),
    "EnglishEdition": lambda d: d.language_code == "en",
    "NonEnglishEdition": lambda d: d.language_code != "en",
}


def reason(ttl, df):
    print("\n=== 5. HermiT reasoner on library.owl + data ===")
    merged = Graph().parse("ontology/library.owl", format="xml")
    merged.parse(ttl, format="turtle")
    merged.remove((URIRef(f"{DATA}data"), None, None))
    tmp = Path(tempfile.mkdtemp()) / "merged.owl"
    merged.serialize(tmp, format="xml", encoding="utf-8")

    world = World()
    onto = world.get_ontology(f"file://{tmp.resolve()}").load()  # owlready2 form, works on Windows too
    lib = world.get_namespace(str(LIB))
    try:
        with onto:
            sync_reasoner(world, infer_property_values=False, debug=0)
    except OwlReadyInconsistentOntologyError:
        print("  Consistent: NO  <-- the data contradicts the ontology")
        return False
    print("  Consistent: YES")

    d = df.assign(pages=df.num_pages.astype(int), rating=df.average_rating.astype(float),
                  nrat=df.ratings_count.astype(int))
    ok = True
    print(f"\n  {'Derived class':20s} {'inferred':>8s} {'expected':>8s}")
    for name, rule in EXPECTED.items():
        inferred = {i.name for i in getattr(lib, name).instances()}
        expected = set(d[rule(d)].bookID)
        match = inferred == expected
        ok &= match
        print(f"  {name:20s} {len(inferred):8d} {len(expected):8d}  {'OK' if match else 'MISMATCH'}")
        if not match:
            print(f"    only inferred: {sorted(inferred - expected)[:10]}  only expected: {sorted(expected - inferred)[:10]}")
    idents = list(lib.Identifier.instances())
    for kind in ["ISBN13Identifier", "ISBN10Identifier"]:
        n = sum(1 for i in idents if getattr(lib, kind) in i.INDIRECT_is_a)
        print(f"  Identifier nodes inferred as {kind}: {n}")
    return ok


def main():
    sys.__stdout__.reconfigure(encoding="utf-8")  # Windows console: titles in Japanese, etc.
    pilot = "--pilot" in sys.argv
    csv = Path("data/clean/pilot_50.csv" if pilot else "data/clean/books_clean.csv")
    ttl = Path("rdf/books_pilot.ttl" if pilot else "rdf/books.ttl")
    report = Path("report/phase3_validation_pilot.txt" if pilot else "report/phase3_validation.txt")
    df = pd.read_csv(csv, dtype=str, keep_default_na=False, encoding="utf-8")
    g = Graph().parse(ttl, format="turtle")

    buf = io.StringIO()

    class Tee(io.TextIOBase):
        def write(self, s):
            sys.__stdout__.write(s)
            buf.write(s)
            return len(s)

    with redirect_stdout(Tee()):
        print(f"Validating {ttl} against {csv} ({len(df)} rows)\n")
        ok = check_counts(g, df)
        ok = check_iris(g) and ok
        ok = check_round_trip(g, df) and ok
        spot_check(g, df)
        ok = reason(ttl, df) and ok
        print(f"\nOVERALL: {'PASS' if ok else 'FAIL'}")
    report.write_text(buf.getvalue(), encoding="utf-8")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
