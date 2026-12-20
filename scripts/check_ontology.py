"""Phase 2 — check the ontology with the HermiT reasoner (via owlready2) and the brief's rule checklist.

Run from the repo root:   .venv/bin/python scripts/check_ontology.py

1. Rule checklist (counts classes/properties/constructs in library.owl).
2. Consistency + classification of library.owl + test_individuals.owl: asserted vs inferred classes per test edition,
   members of every derived class, inferred ISBN-13 identity (owl:sameAs).
3. The deliberate inconsistency scenario must be reported INCONSISTENT.
The printed output is saved to report/phase2_reasoning_output.txt for the report.
"""
import io
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

from owlready2 import (OwlReadyInconsistentOntologyError, World, sync_reasoner)
from rdflib import Graph, URIRef
from rdflib.namespace import OWL, RDF, RDFS

LIB = "http://example.org/library#"
ONTO = Path("ontology").resolve()
DERIVED = ["ShortEdition", "MediumEdition", "LongEdition", "CompactEdition", "HighlyRatedEdition",
           "PopularEdition", "RecommendedEdition", "MultiAuthorEdition", "EnglishEdition", "NonEnglishEdition"]


def rule_checklist():
    g = Graph().parse(ONTO / "library.owl")
    g.bind("lib", LIB, override=True)
    local = lambda s: isinstance(s, URIRef) and str(s).startswith(LIB)
    classes = {c for c in g.subjects(RDF.type, OWL.Class) if local(c)}
    obj = set(g.subjects(RDF.type, OWL.ObjectProperty))
    dt = set(g.subjects(RDF.type, OWL.DatatypeProperty))
    has = lambda pred: any(True for _ in g.triples((None, pred, None)))
    rows = [
        ("Classes >= 20", len(classes) >= 20, f"{len(classes)} local classes"),
        ("Enumeration class (owl:oneOf)", has(OWL.oneOf), "IdentifierScheme ≡ {ISBN10Scheme, ISBN13Scheme}"),
        ("Cardinality restriction", has(OWL.minQualifiedCardinality), "MultiAuthorEdition: author min 2 Author"),
        ("Range restriction (owl:allValuesFrom)", has(OWL.allValuesFrom),
         "BookEdition ⊑ author only Author, publisher only Publisher, inLanguage only Language"),
        ("Union class", has(OWL.unionOf), "CompactEdition ≡ ShortEdition ⊔ MediumEdition"),
        ("Intersection class", has(OWL.intersectionOf), "RecommendedEdition ≡ HighlyRated ⊓ Popular"),
        ("Complement class", has(OWL.complementOf), "NonEnglishEdition ≡ BookEdition ⊓ ¬EnglishEdition"),
        ("Object properties >= 7", len(obj) >= 7, f"{len(obj)} object properties"),
        ("Functional object property", bool(obj & set(g.subjects(RDF.type, OWL.FunctionalProperty))),
         ", ".join(sorted(g.qname(p) for p in obj & set(g.subjects(RDF.type, OWL.FunctionalProperty))))),
        ("Inverse-functional object property", has_ifp := bool(set(g.subjects(RDF.type, OWL.InverseFunctionalProperty))),
         ", ".join(sorted(g.qname(p) for p in g.subjects(RDF.type, OWL.InverseFunctionalProperty)))),
        (">= 3 object properties with a range", sum(1 for p in obj if (p, RDFS.range, None) in g) >= 3,
         f"{sum(1 for p in obj if (p, RDFS.range, None) in g)} have rdfs:range"),
        ("Datatype properties >= 7", len(dt) >= 7, f"{len(dt)} datatype properties"),
    ]
    print("=== Rule checklist (course brief) ===")
    for name, ok, detail in rows:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name:42s} {detail}")
    return all(ok for _, ok, _ in rows)


def short(e):
    return getattr(e, "name", str(e))


