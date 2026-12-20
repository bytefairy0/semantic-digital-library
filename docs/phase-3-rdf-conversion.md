# Phase 3 — CSV → RDF with Python

## What this phase does
Turns the clean CSV (Phase 1) into **RDF triples** that use the ontology (Phase 2). Each CSV row
becomes one `lib:BookEdition` individual, linked to author, publisher, language, ISBN and rating
nodes. The result is `rdf/books.ttl`. It is the **A-Box**: the facts. The ontology is the **T-Box**:
the schema and rules.

A second script then **validates** the RDF:
- it reads every row back out and compares it with the CSV;
- it runs HermiT to check that the data does not contradict the ontology and that every derived class
  gets the right members.

## Why it matters for KRR
- A CSV row is just a line of text. In RDF every value is a typed fact about a named thing, so it can
  be **queried with SPARQL** and **reasoned over**.
- We only assert the basics, e.g. "edition/1 is a BookEdition with 652 pages". The reasoner then
  derives the rest, e.g. "edition/1 is a LongEdition and a RecommendedEdition". This is the A-Box
  emerging from the T-Box.

## How to run
From the repo root. On Windows use `.venv\Scripts\python`, on Mac/Linux `.venv/bin/python`.
```bash
python scripts/02_convert_to_rdf.py --pilot   # 50-row pilot  -> rdf/books_pilot.ttl
python scripts/check_rdf.py --pilot           # validate pilot -> report/phase3_validation_pilot.txt
python scripts/02_convert_to_rdf.py           # all 800 rows  -> rdf/books.ttl + ontology/library_with_data.owl
python scripts/check_rdf.py                   # validate full  -> report/phase3_validation.txt
```
- The conversion takes a few seconds.
- The full HermiT check is slow: about 33 minutes on our laptop. Classes defined with individuals
  (`inLanguage value en`, the `oneOf` scheme enumeration) make HermiT work hard over ~4,000
  individuals.
- The pilot check takes under a minute.

## Steps
1. **Pilot first (3.1).** Converted the 50-row pilot. It was chosen in Phase 1 to cover every
   derived class.
2. **Validate (3.2).** `check_rdf.py` checks:
   - counts;
   - that every IRI used is declared in `library.owl`;
   - a field-by-field round trip of all rows;
   - 5 editions printed as Turtle for a human to compare with the CSV;
   - HermiT consistency and derived-class membership vs. what the CSV says.
3. **Full run (3.3).** Same script on all 800 rows, then the same validation.
4. **Merged file.** The full run also rewrites `ontology/library_with_data.owl`:
   `library.owl` + the Phase 2 test individuals + the 800 editions, as one file for Protégé.

## What one row becomes
CSV row `1, Harry Potter and the Half-Blood Prince, J.K. Rowling/Mary GrandPré, …, Scholastic` becomes:
```turtle
edition:1 a lib:BookEdition ;
    dcterms:title "Harry Potter and the Half-Blood Prince (Harry Potter #6)" ;
    lib:goodreadsId "1" ;
    schema:author author:j-k-rowling ;          # Mary GrandPré (illustrator) is NOT an author
    schema:publisher publisher:scholastic ;
    schema:inLanguage language:en ;
    schema:numberOfPages 652 ;                  # xsd:integer
    schema:datePublished "2006-09-16T00:00:00"^^xsd:dateTime ;
    lib:hasISBN13 isbn13:9780439785969 ;        # a node, not a string
    lib:hasISBN10 isbn10:0439785960 ;
    lib:hasRatingSummary <.../edition/1/rating> .
<.../edition/1/rating> a lib:RatingSummary ;
    schema:ratingValue 4.57 ;                   # xsd:decimal
    schema:ratingCount 2095690 ; schema:reviewCount 27591 .
isbn13:9780439785969 a lib:Identifier ;
    lib:identifierValue "9780439785969" ; lib:hasScheme lib:ISBN13Scheme .
```

URI scheme (base `http://example.org/library/`):

| Thing | IRI pattern | Example |
|---|---|---|
| Edition | `edition/{bookID}` | `edition/1` |
| Rating summary | `edition/{bookID}/rating` | `edition/1/rating` |
| Author | `author/{slug}` | `author/gabriel-garcia-marquez` (accents folded) |
| Publisher | `publisher/{slug}` | `publisher/scholastic` |
| Language | `language/{code}` | `language/en`, `language/grc` |
| ISBN | `isbn13/{value}`, `isbn10/{value}` | `isbn10/043978596X` |

## Outputs
| File | What it is |
|---|---|
| `scripts/02_convert_to_rdf.py` | The re-runnable conversion script |
| `scripts/check_rdf.py` | The validation script |
| `rdf/books.ttl` | **Submission file:** the 800 editions as Turtle (26,457 triples). Load into GraphDB *after* `library.owl` |
| `rdf/books_pilot.ttl` | The 50-row pilot (1,848 triples) |
| `ontology/library_with_data.owl` | T-Box + test individuals + 800 editions, in one RDF/XML file for Protégé |
| `report/phase3_validation*.txt` | Validation output for the report |

