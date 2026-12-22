# Report notes

Counts, decisions and screenshots-to-take, collected as each phase finishes.

---

## Phase 1 — Data preparation (2026-12-18)

Script: `scripts/01_clean.py` (deterministic, seed 42). Full log: `data/clean/cleaning_log.txt`.

**Source:** Kaggle `jealousleopard/goodreadsbooks`, `books.csv`, downloaded 18 Dec 2026.
Kaggle lists the license as **CC0-1.0**, which settles the license question left open in the proposal.

### Row counts
| Step | Rows |
|---|---|
| Raw data rows | 11,123 |
| Malformed (extra comma in authors), skipped | −4 (bookIDs 12224, 16914, 22128, 34889) |
| Impossible dates (11/31/2000, 6/31/1982), dropped | −2 |
| ISBN-13 failing check digit, dropped | −3 |
| Manual exclusion (44012, wrong language code `ale`) | −1 |
| Clean pool | 11,113 |
| Base pool: pages > 0, ratings ≥ 100, language ≠ `mul` | 8,371 |
| **Final subset** | **800** |
| Pilot | 50 |

### Cleaning decisions
- **ISBNs:** kept as strings, validated with check digits. 4 bad ISBN-10s were blanked, but their editions
  were kept because ISBN-10 is optional. 3 rows with a bad ISBN-13 were dropped, since ISBN-13 is the
  identifying key.
- **Dates:** M/D/YYYY converted to ISO `YYYY-MM-DD`.
- **Numbers:** pages, ratings and reviews are integers; average rating is a decimal (2 places).
- **Language:** codes mapped to ISO 639-1 where one exists (`eng`/`en-US`/`en-GB`/`en-CA` → `en`,
  `spa` → `es`, `fre` → `fr`, …). Codes without a 2-letter form are kept as they are (`grc`, `enm`).
  Middle English (`enm`) is treated as a language distinct from `en`. The raw code is kept in
  `language_raw`.
- **`mul` excluded:** a "multiple languages" edition is neither clearly English nor non-English, so it
  would confuse the EnglishEdition/NonEnglishEdition classes.
- **Text fields:** the source replaced `,` and `&` with spaces (e.g. `Simon  Schuster`), so repeated
  whitespace was collapsed to a single space.
- **Publishers:** 2,280 → 2,162 distinct names in the full data. Variants differing only in case,
  spacing, punctuation or `&`/"and" were merged, preferring the spelling with `&`. A short list of
  suffix variants checked by hand was also merged (`Vintage Books` → `Vintage`, `Scholastic Inc.` →
  `Scholastic`, …). Distinct imprints were kept separate (`Bantam Press` ≠ `Bantam`,
  `Penguin Classics` ≠ `Penguin Books`).
- **Duplicates:** no duplicate bookIDs, and **no two editions share an ISBN-13**. The
  inverse-functional "same edition" reasoning scenario must therefore be shown with hand-made test
  individuals (Phase 2.4).

### Subset selection (meaningful, not random)
1. **Anchor authors:** 30 well-known authors with clear Wikidata items (Rowling, Tolkien, Austen,
   Dickens, Orwell, Shakespeare, King, Christie, …), up to 15 most-rated editions each → 445 editions.
2. **Verified co-authored editions** (Pratchett/Gaiman, King/Straub, Levitt/Dubner) → 6.
3. **Every non-English edition** in the base pool → 182.
4. **Random fill** from the rest of the pool → 200. Total: 800.

### Authors vs other contributors
- The `authors` field mixes authors with illustrators, translators and editors
  (e.g. `J.K. Rowling/Mary GrandPré`, an illustrator).
- `data/clean/contributors.csv` has one row per listed name, with a `role` column:
  - The first-listed name is `author`.
  - Names in the verified co-author sets are `author`.
  - Everyone else is `unverified` (672 names) and is **not** asserted as `schema:author`.
- `verified_authors` in `books_clean.csv` is what the conversion will use for `schema:author`.
- 6 editions have ≥ 2 verified authors and will be the MultiAuthorEdition members. To have more, add
  verified pairs to `VERIFIED_COAUTHOR_SETS`.