def classify():
    print("\n=== Reasoning on library.owl + test individuals (HermiT) ===")
    # library_with_data.owl now also holds the 800 converted editions (Phase 3), which takes HermiT
    # ~30 min; the converted data is checked by scripts/check_rdf.py. Here: T-Box + test individuals.
    merged = Graph().parse(ONTO / "library.owl", format="xml")
    tests = Graph().parse(ONTO / "test_individuals.owl", format="xml")
    tests.remove((URIRef("http://example.org/library/test-individuals"), None, None))
    merged += tests
    tmp = Path(tempfile.mkdtemp()) / "library_with_tests.owl"
    merged.serialize(tmp, format="xml", encoding="utf-8")
    world = World()
    onto = world.get_ontology(f"file://{tmp}").load()
    lib = world.get_namespace(LIB)
    editions = sorted(lib.BookEdition.instances(), key=lambda i: i.name)
    asserted = {e: {short(c) for c in e.is_a} for e in editions}
    rating_before = {e: e.hasRatingSummary for e in editions}
    isbn_of = {e: e.hasISBN13 for e in editions}
    with onto:
        sync_reasoner(world, infer_property_values=True, debug=0)
    print("  Consistent: YES")

    print("\n  Edition                     | asserted      | inferred (new)")
    for e in editions:
        inferred = {short(c) for c in e.INDIRECT_is_a if short(c) in DERIVED + ["ISBN13Identifier"]}
        new = sorted(inferred - asserted[e])
        print(f"  {e.name:27s} | {', '.join(sorted(asserted[e])):13s} | {', '.join(new) or '-'}")

    print("\n  Members of each derived class:")
    for name in DERIVED:
        members = sorted(i.name for i in getattr(lib, name).instances())
        print(f"    {name:20s} {len(members)}: {', '.join(members) or '-'}")

    idents = list(lib.Identifier.instances())
    typed13 = [i for i in idents if lib.ISBN13Identifier in i.INDIRECT_is_a]
    print(f"\n  Identifier nodes inferred as ISBN13Identifier (via hasScheme value): {len(typed13)}/{len(idents)}")

    # owlready2 does not import owl:sameAs inferred by HermiT, so we show its consequence instead:
    # an edition that gains another edition's (functional) rating summary must be the same individual.
    print("\n  Identity inferred from inverse-functional hasISBN13 (editions sharing one ISBN-13 node):")
    found = False
    for e in editions:
        for other in editions:
            if e is not other and isbn_of[e] is not None and isbn_of[e] == isbn_of[other]:
                if rating_before[e] is None and e.hasRatingSummary is not None:
                    print(f"    {e.name} = {other.name}  (shared ISBN-13 {isbn_of[e].name}; "
                          f"{e.name} had no rating summary, reasoner now gives it {e.hasRatingSummary.iri.split('/test/')[-1]})")
                    found = True
    if not found:
        print("    (none)")


def inconsistent_scenario():
    print("\n=== Scenario: one edition with two different ISBN-13s (hasISBN13 is functional) ===")
    world = World()
    onto = world.get_ontology(f"file://{ONTO / 'scenarios' / 'inconsistent_isbn.owl'}").load()
    try:
        with onto:
            sync_reasoner(world, debug=0)
        print("  Result: consistent  (UNEXPECTED)")
        return False
    except OwlReadyInconsistentOntologyError:
        print("  Result: INCONSISTENT (expected) - the reasoner rejects the deliberate error")
        return True


if __name__ == "__main__":
    buf = io.StringIO()

    class Tee(io.TextIOBase):
        def write(self, s):
            sys.__stdout__.write(s)
            buf.write(s)
            return len(s)

    with redirect_stdout(Tee()):
        ok = rule_checklist()
        classify()
        ok = inconsistent_scenario() and ok
    Path("report").mkdir(exist_ok=True)
    Path("report/phase2_reasoning_output.txt").write_text(buf.getvalue(), encoding="utf-8")
    sys.exit(0 if ok else 1)