## Counts (full run)
| | |
|---|---|
| Editions / rating summaries | 800 / 800 |
| Verified authors | 286 |
| Publishers | 300 |
| Languages | 14 |
| ISBN-13 / ISBN-10 nodes | 800 / 800 |
| Editions with ≥ 2 verified authors | 6 |
| Secondary contributors *not* asserted as authors | 672 |
| Triples | 26,457 |

## Modelling decisions (3.4, for the report)
- **Edition, not work.**
  - A Goodreads row has its own ISBN, publisher, page count and date, so it describes one *published
    edition*.
  - The same novel in two languages is two `BookEdition`s.
  - We do not invent a "Work" class that the data cannot fill reliably.
- **ISBNs are nodes, not strings.**
  - An ISBN node has a value and a scheme (ISBN-10/ISBN-13).
  - Because `hasISBN13` is inverse-functional, two records sharing an ISBN-13 node are inferred to be
    the same edition.
  - Because it is functional, one edition with two ISBN-13s is an inconsistency.
  - The scheme lets the reasoner classify each node as `ISBN13Identifier` or `ISBN10Identifier`.
  - ISBNs are read as text so leading zeros and the `X` check digit survive. 552 ISBN-10s start with
    0 and 79 contain X.
- **RatingSummary node.**
  - Average rating, number of ratings and number of reviews belong together: they are one aggregate
    measured at one time.
  - A separate node keeps them grouped.
  - It also lets `HighlyRatedEdition` / `PopularEdition` use a nested restriction
    (`hasRatingSummary some (ratingValue some decimal[≥ 4.0])`).
- **Author split.**
  - The CSV `authors` field mixes authors with illustrators and translators, e.g.
    `J.K. Rowling/Mary GrandPré`.
  - Only names verified in Phase 1 (`verified_authors`) become `schema:author`.
  - The other 672 names are **not** asserted. A wrong authorship fact is worse than a missing one,
    and it would wrongly make the edition a MultiAuthorEdition.
- **Only base types are asserted.**
  - Editions are typed only `BookEdition`, and ISBN nodes only `Identifier`.
  - Short/Long/Recommended/NonEnglish/MultiAuthor… are left to the reasoner. This is what shows
    reasoning in the report.
- **Open-world axioms.**
  - OWL does not assume that different IRIs mean different things.
  - So the 14 languages are declared `owl:AllDifferent`, and so is each co-author pair (4 axioms in
    total).
  - Without them `NonEnglishEdition` and `MultiAuthorEdition` would stay empty.
- **Typed literals.**
  - Pages and counts are `xsd:integer`; ratings are `xsd:decimal`, kept exactly as in the CSV
    ("4.57", not a float).
  - Dates are `xsd:dateTime` at midnight, because HermiT rejects `xsd:date`.
- **Slugs.**
  - Author and publisher IRIs are lower-case ASCII slugs; accents are folded (García → garcia).
  - The one publisher with no Latin letters (小学館) is percent-encoded rather than romanised, so we
    don't invent a name.
  - There are no slug collisions in the data. `check_rdf.py` would show one as a count mismatch.
- **Provenance.** Every edition has `dcterms:source` (the Kaggle dataset) and `lib:goodreadsId`.

## Known limitations
- **Audiobooks.** 12 editions are audiobooks with tiny "page" counts, e.g. *The Old Man and the Sea*,
  Simon & Schuster Audio, 3 pages. The page count probably means something else (discs?), so the
  reasoner classifies them as ShortEdition. **Team decision: keep them.** They are real records, and we report the oddity instead of
  hiding it. A viva answer: "the reasoner is only as good as the data. It applies the rule
  correctly, but the source page count is not a real page count".
- **Slow full reasoning.** The full-data HermiT check is slow; see "How to run".
- **Language labels** are English names written by us from the ISO code, e.g. `grc` → "Ancient
  Greek". They are labels, not data claims.
- `Country` and `LiteraryAward` are still empty; they get filled from Wikidata in Phase 4.

## Viva angle
- *"Why is a rating a separate node?"* It's one aggregate (value + count + reviews). The node keeps
  the three together and lets us write nested restrictions.
- *"How do you know the conversion is correct?"* Every row is read back from the RDF with SPARQL and
  compared field by field with the CSV: 0 mismatches. HermiT is consistent, and each derived class has
  exactly the members the CSV predicts.
- *"Why not mark Mary GrandPré as an author?"* She is the illustrator. Asserting it would be a false
  fact, and it would wrongly make the book a MultiAuthorEdition.
