"""Phase 3 — convert the clean Goodreads CSV into RDF (the A-Box) using the Phase 2 ontology.

Run from the repo root:
    .venv/bin/python scripts/02_convert_to_rdf.py            # full subset (800 rows)
    .venv/bin/python scripts/02_convert_to_rdf.py --pilot    # 50-row pilot
(On Windows use .venv\\Scripts\\python instead of .venv/bin/python.)

Inputs   data/clean/books_clean.csv  (or pilot_50.csv with --pilot)
Outputs  rdf/books.ttl               (or rdf/books_pilot.ttl with --pilot)
         ontology/library_with_data.owl   full run only: library.owl + test individuals + this data,
                                          one file to open in Protégé and reason over.

What one CSV row becomes (bookID 1 as an example):
    edition/1          a lib:BookEdition   title, pages, date, goodreadsId, source
        schema:author      author/j-k-rowling        (verified authors only)
        schema:publisher   publisher/scholastic
        schema:inLanguage  language/en
        lib:hasISBN13      isbn13/9780439785969      (node: value + scheme ISBN-13)
        lib:hasISBN10      isbn10/0439785960         (node: value + scheme ISBN-10)
        lib:hasRatingSummary edition/1/rating        (ratingValue, ratingCount, reviewCount)
Only BookEdition / Author / ... are asserted. ShortEdition, RecommendedEdition, NonEnglishEdition etc.
are left for the reasoner to infer.
"""
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import quote

import pandas as pd
from rdflib import BNode, Graph, Literal, Namespace, URIRef
from rdflib.collection import Collection
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, XSD

# IRIs: must match scripts/build_ontology.py exactly
ONTO_IRI = URIRef("http://example.org/library")
LIB = Namespace("http://example.org/library#")
DATA = Namespace("http://example.org/library/")
SDO = Namespace("https://schema.org/")

SOURCE = "Goodreads-books (Kaggle, jealousleopard)"
LANG_LABELS = {  # ISO codes used in the clean data -> English label
    "en": "English", "es": "Spanish", "fr": "French", "de": "German", "ja": "Japanese",
    "pt": "Portuguese", "it": "Italian", "ar": "Arabic", "la": "Latin", "ru": "Russian",
    "sv": "Swedish", "tr": "Turkish", "enm": "Middle English", "grc": "Ancient Greek",
}


def slug(name):
    """'Gabriel García Márquez' -> 'gabriel-garcia-marquez'.
    Accents are folded to ASCII. A name with no Latin letters at all (e.g. the Japanese publisher
    小学館) would give an empty slug, so it is percent-encoded instead of romanised by hand."""
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")
    return s or quote(name.strip(), safe="")


def new_graph():
    g = Graph()
    for p, ns in [("lib", LIB), ("schema", SDO), ("dcterms", DCTERMS), ("owl", OWL), ("rdfs", RDFS),
                  ("xsd", XSD), ("edition", DATA["edition/"]), ("author", DATA["author/"]),
                  ("publisher", DATA["publisher/"]), ("language", DATA["language/"]),
                  ("isbn13", DATA["isbn13/"]), ("isbn10", DATA["isbn10/"])]:
        g.bind(p, ns)
    return g


def all_different(g, individuals):
    n = BNode()
    g.add((n, RDF.type, OWL.AllDifferent))
    head = BNode()
    Collection(g, head, list(individuals))
    g.add((n, OWL.distinctMembers, head))


def text(value):
    return Literal(value, datatype=XSD.string)


