"""Draw report diagrams straight from the ontology files (so they never drift from the OWL).

Run from the repo root:   .venv/bin/python scripts/draw_diagrams.py
Needs Graphviz's `dot` on the PATH (sudo apt install graphviz).

Outputs (report/figures/, each as .svg and .png)
  1_tbox_conceptual_model   classes, object properties (domain -> range), datatype properties, reused vocab
  2_derived_classes         BookEdition's defined subclasses with their OWL definitions
  3_abox_example            one test edition (Good Omens): asserted triples + classes the reasoner inferred
"""
import subprocess
from html import escape
from pathlib import Path

from owlready2 import World, sync_reasoner
from rdflib import Graph, URIRef
from rdflib.namespace import OWL, RDF, RDFS

ONTO = Path("ontology").resolve()
FIG = Path("report/figures")
LIB = "http://example.org/library#"
PREFIXES = {LIB: "lib:", "https://schema.org/": "schema:", "http://purl.org/dc/terms/": "dcterms:",
            "http://www.w3.org/2001/XMLSchema#": "xsd:", "http://example.org/library/test/": "test:",
            "http://example.org/library/": "data:"}

# colours: local classes / reused vocabulary / individuals / inferred
C_LOCAL, C_REUSED, C_IND, C_INF, C_LIT = "#dbeafe", "#e5e7eb", "#fef3c7", "#dcfce7", "#ffffff"


def q(uri):
    s = str(uri)
    for full, short in PREFIXES.items():
        if s.startswith(full):
            return short + s[len(full):]
    return s


def render(name, dot_src):
    FIG.mkdir(parents=True, exist_ok=True)
    (FIG / f"{name}.dot").write_text(dot_src)
    for fmt in ["svg", "png"]:
        args = ["dot", f"-T{fmt}", str(FIG / f"{name}.dot"), "-o", str(FIG / f"{name}.{fmt}")]
        if fmt == "png":
            args.insert(1, "-Gdpi=150")
        subprocess.run(args, check=True)
    print(f"  wrote {FIG}/{name}.svg / .png")


HEADER = """digraph G {
  graph [fontname="Helvetica", fontsize=11, rankdir=LR, nodesep=0.35, ranksep=0.9, pad=0.3, labelloc=t, fontsize=16];
  node  [fontname="Helvetica", fontsize=10, shape=plain];
  edge  [fontname="Helvetica", fontsize=9, color="#374151"];
"""


# ----------------------------------------------------------------------------- 1. T-Box
def tbox():
    g = Graph().parse(ONTO / "library.owl")
    core = ["BookEdition", "Author", "Publisher", "Language", "Identifier", "ISBN10Identifier",
            "ISBN13Identifier", "IdentifierScheme", "RatingSummary", "Country", "LiteraryAward"]
    # datatype properties grouped by domain
    dprops = {}
    for p in g.subjects(RDF.type, OWL.DatatypeProperty):
        dom = g.value(p, RDFS.domain)
        rng = g.value(p, RDFS.range)
        dprops.setdefault(q(dom) if dom else None, []).append(f"{q(p)} : {q(rng)}")

    out = [HEADER, '  label="Semantic Digital Library — T-Box (conceptual model)";\n']
    for c in core:
        rows = "".join(f'<tr><td align="left"><font point-size="9">{escape(d)}</font></td></tr>'
                       for d in sorted(dprops.get(f"lib:{c}", [])))
        out.append(f'  "lib:{c}" [label=<<table border="1" cellborder="0" cellspacing="0" cellpadding="4" '
                   f'bgcolor="{C_LOCAL}"><tr><td><b>lib:{c}</b></td></tr>{rows}</table>>];\n')
    for c in ["schema:Book", "schema:Person", "schema:Organization", "schema:Language"]:
        out.append(f'  "{c}" [label=<<table border="1" cellborder="0" cellpadding="4" bgcolor="{C_REUSED}">'
                   f'<tr><td><i>{c}</i></td></tr></table>>];\n')
    for s in ["ISBN10Scheme", "ISBN13Scheme"]:
        out.append(f'  "lib:{s}" [label=<<table border="1" cellborder="0" cellpadding="3" bgcolor="{C_IND}" '
                   f'style="rounded"><tr><td>lib:{s}</td></tr></table>>];\n'
                   f'  "lib:{s}" -> "lib:IdentifierScheme" [style=dotted, label="oneOf"];\n')

    # subclass edges between named classes
    for s, o in g.subject_objects(RDFS.subClassOf):
        if isinstance(s, URIRef) and isinstance(o, URIRef) and q(s).removeprefix("lib:") in core:
            out.append(f'  "{q(s)}" -> "{q(o)}" [arrowhead=empty, style=dashed, color="#6b7280", label="subClassOf"];\n')

    # object properties
    for p in g.subjects(RDF.type, OWL.ObjectProperty):
        dom, rng = g.value(p, RDFS.domain), g.value(p, RDFS.range)
        chars = []
        if (p, RDF.type, OWL.FunctionalProperty) in g:
            chars.append("F")
        if (p, RDF.type, OWL.InverseFunctionalProperty) in g:
            chars.append("IF")
        tag = f" [{','.join(chars)}]" if chars else ""
        if p == URIRef(LIB + "authoredEdition"):
            continue  # drawn as the inverse of schema:author below
        out.append(f'  "{q(dom)}" -> "{q(rng)}" [label="{q(p)}{tag}", color="#1d4ed8", fontcolor="#1d4ed8"];\n')
    out.append('  "lib:Author" -> "lib:BookEdition" [label="lib:authoredEdition (inverseOf schema:author)", '
               'style=dashed, color="#1d4ed8", fontcolor="#1d4ed8", constraint=false];\n')

    legend = (f'<table border="0" cellspacing="2" cellpadding="3">'
              f'<tr><td bgcolor="{C_LOCAL}" border="1">local class (lib:)</td></tr>'
              f'<tr><td bgcolor="{C_REUSED}" border="1"><i>reused class</i></td></tr>'
              f'<tr><td bgcolor="{C_IND}" border="1">individual</td></tr>'
              f'<tr><td align="left">blue arrow = object property (domain → range)</td></tr>'
              f'<tr><td align="left">[F] functional, [IF] inverse-functional</td></tr>'
              f'<tr><td align="left">rows inside a box = datatype properties</td></tr></table>')
    out.append(f'  legend [label=<{legend}>];\n')
    untyped = sorted(dprops.get(None, []))
    out.append(f'  general [label=<<table border="1" cellborder="0" cellpadding="3" bgcolor="{C_LIT}">'
               f'<tr><td><b>Datatype properties without a fixed domain</b></td></tr>'
               + "".join(f'<tr><td align="left"><font point-size="9">{escape(d)}</font></td></tr>' for d in untyped)
               + '</table>>];\n')
    out.append("}\n")
    render("1_tbox_conceptual_model", "".join(out))


