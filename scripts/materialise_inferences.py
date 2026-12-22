"""Phase 5 helper — run HermiT over the 800 editions and save what it infers as triples.

Why: GraphDB's OWL2-RL ruleset cannot evaluate our data-range, cardinality and complement definitions,
so it never infers ShortEdition, RecommendedEdition, MultiAuthorEdition, NonEnglishEdition, etc.
HermiT (full OWL 2 DL) can. We run HermiT here and export its class memberships to
rdf/inferred_hermit.ttl, which is loaded into GraphDB as a separate named graph
(http://example.org/library/graph/hermit-inferences). CQ6-CQ8 then query those classes.

Speed: one HermiT run over all ~4,000 individuals took ~33 min (Phase 3). An edition's derived classes
depend only on its own facts (pages, rating summary, language, authors) plus the T-Box, and no two
editions share an ISBN or rating node, so we reason over batches of editions (each batch keeps the
full T-Box, all authors/publishers/languages and all owl:AllDifferent axioms). The result is checked
against the classes the CSV predicts, exactly as in check_rdf.py: every class must match 100%.

Run from the repo root:   .venv/bin/python scripts/materialise_inferences.py
"""
import sys
import tempfile
import time
from pathlib import Path

import pandas as pd
from owlready2 import World, sync_reasoner
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import OWL, RDF, RDFS, XSD

sys.path.insert(0, str(Path(__file__).parent))
from check_rdf import EXPECTED  # noqa: E402  (same CSV rules as the Phase 3 validation)

LIB = Namespace("http://example.org/library#")
DATA = "http://example.org/library/"
BATCH = 100
OUT = Path("rdf/inferred_hermit.ttl")
DERIVED = list(EXPECTED) + ["ISBN13Identifier", "ISBN10Identifier"]


def prepare(tbox_extra=None):
    """Load T-Box + data and split the data into per-edition nodes and shared nodes.

    tbox_extra: optional extra rdflib Graph added to the T-Box of every batch (e.g. SWRL rules)."""
    tbox = Graph().parse("ontology/library.owl", format="xml")
    if tbox_extra is not None:
        tbox += tbox_extra
    data = Graph().parse("rdf/books.ttl", format="turtle")
    data.remove((URIRef(DATA + "data"), None, None))
    editions = sorted(data.subjects(RDF.type, LIB.BookEdition), key=lambda e: int(str(e).rsplit("/", 1)[1]))

    def owned(e):  # the nodes that belong to exactly one edition
        nodes = {e}
        for p in (LIB.hasRatingSummary, LIB.hasISBN13, LIB.hasISBN10):
            nodes.update(data.objects(e, p))
        return nodes

    per_edition = {e: owned(e) for e in editions}
    all_owned = set().union(*per_edition.values())
    shared = Graph()  # authors, publishers, languages, AllDifferent axioms (+ their list nodes)
    for t in data:
        if t[0] not in all_owned:
            shared.add(t)
    return tbox, data, editions, per_edition, shared


def reason_in_batches(tbox, data, editions, per_edition, shared, size=BATCH):
    """Run HermiT on each batch of editions; yields (batch, nodes, world) after reasoning.

    Raises OwlReadyInconsistentOntologyError if a batch is inconsistent."""
    tmpdir = Path(tempfile.mkdtemp())
    for start in range(0, len(editions), size):
        batch = editions[start:start + size]
        nodes = set().union(*(per_edition[e] for e in batch))
        g = tbox + shared
        for n in nodes:
            for t in data.triples((n, None, None)):
                g.add(t)
        path = tmpdir / f"batch_{start}.owl"
        g.serialize(path, format="xml", encoding="utf-8")
        world = World()
        onto = world.get_ontology(f"file://{path.resolve()}").load()
        with onto:
            sync_reasoner(world, infer_property_values=False, debug=0)  # raises if inconsistent
        yield start, batch, nodes, world


def main():
    tbox, data, editions, per_edition, shared = prepare()
    print(f"{len(editions)} editions, batches of {BATCH}; HermiT per batch...")
    inferred = Graph()
    inferred.bind("lib", LIB)
    t0 = time.time()
    for start, batch, nodes, world in reason_in_batches(tbox, data, editions, per_edition, shared):
        for n in nodes:
            ind = world[str(n)]
            asserted = set(data.objects(n, RDF.type))
            for c in ind.INDIRECT_is_a:
                iri = getattr(c, "iri", None)
                if iri and iri.startswith(str(LIB)) and iri.split("#")[1] in DERIVED and URIRef(iri) not in asserted:
                    inferred.add((n, RDF.type, URIRef(iri)))
        print(f"  editions {start + 1:4d}-{start + len(batch):4d}: consistent  ({time.time() - t0:5.1f}s)")

    # ---- validate against the CSV (same rules as check_rdf.py)
    df = pd.read_csv("data/clean/books_clean.csv", dtype=str, keep_default_na=False)
    d = df.assign(pages=df.num_pages.astype(int), rating=df.average_rating.astype(float),
                  nrat=df.ratings_count.astype(int))
    ok = True
    print(f"\n  {'Class':20s} {'HermiT':>7s} {'CSV':>5s}")
    for name, rule in EXPECTED.items():
        got = {str(s).rsplit("/", 1)[1] for s in inferred.subjects(RDF.type, LIB[name])}
        want = set(d[rule(d)].bookID)
        ok &= got == want
        print(f"  {name:20s} {len(got):7d} {len(want):5d}  {'OK' if got == want else 'MISMATCH'}")
    for name in ("ISBN13Identifier", "ISBN10Identifier"):
        print(f"  {name:20s} {len(set(inferred.subjects(RDF.type, LIB[name]))):7d}")

    header = URIRef(DATA + "hermit-inferences")
    inferred.add((header, RDF.type, OWL.Ontology))
    inferred.add((header, RDFS.comment, Literal(
        "Class memberships inferred by HermiT from library.owl + books.ttl (scripts/materialise_inferences.py). "
        "Not asserted data: regenerate after any change to the ontology or the data.", lang="en")))
    inferred.add((header, OWL.versionInfo, Literal(time.strftime("%Y-%m-%d"), datatype=XSD.string)))
    inferred.serialize(OUT, format="turtle", encoding="utf-8")
    print(f"\nOutput: {OUT} ({len(inferred)} triples)   OVERALL: {'PASS' if ok else 'FAIL'}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
