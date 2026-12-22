# Project Phases — Semantic Digital Library

M2 (proposal) is done. Phases 0–3 → **M3 submission**. Phases 4–7 → **M4 final**.
We go one step at a time; tick boxes as each is reviewed.

---

## Phase 0 — Environment setup ✅
- [x] Folder structure (`data/ ontology/ scripts/ rdf/ queries/ app/ report/`)
- [x] Python venv `.venv` + `requirements.txt` (pandas, rdflib, owlready2, SPARQLWrapper, kaggle, streamlit)
- [x] `.gitignore`, `instructions.md` / `CLAUDE.md`, no-push rule in `.claude/settings.json`
- [x] `scripts/00_download.sh` for the Kaggle dataset
- [ ] Install by hand: **Protégé** desktop, **GraphDB Free** (each team member)

## Phase 1 — Data preparation (M3) ✅
Goal: `data/clean/books_clean.csv` (~500–1,000 rows) + `pilot_50.csv`. → **Done: 800 rows, see `report/notes.md`.**
- [ ] (optional) Review `data/clean/contributors.csv` — promote real co-authors to verified
- [x] 1.1 Download & inspect `books.csv` (row count, columns, bad lines skipped)
- [x] 1.2 Choose a meaningful subset (ratings_count ≥ 100, mixed languages, famous authors, page-length spread)
- [x] 1.3 Clean fields: ISBNs as strings, ISO dates, typed numbers, normalised language codes, publisher names
- [x] 1.4 Split authors on `/`, review illustrators/translators for linked authors
- [x] 1.5 Duplicates: drop duplicate bookIDs, flag shared ISBN-13s
- [x] 1.6 Save clean CSV + 50-row pilot; record counts/decisions in `report/notes.md`

## Phase 2 — Ontology in Protégé (M3) ✅ — see `docs/phase-2-ontology.md`
Goal: consistent ontology meeting every brief rule.
- [x] 2.1 Generate a starter `library.owl` (21 classes, 10 object props, 11 datatype props, all axioms) — can be scripted, then opened/refined in Protégé
- [x] 2.2 Rule checklist: enumeration, cardinality, range, union, intersection, complement, functional, inverse-functional
- [x] 2.3a HermiT from Python → consistent (`scripts/check_ontology.py`)
- [x] 2.3b **(manual)** Run HermiT in Protégé → consistent
- [x] 2.4 `test_individuals.owl` with ≥10 hand individuals triggering each derived class
- [x] 2.5a Auto diagrams (`scripts/draw_diagrams.py` → `report/figures/1–3`)
- [x] 2.5b **(manual)** Reasoner screenshots (inferred classes) + OntoGraf/WebVOWL images
- [x] 2.6 `library_with_data.owl`

## Phase 3 — CSV → RDF with Python (M3) — see `docs/phase-3-rdf-conversion.md`
Goal: `rdf/books.ttl` from a re-runnable script.
- [x] 3.1 `02_convert_to_rdf.py` on the 50-row pilot → 1,848 triples
- [x] 3.2 Validate (`scripts/check_rdf.py`): counts, IRIs, 0 round-trip mismatches, 5 spot-checks, HermiT consistent + derived classes match CSV
- [x] 3.3 Run on full clean subset → `rdf/books.ttl`, 26,457 triples; `library_with_data.owl` updated
- [x] 3.4 Write modelling-decisions section (edition vs work, ISBN nodes, RatingSummary, author split)
- [x] Decided: **keep** the 12 audiobook editions (2–16 "pages"); documented as a known limitation
- [x] **(manual)** Protégé screenshots of inferred types on converted editions (`report/figures/protege/phase3_*.png`)
- [ ] **M3 package ready** (ontology files, test individuals, books.ttl, script, write-up)

## Phase 4 — Wikidata linking + GraphDB (M4) — see `docs/phase-4-wikidata-graphdb.md`
- [x] 4.1 `03_link_wikidata.py find`: 50 authors, candidate QIDs with evidence → `data/links/author_links.csv`
- [x] 4.2 **(manual)** All 50 author matches reviewed and confirmed by Qurat (`data/links/author_links.csv`)
- [x] 4.3 `rdf/links_wikidata.ttl`: 64 `owl:sameAs` links (50 authors + 14 languages)
- [x] 4.4 GraphDB repo `semantic-library` (OWL2-RL): ontology → books → links imported (`scripts/setup_graphdb.py`), endpoint tested
- [x] 4.5 **(manual)** Endpoint + visual-graph screenshots (`report/figures/graphdb/phase4_*.png`)

## Phase 5 — SPARQL for all 12 CQs (M4) ✅ — see `docs/phase-5-sparql-queries.md`
- [x] 5.0 `materialise_inferences.py`: HermiT → `rdf/inferred_hermit.ttl` (5,057 triples, all 10 classes match CSV); added to `setup_graphdb.py`
- [x] 5.1 Expected answers computed independently (CSV for CQ1–9, direct Wikidata for CQ10–12)
- [x] 5.2 `queries/cq01–cq05, cq09` local — PASS (RDFLib)
- [x] 5.3 `cq06–cq08` reasoning — PASS (RDFLib)
- [x] 5.3b Workbench screenshots (9, `report/figures/graphdb/phase5_*.png`), captured with `scripts/screenshots/capture_graphdb.mjs`
- [x] 5.4 `cq10–cq12` federated written + syntax-checked; expected answers computed
- [x] 5.4b GraphDB licence set, `setup_graphdb.py` + all 12 run on GraphDB; federated queries fixed (user agent, subquery pattern)
- [x] 5.5 `04_queries.py` (GraphDB via SPARQLWrapper, or `--local` RDFLib) + results table
- [x] 5.5b GraphDB run: **12/12 PASS** → `report/phase5_results.md`, `report/phase5_reasoning_evidence.md`

## Phase 6 — Reasoning in Python + visualisation (M4) ✅ — see `docs/phase-6-reasoning-visualisation.md`
- [x] 6.1 `05_reasoning.py` with owlready2 + HermiT: all 800 editions consistent, members per class (10/10 match CSV), before/after table → `report/phase6_reasoning.md`
- [x] 6.2 Reasoning scenarios: classification, intersection, inverse-functional identity, open world, 2 inconsistencies (with culprit diagnosis) — all PASS
- [x] 6.3 Bonus SWRL rule (AcclaimedAuthor, `ontology/rules_swrl.owl`): 144 authors, matches CSV
- [x] 6.4 Charts from SPARQL (`scripts/06_charts.py` → `report/figures/charts/`); ontology/data visuals already in `report/figures/`
- [ ] (optional, manual) Protégé SWRLTab screenshot → `report/figures/protege/phase6_swrl_rule.png`

## Phase 7 — Bonus app, report, viva (M4)
- [x] 7.1 Streamlit app (`app/app.py`) on GraphDB endpoint (+ local RDFLib fallback); 5 tabs, tested in both modes — see `docs/phase-7-streamlit-app.md`
- [ ] 7.2 Final report (10 sections per workflow guide)
- [ ] 7.3 Slides + demo rehearsal + viva prep (open world, sameAs, inference, federation)