# ----------------------------------------------------------------------------- 2. derived classes
DEFINITIONS = [
    ("ShortEdition", "BookEdition ⊓ ∃ numberOfPages.integer[&lt; 200]"),
    ("MediumEdition", "BookEdition ⊓ ∃ numberOfPages.integer[≥ 200, &lt; 500]"),
    ("LongEdition", "BookEdition ⊓ ∃ numberOfPages.integer[≥ 500]"),
    ("CompactEdition", "ShortEdition ⊔ MediumEdition   (union)"),
    ("HighlyRatedEdition", "BookEdition ⊓ ∃ hasRatingSummary.(∃ ratingValue.decimal[≥ 4.0])"),
    ("PopularEdition", "BookEdition ⊓ ∃ hasRatingSummary.(∃ ratingCount.integer[≥ 1000])"),
    ("RecommendedEdition", "HighlyRatedEdition ⊓ PopularEdition   (intersection)"),
    ("MultiAuthorEdition", "BookEdition ⊓ ≥ 2 author.Author   (cardinality)"),
    ("EnglishEdition", "BookEdition ⊓ ∃ inLanguage.{language/en}   (value)"),
    ("NonEnglishEdition", "BookEdition ⊓ ¬EnglishEdition   (complement)"),
]


def derived():
    g = Graph().parse(ONTO / "library.owl")
    for name, _ in DEFINITIONS:  # guard against drift: every class must exist in the OWL file
        assert (URIRef(LIB + name), RDF.type, OWL.Class) in g, f"{name} missing from library.owl"
    out = [HEADER.replace("rankdir=LR", "rankdir=BT"),
           '  label="Derived subclasses of lib:BookEdition (≡ equivalent-class definitions)";\n',
           f'  BookEdition [label=<<table border="1" cellborder="0" cellpadding="6" bgcolor="{C_LOCAL}">'
           f'<tr><td><b>lib:BookEdition</b></td></tr><tr><td><font point-size="9">'
           f'⊑ author only Author ⊓ publisher only Publisher ⊓ inLanguage only Language</font></td></tr>'
           f'</table>>];\n']
    for name, d in DEFINITIONS:
        d = d.replace(" ⊓ ", " ⊓<br/>", 1) if len(d) > 40 else d  # wrap long definitions
        out.append(f'  {name} [label=<<table border="1" cellborder="0" cellpadding="4" bgcolor="{C_LOCAL}">'
                   f'<tr><td><b>lib:{name}</b></td></tr><tr><td><font point-size="9">≡ {d}</font></td></tr></table>>];\n')
    # Direct (most specific) subclass links only: a clean tree, arrows point to the superclass.
    for child, parent in [("CompactEdition", "BookEdition"), ("HighlyRatedEdition", "BookEdition"),
                          ("PopularEdition", "BookEdition"), ("LongEdition", "BookEdition"),
                          ("MultiAuthorEdition", "BookEdition"), ("EnglishEdition", "BookEdition"),
                          ("NonEnglishEdition", "BookEdition"), ("ShortEdition", "CompactEdition"),
                          ("MediumEdition", "CompactEdition"), ("RecommendedEdition", "HighlyRatedEdition"),
                          ("RecommendedEdition", "PopularEdition")]:
        out.append(f'  {child} -> {parent} [arrowhead=empty, style=dashed];\n')
    out.append('  EnglishEdition -> NonEnglishEdition [dir=none, style=dotted, color="#b91c1c", '
               'fontcolor="#b91c1c", label="complement", constraint=false];\n')
    out.append('  {rank=same; CompactEdition; LongEdition; HighlyRatedEdition; PopularEdition; '
               'MultiAuthorEdition; EnglishEdition; NonEnglishEdition;}\n')
    out.append('  {rank=same; ShortEdition; MediumEdition; RecommendedEdition; disj;}\n')
    out.append('  disj [shape=note, fontsize=9, label="Short, Medium, Long are pairwise disjoint.\\n'
               'Dashed arrow = subClassOf (inferred by the reasoner from the ≡ definitions)."];\n')
    out.append("}\n")
    render("2_derived_classes", "".join(out))