def convert(df):
    g = new_graph()
    header = DATA["data"]
    g.add((header, RDF.type, OWL.Ontology))
    g.add((header, RDFS.label, Literal("Semantic Digital Library - converted Goodreads editions", lang="en")))
    g.add((header, DCTERMS.source, text(SOURCE)))

    def individual(uri, cls, label):
        g.add((uri, RDF.type, OWL.NamedIndividual))
        g.add((uri, RDF.type, cls))
        g.add((uri, RDFS.label, Literal(label)))
        return uri

    authors, publishers, languages, isbn_nodes = {}, {}, {}, {}
    coauthor_sets = set()
    skipped_contributors = 0

    for row in df.itertuples(index=False):
        b = individual(DATA[f"edition/{row.bookID}"], LIB.BookEdition, row.title)
        g.add((b, DCTERMS.title, text(row.title)))
        g.add((b, LIB.goodreadsId, text(row.bookID)))
        g.add((b, DCTERMS.source, text(SOURCE)))
        g.add((b, SDO.numberOfPages, Literal(int(row.num_pages), datatype=XSD.integer)))
        # xsd:dateTime at midnight: HermiT rejects xsd:date (not in the OWL 2 datatype map)
        g.add((b, SDO.datePublished, Literal(f"{row.publication_date}T00:00:00", datatype=XSD.dateTime)))

        # Authors: only names verified in Phase 1 (illustrators/translators are NOT asserted as authors)
        verified = [n for n in row.verified_authors.split("/") if n]
        skipped_contributors += len([n for n in row.authors.split("/") if n]) - len(verified)
        for name in verified:
            if name not in authors:
                a = individual(DATA[f"author/{slug(name)}"], LIB.Author, name)
                g.add((a, SDO.name, text(name)))
                authors[name] = a
            g.add((b, SDO.author, authors[name]))
        if len(verified) >= 2:
            coauthor_sets.add(tuple(sorted(verified)))

        if row.publisher not in publishers:
            p = individual(DATA[f"publisher/{slug(row.publisher)}"], LIB.Publisher, row.publisher)
            g.add((p, SDO.name, text(row.publisher)))
            publishers[row.publisher] = p
        g.add((b, SDO.publisher, publishers[row.publisher]))

        code = row.language_code
        if code not in languages:
            lang = individual(DATA[f"language/{code}"], LIB.Language, LANG_LABELS.get(code, code))
            g.add((lang, LIB.languageCode, text(code)))
            languages[code] = lang
        g.add((b, SDO.inLanguage, languages[code]))

        # ISBN nodes: asserted as Identifier + scheme; the reasoner infers ISBN13/ISBN10Identifier.
        for value, kind, prop, scheme in [(row.isbn13, "isbn13", LIB.hasISBN13, LIB.ISBN13Scheme),
                                          (row.isbn, "isbn10", LIB.hasISBN10, LIB.ISBN10Scheme)]:
            if not value:  # missing stays missing (4 ISBN-10s were blanked in Phase 1)
                continue
            if (kind, value) not in isbn_nodes:
                i = individual(DATA[f"{kind}/{value}"], LIB.Identifier, f"{kind.upper()[:4]}-{kind[4:]} {value}")
                g.add((i, LIB.identifierValue, text(value)))
                g.add((i, LIB.hasScheme, scheme))
                isbn_nodes[(kind, value)] = i
            g.add((b, prop, isbn_nodes[(kind, value)]))

        r = individual(DATA[f"edition/{row.bookID}/rating"], LIB.RatingSummary, f"Rating summary of {row.title}")
        g.add((r, SDO.ratingValue, Literal(row.average_rating, datatype=XSD.decimal)))  # keep "4.57" exact
        g.add((r, SDO.ratingCount, Literal(int(row.ratings_count), datatype=XSD.integer)))
        g.add((r, SDO.reviewCount, Literal(int(row.text_reviews_count), datatype=XSD.integer)))
        g.add((b, LIB.hasRatingSummary, r))

    # Open world: different IRIs are NOT assumed to be different things. Without these two axioms
    # MultiAuthorEdition ("author min 2") and NonEnglishEdition (complement of English) stay empty.
    all_different(g, languages.values())
    for names in sorted(coauthor_sets):
        all_different(g, [authors[n] for n in names])

    counts = {
        "editions": len(df),
        "authors (verified)": len(authors),
        "publishers": len(publishers),
        "languages": len(languages),
        "ISBN-13 nodes": sum(1 for k, _ in isbn_nodes if k == "isbn13"),
        "ISBN-10 nodes": sum(1 for k, _ in isbn_nodes if k == "isbn10"),
        "rating summaries": len(df),
        "editions with >= 2 verified authors": int((df.verified_authors.str.count("/") >= 1).sum()),
        "AllDifferent axioms (1 languages + co-author sets)": 1 + len(coauthor_sets),
        "secondary contributors not asserted as authors": skipped_contributors,
    }
    return g, counts


def merged_owl(data_graph):
    """library.owl + test_individuals.owl + converted data, as one RDF/XML file for Protégé."""
    g = new_graph()
    g.parse("ontology/library.owl", format="xml")
    tests = Graph().parse("ontology/test_individuals.owl", format="xml")
    tests.remove((URIRef("http://example.org/library/test-individuals"), None, None))
    g += tests
    g += data_graph
    g.remove((DATA["data"], None, None))  # keep a single ontology header (library)
    g.bind("test", Namespace("http://example.org/library/test/"))
    return g


def main():
    sys.__stdout__.reconfigure(encoding="utf-8")  # Windows console: titles in Japanese, etc.
    pilot = "--pilot" in sys.argv
    src = Path("data/clean/pilot_50.csv" if pilot else "data/clean/books_clean.csv")
    out = Path("rdf/books_pilot.ttl" if pilot else "rdf/books.ttl")

    # dtype=str: ISBNs keep leading zeros and the 'X' check digit; ratings stay exact decimals
    df = pd.read_csv(src, dtype=str, keep_default_na=False, encoding="utf-8")
    print(f"Input: {src} ({len(df)} rows)")

    g, counts = convert(df)
    out.parent.mkdir(exist_ok=True)
    g.serialize(out, format="turtle", encoding="utf-8")
    print(f"Output: {out} ({len(g)} triples)")
    for k, v in counts.items():
        print(f"  {k:52s} {v}")

    if not pilot:
        merged = merged_owl(g)
        merged.serialize("ontology/library_with_data.owl", format="xml", encoding="utf-8")
        print(f"Output: ontology/library_with_data.owl ({len(merged)} triples = T-Box + test individuals + data)")


if __name__ == "__main__":
    main()
