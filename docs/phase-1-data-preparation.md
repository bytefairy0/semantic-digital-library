# Phase 1 — Data preparation

## What this phase does
Turns the messy Kaggle `books.csv` (11,123 rows) into a **clean, trustworthy subset of 800 book
editions** that the RDF conversion (Phase 3) can rely on.

The brief rewards a *small, well-modelled* graph over a big one, so this phase does two things:
- it **cleans** the data, so that numbers, dates and ISBNs become proper typed values later;
- it **selects** a meaningful slice, so that every reasoning class gets members and Wikidata linking
  has clear matches.

## Why it matters for the KRR part
- OWL class definitions like `ShortEdition ≡ numberOfPages < 200` only work if pages are **integers**,
  not strings. That is why the numbers are cleaned here.
- `EnglishEdition` / `NonEnglishEdition` need **one consistent code per language**. Without that,
  `eng` and `en-US` would look like two different languages.
- `MultiAuthorEdition` (min 2 authors) must not count an illustrator as an author, or the reasoner
  would infer wrong facts.
- Wikidata linking (Phase 4) is easy for famous authors and error-prone for obscure ones, so the subset
  is built around 30 well-known authors.

## How to run
```bash
.venv/bin/python scripts/01_clean.py
```
It is deterministic (random seed 42), so it gives the same 800 rows every time.

## Steps inside `scripts/01_clean.py`
1. **Load:** read the CSV and skip 4 malformed rows (an extra comma in the authors field).
2. **Clean fields:**
   - Collapse broken spacing (the source replaced `,` and `&` with spaces).
   - Merge publisher-name variants (2,280 → 2,162).
   - Convert numbers to integers and decimals.
   - Convert dates to ISO `YYYY-MM-DD`; 2 impossible dates are dropped.
   - Validate ISBN-10 and ISBN-13 with their check digits.
   - Map language codes to ISO (`eng`/`en-US`/`en-GB` → `en`).
3. **Filter:** keep rows with pages > 0 and ≥ 100 ratings. Drop `mul` (multi-language) editions and
   one row whose language code is wrong (→ 8,371 rows).
4. **Select 800:**
   - Anchor authors, up to 15 editions each (445).
   - Verified co-authored books (6).
   - All non-English editions (182).
   - Random fill (200).
5. **Authors vs contributors:** split names on `/`.
   - The first name and verified co-authors become `author`.
   - Everyone else (illustrators, translators, editors) becomes `unverified` and won't be used as
     `schema:author`.
6. **Save:** the outputs listed below, plus a log of counts for the report.

## Outputs
| File | Contents |
|---|---|
| `data/clean/books_clean.csv` | 800 cleaned editions (the final dataset) |
| `data/clean/pilot_50.csv` | 50 rows covering every class, to test Phases 2–5 first |
| `data/clean/contributors.csv` | One row per (edition, name) with its role |
| `data/clean/cleaning_log.txt` | All counts (rows in, removed, kept, and why) |

Full numbers and decisions: `report/notes.md` → Phase 1.

## Known limitations (say these openly in the report)
- Only 6 editions have ≥ 2 *verified* authors. More can be added to `VERIFIED_COAUTHOR_SETS`.
- No two editions share an ISBN-13, so the "same edition" (inverse-functional) reasoning scenario is
  demonstrated with hand-made test individuals instead.
- Goodreads has no genre, series or work-level ID columns, so the model is edition-level.

## Viva angle
- *"Why not use all 11k rows?"* Quality over size, as the brief itself says. Every row is validated,
  and the subset is chosen so every class is populated.
- *"How did you handle illustrators listed as authors?"* Only verified names are asserted as authors.
  The rest are kept but marked `unverified`, so no data is invented.