### Coverage for reasoning classes (subset of 800)
| Class | Count |
|---|---|
| ShortEdition (< 200 pages) | 188 |
| MediumEdition (200–499 pages) | 461 |
| LongEdition (≥ 500 pages) | 151 |
| HighlyRatedEdition (rating ≥ 4.0) | 398 |
| PopularEdition (≥ 1,000 ratings) | 525 |
| RecommendedEdition (both) | 276 |
| MultiAuthorEdition | 6 |
| EnglishEdition | 618 |
| NonEnglishEdition | 182, across 13 languages |

- Distinct primary authors: 284. Distinct publishers: 300.
- The pilot (50 rows) was picked to cover every class: 3 multi-author, 13 non-English, 20 long, 7 short,
  26 recommended, plus Rowling and Tolkien editions.

---

## Phase 2 — Ontology (2026-12-19)

Scripts: `scripts/build_ontology.py` (generates the OWL files), `scripts/check_ontology.py` (runs the
rule checklist and HermiT). Full output: `report/phase2_reasoning_output.txt`.
Explainer: `docs/phase-2-ontology.md`.

- **library.owl:** 396 triples; 21 local classes, 10 object properties, 11 datatype properties.
  All 12 checklist rules PASS.
- **test_individuals.owl:** 39 named individuals (8 editions, 7 authors, 7 publishers, 3 languages,
  7 ISBN-13 nodes, 7 rating summaries). Seven editions are real Goodreads records; `dup_5477` is a
  hypothetical duplicate, labelled as such.
- **HermiT from Python:** consistent. Each edition was asserted only as `BookEdition`; the reasoner
  classified each into 3–7 derived classes. All 10 derived classes have ≥ 1 member.
- **Identity:** `dup_5477` was inferred to be the same edition as `nineteen84`, through the
  inverse-functional `hasISBN13`.
- **Inconsistency scenario:** two different ISBN-13s on one edition → INCONSISTENT (functional
  `hasISBN13`).
- **Decision:** `schema:datePublished` uses `xsd:dateTime`, because HermiT rejects `xsd:date`, which
  is not in the OWL 2 datatype map.
- **Screenshots still to take in Protégé:**
  - inferred types of `good_omens`, `hbp` and `christine_fr`;
  - "same individual" on `dup_5477`;
  - the inconsistent scenario;
  - OntoGraf and WebVOWL diagrams of `library.owl`.
- **Data finding for Phase 3:** some audiobook editions have tiny page counts, e.g. *The Old Man and
  the Sea*, Simon & Schuster Audio, 3 "pages". They would be classified as ShortEdition. Decide
  whether to exclude audio publishers in `01_clean.py`.
- **Diagrams** (`scripts/draw_diagrams.py` → `report/figures/`):
  - `1_tbox_conceptual_model`: the conceptual model;
  - `2_derived_classes`: the class definitions tree;
  - `3_abox_example`: Good Omens, asserted triples plus inferred classes.
  - Still to make by hand: WebVOWL and OntoGraf exports.
- **Protégé screenshots** are in `report/figures/protege/`:
  - metrics (×2) and the inferred hierarchy;
  - inferred types of good_omens, christine_fr and hbp;
  - the MultiAuthor explanation;
  - sameAs on dup_5477;
  - DL query for RecommendedEdition;
  - the inconsistency dialog;
  - the OntoGraf export.

---

## Phase 3 — CSV → RDF (2026-12-20)

Scripts: `scripts/02_convert_to_rdf.py` (conversion), `scripts/check_rdf.py` (validation).
Explainer and modelling decisions (3.4): `docs/phase-3-rdf-conversion.md`.
Validation output: `report/phase3_validation_pilot.txt`, `report/phase3_validation.txt`.

| | Pilot | Full |
|---|---|---|
| Rows in | 50 | 800 |
| Triples | 1,848 | 26,457 |
| Editions / rating summaries | 50 / 50 | 800 / 800 |
| Verified authors | 40 | 286 |
| Publishers | 36 | 300 |
| Languages | 4 | 14 |
| ISBN-13 / ISBN-10 nodes | 50 / 50 | 800 / 800 |
| Multi-author editions | 3 | 6 |
| Secondary contributors not asserted | 39 | 672 |

- `ontology/library_with_data.owl` is now T-Box + 39 test individuals + 800 editions (27,116 triples).
- **Validation (pilot):**
  - all 50 rows round-trip with 0 mismatches over 11 fields;
  - all IRIs used are declared in `library.owl`;
  - HermiT is consistent;
  - every derived class has exactly the expected members: Short 7, Medium 23, Long 20, Compact 30,
    HighlyRated 33, Popular 34, Recommended 26, MultiAuthor 3, English 37, NonEnglish 13;
  - all 100 ISBN nodes were classified by scheme.
