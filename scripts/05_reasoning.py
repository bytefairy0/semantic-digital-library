"""Phase 6 — reasoning in Python with owlready2 + HermiT (rubric item 10, bonus: reasoning scenarios + SWRL).

Run from the repo root:   .venv/bin/python scripts/05_reasoning.py        (~2 min, needs Java)
(On Windows use .venv\\Scripts\\python.)

Part 1  All 800 editions: HermiT (in batches, see materialise_inferences.py) + one SWRL rule.
        Consistency of every batch, the members every derived class GAINED (nothing is asserted),
        and the SWRL class AcclaimedAuthor. Every result is compared with the CSV.
Part 2  Before/after table: asserted vs inferred classes of 6 real editions.
Part 3  Reasoning scenarios on small hand-made individuals (namespace .../library/scenario/):
        S1 classification, S2 intersection, S3 inverse-functional identity, S4 open world,
        S5 inconsistency in real data + which individuals caused it, S6 inconsistent class assertion.

Outputs
  report/phase6_reasoning.md        everything printed below (tables for the report)
  report/phase6_class_members.csv   class, bookID, title for every inferred membership
  ontology/rules_swrl.owl           the SWRL rule + AcclaimedAuthor (imports library.owl; open in Protégé)
  rdf/inferred_swrl.ttl             AcclaimedAuthor memberships (not loaded into GraphDB by default)
"""
import csv
import io
import sys
import tempfile
import time
from contextlib import redirect_stdout
from pathlib import Path

import pandas as pd
from owlready2 import OwlReadyInconsistentOntologyError, World, sync_reasoner
from rdflib import BNode, Graph, Literal, Namespace, URIRef
from rdflib.collection import Collection
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, XSD

sys.path.insert(0, str(Path(__file__).parent))
from check_rdf import EXPECTED  # noqa: E402  (CSV rules, same thresholds as the ontology)
from materialise_inferences import prepare, reason_in_batches  # noqa: E402

LIB = Namespace("http://example.org/library#")
DATA = Namespace("http://example.org/library/")
SC = Namespace("http://example.org/library/scenario/")
SDO = Namespace("https://schema.org/")
SWRL = Namespace("http://www.w3.org/2003/11/swrl#")
VAR = Namespace("urn:swrl:var#")
DERIVED = list(EXPECTED)
TMP = Path(tempfile.mkdtemp())


# ---------------------------------------------------------------- helpers
def hermit(g):
    """Reason over an rdflib graph. Returns the owlready2 World, or None if inconsistent."""
    path = TMP / f"g{time.time_ns()}.owl"
    g.serialize(path, format="xml", encoding="utf-8")
    world = World()
    onto = world.get_ontology(f"file://{path}").load()
    try:
        with onto:
            sync_reasoner(world, infer_property_values=False, debug=0)
    except OwlReadyInconsistentOntologyError:
        return None
    return world


def lib_classes(world, iri, only=None):
    """Names of the lib: classes an individual belongs to (asserted + inferred)."""
    ind = world[str(iri)]
    names = {c.iri.split("#")[1] for c in ind.INDIRECT_is_a
             if getattr(c, "iri", "").startswith(str(LIB))}
    return sorted(names & set(only)) if only else sorted(names)


def all_different(g, items):
    n, lst = BNode(), BNode()
    Collection(g, lst, list(items))
    g.add((n, RDF.type, OWL.AllDifferent))
    g.add((n, OWL.distinctMembers, lst))