# ----------------------------------------------------------------------------- 3. A-Box example
def abox(key="good_omens"):
    g = Graph().parse(ONTO / "library_with_data.owl")
    ed = URIRef(f"http://example.org/library/test/edition/{key}")

    world = World()
    onto = world.get_ontology(f"file://{ONTO / 'library_with_data.owl'}").load()
    with onto:
        sync_reasoner(world, debug=0)
    ind = world[str(ed)]
    inferred = sorted({c.name for c in ind.INDIRECT_is_a if hasattr(c, "iri") and c.iri.startswith(LIB)}
                      - {"BookEdition"})

    out = [HEADER, f'  label="A-Box example: {escape(str(g.value(ed, RDFS.label)))} (asserted vs inferred)";\n']
    nodes = set()

    def node(n):
        if n in nodes:
            return
        nodes.add(n)
        types = [q(t) for t in g.objects(n, RDF.type) if t != OWL.NamedIndividual]
        out.append(f'  "{q(n)}" [label=<<table border="1" cellborder="0" cellpadding="4" bgcolor="{C_IND}" style="rounded">'
                   f'<tr><td><b>{escape(q(n))}</b></td></tr><tr><td><font point-size="9">a {escape(", ".join(types))}'
                   f'</font></td></tr></table>>];\n')

    def lit(s, p, o, i):
        lid = f"lit_{abs(hash((s, p)))}_{i}"
        out.append(f'  {lid} [label=<<table border="1" cellborder="0" cellpadding="3" bgcolor="{C_LIT}">'
                   f'<tr><td><font point-size="9">"{escape(str(o))}"^^{q(o.datatype) if o.datatype else ""}'
                   f'</font></td></tr></table>>];\n  "{q(s)}" -> {lid} [label="{q(p)}", color="#9ca3af"];\n')

    node(ed)
    for i, (p, o) in enumerate(g.predicate_objects(ed)):
        if p in (RDF.type, RDFS.label, RDFS.comment):
            continue
        if isinstance(o, URIRef):
            node(o)
            out.append(f'  "{q(ed)}" -> "{q(o)}" [label="{q(p)}", color="#1d4ed8", fontcolor="#1d4ed8"];\n')
            for j, (p2, o2) in enumerate(g.predicate_objects(o)):
                if p2 in (SDO_NAME, VALUE, RVAL, RCOUNT):
                    lit(o, p2, o2, j)
                elif p2 == SCHEME:
                    out.append(f'  "{q(o2)}" [label=<<table border="1" cellborder="0" cellpadding="3" '
                               f'bgcolor="{C_IND}" style="rounded"><tr><td>{q(o2)}</td></tr></table>>];\n'
                               f'  "{q(o)}" -> "{q(o2)}" [label="lib:hasScheme", color="#1d4ed8", fontcolor="#1d4ed8"];\n')
        else:
            lit(ed, p, o, i)

    rows = "".join(f'<tr><td align="left">lib:{c}</td></tr>' for c in inferred)
    out.append(f'  inferred [label=<<table border="1" cellborder="0" cellpadding="4" bgcolor="{C_INF}">'
               f'<tr><td><b>Inferred by HermiT</b></td></tr>{rows}</table>>];\n'
               f'  "{q(ed)}" -> inferred [label="rdf:type (inferred)", style=bold, color="#15803d", fontcolor="#15803d"];\n')
    out.append("}\n")
    render("3_abox_example", "".join(out))


SDO_NAME = URIRef("https://schema.org/name")
VALUE = URIRef(LIB + "identifierValue")
RVAL = URIRef("https://schema.org/ratingValue")
RCOUNT = URIRef("https://schema.org/ratingCount")
SCHEME = URIRef(LIB + "hasScheme")

if __name__ == "__main__":
    tbox()
    derived()
    abox()