- **HermiT runtime grows faster than linear:** 50 rows 14 s, 100 rows 22 s, 200 rows 45 s,
  400 rows 227 s (Java 8). The full 800 took 33 min and PASSED: consistent, and all 10 derived classes match the CSV exactly (Short 188, Medium 461, Long 151, Compact 649, HighlyRated 398, Popular 525, Recommended 276, MultiAuthor 6, English 618, NonEnglish 182). 0 round-trip mismatches over 800 rows. The likely cause is the inverse-functional
  properties plus the nominals (`value en`, `oneOf`). GraphDB's OWL2-RL
  (Phase 4) is a weaker rule-based profile and does not replace this check.
- **Decisions:**
  - ISBNs are read as text: 552 ISBN-10s start with 0, and 79 end in X.
  - Slugs are accent-folded. 小学館 is percent-encoded, not romanised.
  - There are no slug collisions.
- **Decision (2026-12-20): keep** the 12 audiobook editions (2–16 "pages"). They are real Goodreads
  records; the reasoner classifies them ShortEdition, which is reported as a known limitation of the
  source page counts.
- **Protégé screenshots (taken):** HermiT ran on the full `library_with_data.owl`. All four agree with
  `check_rdf.py`. Protégé shows only the most specific inferred types, e.g. Recommended hides
  HighlyRated and Popular.
  - `phase3_hbp_inferred.png`: Half-Blood Prince → English, Long, Recommended.
  - `phase3_freakonomics_multiauthor.png`: Freakonomics → English, Medium, Multi-author, Popular
    (not HighlyRated: 3.97 < 4.0).
  - `phase3_french_nonenglish.png`: La Jeune fille à la perle → Medium, Non-English (not Popular:
    618 < 1,000).
  - `phase3_audiobook_short.png`: The Old Man and the Sea (audiobook, 3 "pages") → English, Short.
    This is the known limitation.

---

## Phase 4 — Wikidata links + GraphDB (started 2026-12-22)

Scripts: `scripts/03_link_wikidata.py` (find / build), `scripts/setup_graphdb.py`.
Explainer: `docs/phase-4-wikidata-graphdb.md`.

- **Author candidates:** 50 authors searched, 144 Wikidata candidates looked at. All 50 have exactly one
  writer with at least one of our book titles on Wikidata. The list of matches was
  reviewed and confirmed by Qurat on 2026-12-22, so all 50 are linked (64 links with the languages).
- **Languages:** 14 of 14 linked by exact ISO 639 code.
- **GraphDB:** version 12.0.0; repository `semantic-library` created with OWL2-RL and `owl:sameAs`
  reasoning on. Imported 396 (ontology) + 26,457 (books) + 64 (links) triples: 26,915 distinct asserted,
  50,127 with inference.