def swrl_rules():
    """AcclaimedAuthor(?a) <- HighlyRatedEdition(?e) ∧ schema:author(?e, ?a).

    Written as standard SWRL RDF so Protégé's SWRLTab shows it and HermiT applies it."""
    g = Graph()
    for p, ns in [("lib", LIB), ("schema", SDO), ("swrl", SWRL), ("var", VAR)]:
        g.bind(p, ns)
    onto = URIRef("http://example.org/library/rules")
    g.add((onto, RDF.type, OWL.Ontology))
    g.add((onto, OWL.imports, URIRef("http://example.org/library")))
    g.add((onto, RDFS.label, Literal("Semantic Digital Library - SWRL rules", lang="en")))
    g.add((LIB.AcclaimedAuthor, RDF.type, OWL.Class))
    g.add((LIB.AcclaimedAuthor, RDFS.subClassOf, LIB.Author))
    g.add((LIB.AcclaimedAuthor, RDFS.label, Literal("Acclaimed author", lang="en")))
    g.add((LIB.AcclaimedAuthor, RDFS.comment, Literal(
        "An author of at least one highly rated edition (average rating >= 4.0). Filled by a SWRL rule.", lang="en")))
    e, a = VAR.e, VAR.a
    for v in (e, a):
        g.add((v, RDF.type, SWRL.Variable))

    def atom(kind, pred_prop, pred, *args):
        n = BNode()
        g.add((n, RDF.type, SWRL[kind]))
        g.add((n, SWRL[pred_prop], pred))
        for i, x in enumerate(args, 1):
            g.add((n, SWRL[f"argument{i}"], x))
        return n

    def atom_list(atoms):
        head = BNode()
        Collection(g, head, atoms)
        return head

    rule = BNode()
    g.add((rule, RDF.type, SWRL.Imp))
    g.add((rule, RDFS.label, Literal("AcclaimedAuthor rule", lang="en")))
    g.add((rule, SWRL.body, atom_list([atom("ClassAtom", "classPredicate", LIB.HighlyRatedEdition, e),
                                       atom("IndividualPropertyAtom", "propertyPredicate", SDO.author, e, a)])))
    g.add((rule, SWRL.head, atom_list([atom("ClassAtom", "classPredicate", LIB.AcclaimedAuthor, a)])))
    return g


def md_table(header, rows):
    print("| " + " | ".join(header) + " |")
    print("|" + "|".join("---" for _ in header) + "|")
    for r in rows:
        print("| " + " | ".join(str(x) for x in r) + " |")


