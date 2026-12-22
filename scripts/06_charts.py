"""Phase 6 — result charts drawn from SPARQL queries over the knowledge graph (rubric items 5/8: visualise).

Run from the repo root:   .venv/bin/python scripts/06_charts.py
(On Windows use .venv\\Scripts\\python.)

Every chart is the result of a SPARQL query (printed below and in the chart caption), run with RDFLib
on rdf/books.ttl + rdf/inferred_hermit.ttl, so no GraphDB is needed. The same queries give the same
numbers in GraphDB.

Outputs (report/figures/charts/)
  1_editions_per_language.png      SELECT (COUNT(?e)) ... GROUP BY ?lang
  2_rating_per_publisher.png       average rating of the 12 publishers with the most editions
  3_inferred_class_sizes.png       members of each derived class: asserted 0 vs inferred by HermiT
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from rdflib import Graph  # noqa: E402

OUT = Path("report/figures/charts")
PREFIXES = """PREFIX lib: <http://example.org/library#>
PREFIX schema: <https://schema.org/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
"""
# reference palette (light mode): one series → slot 1 blue; text in ink tokens, not series colour
BLUE, INK, INK2, GRID, SURFACE = "#2a78d6", "#0b0b0b", "#52514e", "#e6e5e1", "#fcfcfb"

QUERIES = {
    "language": """SELECT (SAMPLE(STR(?label)) AS ?name) (COUNT(DISTINCT ?e) AS ?n) WHERE {
  ?e a lib:BookEdition ; schema:inLanguage ?lang .
  ?lang rdfs:label ?label .
} GROUP BY ?lang ORDER BY DESC(?n)""",
    "publisher": """SELECT ?name (COUNT(?e) AS ?n) (AVG(?rating) AS ?avg) WHERE {
  ?e a lib:BookEdition ; schema:publisher ?p ; lib:hasRatingSummary ?r .
  ?p schema:name ?name . ?r schema:ratingValue ?rating .
} GROUP BY ?name ORDER BY DESC(?n) ?name LIMIT 12""",
    "classes": """SELECT ?class (COUNT(?e) AS ?n) WHERE {
  ?e a ?class . FILTER(STRSTARTS(STR(?class), STR(lib:)) && ?class NOT IN (lib:BookEdition,
      lib:ISBN13Identifier, lib:ISBN10Identifier))
} GROUP BY ?class""",
}


def style(ax, title, subtitle):
    ax.set_facecolor(SURFACE)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=INK2, labelsize=10, length=0)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.set_title(title, loc="left", fontsize=14, color=INK, fontweight="bold", pad=26)
    ax.text(0, 1.02, subtitle, transform=ax.transAxes, fontsize=9.5, color=INK2)


def hbar(labels, values, fname, title, subtitle, xlabel, fmt="{:,}", xmax=None):
    fig, ax = plt.subplots(figsize=(9, 0.42 * len(labels) + 1.6), facecolor=SURFACE)
    y = range(len(labels))[::-1]
    ax.barh(list(y), values, height=0.62, color=BLUE)
    ax.set_yticks(list(y), labels)
    for yi, v in zip(y, values):
        ax.text(v, yi, "  " + fmt.format(v), va="center", fontsize=9.5, color=INK)
    ax.set_xlim(0, xmax or max(values) * 1.12)
    ax.set_xlabel(xlabel, color=INK2, fontsize=10)
    style(ax, title, subtitle)
    fig.tight_layout()
    fig.savefig(OUT / fname, dpi=160, facecolor=SURFACE)
    plt.close(fig)
    print(f"  wrote {OUT / fname}")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    g = Graph()
    for f in ("ontology/library.owl", "rdf/books.ttl", "rdf/inferred_hermit.ttl"):
        g.parse(f)
    asserted = Graph().parse("rdf/books.ttl")
    print(f"Graph: {len(g):,} triples (ontology + books + HermiT inferences)\n")

    # 1 editions per language
    rows = [(str(l), int(n)) for l, n in g.query(PREFIXES + QUERIES["language"])]
    print("Editions per language:", rows)
    top = rows[:9]
    other = sum(n for _, n in rows[9:])
    if other:
        top.append((f"Other ({len(rows) - 9} languages)", other))
    hbar([l for l, _ in top], [n for _, n in top], "1_editions_per_language.png",
         "Editions per language", f"{sum(n for _, n in rows)} editions in the graph · SPARQL GROUP BY schema:inLanguage",
         "Editions")

    # 2 average rating per publisher (dot plot: ratings sit in a narrow 3.5–4.5 band, so no zero baseline)
    rows = [(str(nm), int(n), float(a)) for nm, n, a in g.query(PREFIXES + QUERIES["publisher"])]
    print("\nTop publishers (editions, avg rating):", rows)
    rows.sort(key=lambda r: r[2])
    fig, ax = plt.subplots(figsize=(9, 0.42 * len(rows) + 1.6), facecolor=SURFACE)
    for i, (nm, n, a) in enumerate(rows):
        ax.plot([3.5, a], [i, i], color=GRID, linewidth=2, zorder=1)
        ax.scatter([a], [i], s=70, color=BLUE, edgecolor=SURFACE, linewidth=2, zorder=2)
        ax.text(a + 0.012, i, f"{a:.2f}", va="center", fontsize=9.5, color=INK)
    ax.set_yticks(range(len(rows)), [f"{nm}  ({n})" for nm, n, _ in rows])
    ax.set_xlim(3.5, 4.5)
    ax.set_xlabel("Average Goodreads rating of the publisher's editions (scale 0–5, axis starts at 3.5)",
                  color=INK2, fontsize=10)
    style(ax, "Average rating per publisher",
          "The 12 publishers with the most editions (edition count in brackets) · SPARQL AVG(schema:ratingValue)")
    fig.tight_layout()
    fig.savefig(OUT / "2_rating_per_publisher.png", dpi=160, facecolor=SURFACE)
    plt.close(fig)
    print(f"  wrote {OUT / '2_rating_per_publisher.png'}")

    # 3 derived class sizes: asserted (books.ttl) vs inferred (HermiT)
    inferred = {str(c).split("#")[1]: int(n) for c, n in g.query(PREFIXES + QUERIES["classes"])}
    asserted_n = {c: int(n) for c, n in ((str(c).split("#")[1], n) for c, n in asserted.query(PREFIXES + QUERIES["classes"]))}
    order = ["CompactEdition", "EnglishEdition", "PopularEdition", "MediumEdition", "HighlyRatedEdition",
             "RecommendedEdition", "ShortEdition", "NonEnglishEdition", "LongEdition", "MultiAuthorEdition"]
    print("\nDerived classes (inferred):", {c: inferred.get(c, 0) for c in order},
          " asserted:", {c: asserted_n.get(c, 0) for c in order})
    assert all(asserted_n.get(c, 0) == 0 for c in order)
    hbar(order, [inferred.get(c, 0) for c in order], "3_inferred_class_sizes.png",
         "Every derived-class member was inferred by the reasoner",
         "Members per class in the graph after HermiT · asserted in the converted data (books.ttl): 0 for every class",
         "Editions (of 800)", xmax=800 * 1.1)


if __name__ == "__main__":
    main()