- **Confirmed after import:** OWL2-RL infers EnglishEdition (618) and ISBN10/13Identifier (800 each),
  but not the page, rating, multi-author and non-English classes. Decide in Phase 5 how CQ6-CQ8 get them (e.g. load HermiT's inferred types).

---

## Phase 5 — SPARQL competency questions (2026-12-22)

Explainer: `docs/phase-5-sparql-queries.md`. Queries: `queries/cq01–cq12.rq`.

- **HermiT materialisation** (`scripts/materialise_inferences.py`):
  - batches of 100 editions, 58 s in total (a single full run took about 33 min);
  - all 10 derived classes match the CSV exactly;
  - output `rdf/inferred_hermit.ttl` has 5,057 triples and is loaded as GraphDB graph
    `…/graph/hermit-inferences`.
- **Expected answers:**
  - CQ1 17 · CQ2 11 · CQ3 58 · CQ4 31 · CQ5 an ordered top-10 · CQ6 6 · CQ7 Long 151 / Compact 649 ·
    CQ8 276 · CQ9 10.
  - CQ10 169 editions (11 UK authors) · CQ11 38 authors with 394 awards · CQ12 112 editions
    (22 authors born 1900–1950). These come from a direct Wikidata query on 2026-12-22.
- **Local run** (RDFLib, `report/phase5_results_local.md`): CQ1–CQ9 all PASS.
- **Decision:** federation runs through GraphDB. RDFLib's SERVICE makes one request per row with a
  generic user agent, and Wikidata returns HTTP 502.
- **Still to do:**
  - set the GraphDB licence on this laptop;
  - run `setup_graphdb.py` and `04_queries.py`;
  - take the Workbench screenshots (CQ1, CQ5, CQ8 with and without HermiT, EnglishEdition with
    inference on/off, CQ10–12).
- **GraphDB run (2026-12-22): all 12 CQs PASS** (`report/phase5_results.md`). Federated queries
  take 5–12 s.
- **Fixes needed for federation:**
  - Wikidata rejects Java's default user agent, so GraphDB is started with
    `JAVA_TOOL_OPTIONS=-Dhttp.agent=…` (`scripts/start_graphdb.sh`).
  - Each federated query sends only our 50 verified Wikidata IRIs, through an inner subquery. A fixed
    value inside SERVICE (`wdt:P27 wd:Q145`) made GraphDB query all UK citizens first, which timed out.
- **Reasoning evidence** (`report/phase5_reasoning_evidence.md`):
  - derived classes have 0 asserted members, and HermiT gives 6–649 each;
  - OWL2-RL, inference OFF → ON: schema:Book 0 → 800, schema:Person 0 → 336,
    lib:authoredEdition 0 → 336.
- **Workbench screenshots** (`report/figures/graphdb/phase5_*.png`, taken automatically with headless
  Chrome):
  - CQ1 (17 rows) and CQ5 (top 10);
  - CQ8: 276 rows, and 0 asserted in the books graph;
  - schema:Book with inference ON (800) and OFF (0);
  - CQ10 (171 rows), CQ11 (38 authors), CQ12 (114 rows).

## Phase 6 — Reasoning in Python + visualisation (2026-12-22)
- **`05_reasoning.py`** (`report/phase6_reasoning.md`, OVERALL PASS, ~1.5 min):
  - all 800 editions consistent (8 HermiT batches);
  - every derived class: 0 asserted → 6–649 inferred, 10/10 match the CSV;
  - 3,454 inferred class memberships in total (`report/phase6_class_members.csv`).
- **Before/after table:** 6 real editions, each asserted only as BookEdition; HermiT adds 3–6
  classes (HP6 → Long/HighlyRated/Popular/Recommended/English; Anna Karenina → HighlyRated, not
  Recommended, only 474 ratings).
- **Scenarios (all PASS):** S1 650 p. → Long; S2 4.3★ × 5,000 → Recommended, × 500 → not;
  S3 shared ISBN-13 → copy inherits pages → Long; S4 open world with/without AllDifferent;
  S5 copied ISBN-13 in real data → inconsistent, culprits found: edition/5 + edition/13;
  S6 6-page book asserted Long → inconsistent (disjoint classes).
- **SWRL (bonus):** `HighlyRatedEdition(?e) ∧ schema:author(?e,?a) → AcclaimedAuthor(?a)` →
  144 of 286 authors (CSV: 144). Rule file `ontology/rules_swrl.owl` (opens in Protégé).
- **Charts** (`report/figures/charts/`, from SPARQL): editions per language (English 618,
  Spanish 91, French 48…), average rating of the 12 biggest publishers (Dover 4.10 … Simon &
  Schuster 3.84), derived-class sizes (all inferred).
- **Screenshot to take (optional):** Protégé SWRLTab with the rule.

## Phase 7 — Streamlit app (2026-12-22)
- `app/app.py`, run with `.venv/bin/streamlit run app/app.py` → http://localhost:8501. Back end:
  GraphDB, or local RDFLib automatically if GraphDB is down.
- 5 tabs: Search (incl. inferred-class filter), Edition & reasoning (asserted / HermiT / OWL2-RL
  classes with the reason), Authors & Wikidata (live federated facts + SWRL badge), the 12 CQs,
  Overview.
- **Tested in both modes:** rowling 17 → + Recommended 14 (CSV agrees), French 48, CQ6 6 rows; an
  injection string matched 0 rows.
- **Wikidata author card:** the first version took 40 s (OPTIONALs multiplied into a cross product).
  One sub-select per fact brought it to 1.5 s.
- **Screenshots:** `report/figures/app/`. Design: palette cream/mauve/peach/sage/brown, Cormorant
  Garamond + Nunito Sans.