# ---------------------------------------------------------------- part 1
def part1_full_data(df):
    print("## Part 1 — HermiT + SWRL over all 800 editions\n")
    rules = swrl_rules()
    rules.serialize("ontology/rules_swrl.owl", format="xml", encoding="utf-8")
    # The saved file imports library.owl (for Protégé); in the merged batch graphs the T-Box is already
    # included, so drop the import, otherwise owlready2 tries to download http://example.org/library.
    rules_inline = Graph() + rules
    rules_inline.remove((None, OWL.imports, None))
    tbox, data, editions, per_edition, shared = prepare(tbox_extra=rules_inline)
    titles = {str(e): str(data.value(e, DCTERMS.title)) for e in editions}
    members = {c: set() for c in DERIVED + ["AcclaimedAuthor"]}
    t0 = time.time()
    n_batches = 0
    for start, batch, nodes, world in reason_in_batches(tbox, data, editions, per_edition, shared):
        n_batches += 1
        for e in batch:
            for c in lib_classes(world, e, DERIVED):
                members[c].add(str(e))
        members["AcclaimedAuthor"] |= {i.iri for i in world[str(LIB.AcclaimedAuthor)].instances()}
    print(f"Consistency: all {n_batches} batches of editions are **consistent** "
          f"(HermiT, {time.time() - t0:.0f} s).\n")

    # what the CSV says each class should get (independent check)
    d = df.assign(pages=df.num_pages.astype(int), rating=df.average_rating.astype(float),
                  nrat=df.ratings_count.astype(int))
    rows, ok = [], True
    for c in DERIVED:
        asserted = len(set(data.subjects(RDF.type, LIB[c])))
        got = {u.rsplit("/", 1)[1] for u in members[c]}
        want = set(d[EXPECTED[c](d)].bookID)
        ok &= got == want
        examples = "; ".join(titles[str(DATA[f"edition/{i}"])][:38] for i in sorted(got, key=int)[:2])
        rows.append((c, asserted, len(got), len(want), "OK" if got == want else "MISMATCH", examples))
    print("Members each derived class **gained** (asserted in `books.ttl` → inferred by HermiT):\n")
    md_table(["Class", "Asserted", "Inferred", "CSV expects", "Check", "Examples"], rows)

    # SWRL check: authors (verified) of at least one edition with rating >= 4.0
    name_of = {str(a): str(data.value(a, SDO.name)) for a in data.subjects(RDF.type, LIB.Author)}
    got = {name_of[a] for a in members["AcclaimedAuthor"] if a in name_of}
    want = {n for v in d[d.rating >= 4.0].verified_authors for n in v.split("/") if n}
    ok &= got == want
    print(f"\nSWRL rule `HighlyRatedEdition(?e) ∧ schema:author(?e, ?a) → AcclaimedAuthor(?a)`:")
    print(f"AcclaimedAuthor = **{len(got)}** of {len(name_of)} authors; CSV expects {len(want)} → "
          f"{'OK' if got == want else 'MISMATCH'}. Examples: {', '.join(sorted(got)[:5])}.\n")

    with open("report/phase6_class_members.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["class", "bookID", "title"])
        for c in DERIVED:
            for u in sorted(members[c], key=lambda u: int(u.rsplit("/", 1)[1])):
                w.writerow([c, u.rsplit("/", 1)[1], titles[u]])
    out = Graph()
    out.bind("lib", LIB)
    for a in sorted(members["AcclaimedAuthor"]):
        if a in name_of:
            out.add((URIRef(a), RDF.type, LIB.AcclaimedAuthor))
    out.serialize("rdf/inferred_swrl.ttl", format="turtle", encoding="utf-8")
    return ok, data, editions, per_edition, shared


# ---------------------------------------------------------------- part 2
def part2_before_after(df, data, per_edition, shared):
    print("## Part 2 — Before/after: asserted vs inferred classes of real editions\n")
    d = df.assign(pages=df.num_pages.astype(int), rating=df.average_rating.astype(float),
                  nrat=df.ratings_count.astype(int))
    picks = [
        ("1", "long + recommended"),
        (d[d.verified_authors.str.contains("/")].bookID.iloc[0], "two verified authors"),
        (d[d.language_code == "fr"].bookID.iloc[0], "French"),
        (d[d.pages < 50].bookID.iloc[0], "very short (audiobook-style)"),
        (d[(d.rating >= 4.0) & (d.nrat < 1000)].bookID.iloc[0], "highly rated, not popular"),
        (d[(d.rating < 4.0) & (d.nrat >= 1000)].bookID.iloc[0], "popular, not highly rated"),
    ]
    tbox = Graph().parse("ontology/library.owl", format="xml")
    g = tbox + shared
    for bid, _ in picks:
        for n in per_edition[DATA[f"edition/{bid}"]]:
            for t in data.triples((n, None, None)):
                g.add(t)
    world = hermit(g)
    rows = []
    for bid, why in picks:
        e = DATA[f"edition/{bid}"]
        r = d[d.bookID == bid].iloc[0]
        facts = f"{r.pages} p., {r.rating}★, {r.nrat:,} ratings, {r.language_code}"
        asserted = sorted(str(t).split("#")[1] for t in data.objects(e, RDF.type) if str(t).startswith(str(LIB)))
        inferred = [c for c in lib_classes(world, e, DERIVED) if c not in asserted]
        rows.append((f"edition/{bid}", r.title[:34], why, facts, ", ".join(asserted), ", ".join(inferred)))
    md_table(["Edition", "Title", "Why chosen", "Asserted facts", "Asserted class", "Inferred classes"], rows)
    print()


# ---------------------------------------------------------------- part 3
def scenario_graph():
    g = Graph().parse("ontology/library.owl", format="xml")
    g.add((DATA["language/fr"], RDF.type, LIB.Language))
    return g


def add_edition(g, key, pages=None, rating=None, count=None, lang=None, authors=(), isbn=None):
    e = SC[f"edition/{key}"]
    g.add((e, RDF.type, LIB.BookEdition))
    if pages is not None:
        g.add((e, SDO.numberOfPages, Literal(pages, datatype=XSD.integer)))
    if rating is not None:
        r = SC[f"edition/{key}/rating"]
        g.add((r, RDF.type, LIB.RatingSummary))
        g.add((r, SDO.ratingValue, Literal(str(rating), datatype=XSD.decimal)))
        g.add((r, SDO.ratingCount, Literal(count, datatype=XSD.integer)))
        g.add((e, LIB.hasRatingSummary, r))
    if lang:
        g.add((e, SDO.inLanguage, DATA[f"language/{lang}"]))
    for a in authors:
        g.add((SC[f"author/{a}"], RDF.type, LIB.Author))
        g.add((e, SDO.author, SC[f"author/{a}"]))
    if isbn:
        i = SC[f"isbn13/{isbn}"]
        g.add((i, RDF.type, LIB.Identifier))
        g.add((i, LIB.hasScheme, LIB.ISBN13Scheme))
        g.add((i, LIB.identifierValue, Literal(isbn, datatype=XSD.string)))
        g.add((e, LIB.hasISBN13, i))
    return e


def fmt(classes):
    return ", ".join(classes) or "no derived class"


def check(label, cond, detail):
    print(f"- **{label}**: {detail} → {'PASS' if cond else 'FAIL'}")
    return cond


def part3_scenarios(data, editions, per_edition, shared):
    print("## Part 3 — Reasoning scenarios\n")
    ok = True

    # S1 + S2 classification and intersection (one world)
    g = scenario_graph()
    long_ = add_edition(g, "s1_650_pages", pages=650)
    rec = add_edition(g, "s2_rated_4_3_x5000", rating=4.3, count=5000)
    not_rec = add_edition(g, "s2_rated_4_3_x500", rating=4.3, count=500)
    w = hermit(g)
    c = lib_classes(w, long_, DERIVED)
    ok &= check("S1 Classification", "LongEdition" in c,
                f"only `numberOfPages 650` is asserted; HermiT infers {fmt(c)}")
    c = lib_classes(w, rec, DERIVED)
    ok &= check("S2 Intersection", "RecommendedEdition" in c,
                f"rating 4.3 with 5,000 ratings → {fmt(c)} (Recommended ≡ HighlyRated ⊓ Popular)")
    c = lib_classes(w, not_rec, DERIVED)
    ok &= check("S2 Intersection (negative)", "RecommendedEdition" not in c,
                f"rating 4.3 with only 500 ratings → {fmt(c)}: highly rated but not popular, so not recommended")

    # S3 inverse-functional identity
    g = scenario_graph()
    a = add_edition(g, "s3_original", pages=650, isbn="9780000000017")
    b = add_edition(g, "s3_catalogue_copy", isbn="9780000000017")
    w = hermit(g)
    c = lib_classes(w, b, DERIVED)
    ok &= check("S3 Inverse-functional identity", "LongEdition" in c,
                "`s3_catalogue_copy` has no page count, but shares the ISBN-13 node of `s3_original` (650 p.). "
                f"`hasISBN13` is inverse-functional, so both must be the same edition; the copy is inferred {fmt(c)}")

    # S4 open world: without AllDifferent nothing says fr ≠ en, or that two authors are two people
    results = {}
    for with_ad in (False, True):
        g = scenario_graph()
        fr = add_edition(g, "s4_french", lang="fr")
        two = add_edition(g, "s4_two_authors", authors=("x", "y"))
        if with_ad:
            all_different(g, [DATA["language/en"], DATA["language/fr"]])
            all_different(g, [SC["author/x"], SC["author/y"]])
        w = hermit(g)
        results[with_ad] = (lib_classes(w, fr, DERIVED), lib_classes(w, two, DERIVED))
    ok &= check("S4 Open world (without AllDifferent)",
                "NonEnglishEdition" not in results[False][0] and "MultiAuthorEdition" not in results[False][1],
                f"French edition → {fmt(results[False][0])}; two author names → "
                f"{fmt(results[False][1])}. Different names may still be the same thing")
    ok &= check("S4 Open world (with AllDifferent)",
                "NonEnglishEdition" in results[True][0] and "MultiAuthorEdition" in results[True][1],
                f"French edition → {fmt(results[True][0])}; two authors → {fmt(results[True][1])}")

    # S5 inconsistency in REAL data + diagnosis: which individuals cause it?
    tbox = Graph().parse("ontology/library.owl", format="xml")
    sample = editions[:12]
    bad, victim = sample[7], sample[3]
    victim_isbn = data.value(victim, LIB.hasISBN13)
    error = (bad, LIB.hasISBN13, victim_isbn)  # a "typo": edition gets another edition's ISBN-13 too

    def world_for(subset, with_error=True):
        g = tbox + shared
        for e in subset:
            for n in per_edition[e]:
                for t in data.triples((n, None, None)):
                    g.add(t)
        if with_error and bad in subset:
            g.add(error)
        return hermit(g)

    clean_ok = world_for(sample, with_error=False) is not None
    broken = world_for(sample) is None
    culprits = [e for e in sample if world_for([x for x in sample if x != e]) is not None]
    names = ", ".join(f"`{str(e).split('library/')[1]}`" for e in culprits)
    ok &= check("S5 Inconsistency in real data", clean_ok and broken and set(culprits) == {bad, victim},
                f"12 real editions are consistent; after giving `{str(bad).split('library/')[1]}` the ISBN-13 "
                f"of `{str(victim).split('library/')[1]}` as well, HermiT reports INCONSISTENT. Removing one "
                f"edition at a time finds the individuals involved: {names}. "
                "(hasISBN13 is functional and inverse-functional, so the two editions and the two ISBN nodes "
                "would have to be identical, but their functional values — ISBN, pages, rating — differ.)")

    # S6 inconsistent class assertion: a short book asserted as LongEdition
    short_e = next(e for e in editions if int(data.value(e, SDO.numberOfPages)) < 200)
    pages = int(data.value(short_e, SDO.numberOfPages))
    g = tbox + shared
    for n in per_edition[short_e]:
        for t in data.triples((n, None, None)):
            g.add(t)
    g.add((short_e, RDF.type, LIB.LongEdition))
    ok &= check("S6 Wrong class assertion", hermit(g) is None,
                f"`{str(short_e).split('library/')[1]}` has {pages} pages (so it is a ShortEdition) and is "
                "wrongly asserted to be a LongEdition. Short/Medium/Long are disjoint → INCONSISTENT")
    print()
    return ok


# ---------------------------------------------------------------- main
def main():
    df = pd.read_csv("data/clean/books_clean.csv", dtype=str, keep_default_na=False)
    print("# Phase 6 — Reasoning in Python (owlready2 + HermiT)\n")
    print(f"Generated by `scripts/05_reasoning.py` on {time.strftime('%Y-%m-%d')}.\n")
    ok, data, editions, per_edition, shared = part1_full_data(df)
    part2_before_after(df, data, per_edition, shared)
    ok = part3_scenarios(data, editions, per_edition, shared) and ok
    print(f"**OVERALL: {'PASS' if ok else 'FAIL'}**")
    return ok


if __name__ == "__main__":
    buf = io.StringIO()

    class Tee(io.TextIOBase):
        def write(self, s):
            sys.__stdout__.write(s)
            buf.write(s)
            return len(s)

    with redirect_stdout(Tee()):
        ok = main()
    Path("report/phase6_reasoning.md").write_text(buf.getvalue(), encoding="utf-8")
    sys.exit(0 if ok else 1)
