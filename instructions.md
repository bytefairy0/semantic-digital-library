# Instructions for Claude — Semantic Digital Library (AI311 KRR project)

## Project in one paragraph
AI311 Knowledge Representation & Reasoning semester project (Fall 2026, instructor Engr. Aneeqa Ramzan).
Team: Rabia Yasin, Qurat Ulain Ahmed. We turn the Kaggle **Goodreads-books** CSV
(`jealousleopard/goodreadsbooks`) into a small, well-modelled **OWL knowledge graph** of book editions,
authors, publishers, languages and ISBNs; link authors/languages to **Wikidata**; publish it in
**GraphDB**; and answer 12 competency questions with local, reasoning and federated SPARQL.
Quality of modelling, reasoning and linking matters more than data size (target 500–1,000 clean rows,
50-row pilot first).

Source documents (read these when in doubt — they are the spec):
- `docs/KRR_Project_Fall2026.pdf` — course brief, ontology rules, rubric
- `docs/Semantic-Digital-Library-Proposal-Updated.pdf` — our approved proposal (CQs, T-Box, axioms)
- `docs/Semantic Digital Library — Project Workflow Guide (1).pdf` — phase-by-phase workflow
- `docs/PHASES.md` — our working phase plan and progress tracker

## HARD RULES
1. **Never push to GitHub.** Do not run `git push`, `gh pr create`, `gh repo ...`, or anything that sends
   code to a remote. The team pushes themselves. Local `git add` / `git commit` only when the user asks.
   (Also enforced by a deny rule in `.claude/settings.json`.)
2. **Work phase by phase.** Only do the phase/step the user asks for. At the end of a step, summarise what
   was done, update the checkbox in `docs/PHASES.md`, and stop for review.
3. **Do not invent data.** Missing/invalid values stay missing. Never assert an `owl:sameAs` link that was
   not verified (wrong sameAs costs more marks than a missing one).
4. **IRIs must match exactly** between the ontology (Protégé) and the Python scripts.
5. Don't modify the PDFs in `docs/`; they are reference material.
6. **Every phase gets an explainer doc** at `docs/phase-<N>-<name>.md`, written when the phase finishes.
   It covers: what the phase does, why it matters for KRR, how to run it, the steps, the outputs, known
   limitations, and the viva angle. Keep it simple enough for the whole team to explain.
   Existing: `docs/phase-0-setup.md`, `docs/phase-1-data-preparation.md`, `docs/phase-2-ontology.md`, `phase-3-rdf-conversion.md`,
   `phase-4-wikidata-graphdb.md`, `phase-5-sparql-queries.md`, `phase-6-reasoning-visualisation.md`, `phase-7-streamlit-app.md`.

## Environment
- Python venv: `.venv/` (Python 3.14). Activate with `source .venv/bin/activate`, or call `.venv/bin/python`.
- Dependencies: `requirements.txt` (pandas, rdflib, owlready2, SPARQLWrapper, requests, kaggle, streamlit).
- Java 21 is installed (needed by owlready2's HermiT/Pellet reasoner).
- Dataset download: `scripts/00_download.sh` (Kaggle credentials are in `~/.kaggle/`). Raw CSV is git-ignored.
- External tools the team runs by hand: **Protégé** (HermiT reasoner, OntoGraf), **GraphDB Free**
  (`http://localhost:7200`, repo `semantic-library`, ruleset OWL2-RL), WebVOWL, optional OpenRefine.

## Folder layout
```
data/raw/            books.csv from Kaggle (not committed)
data/clean/          books_clean.csv (+ pilot_50.csv)
ontology/            library.owl (no individuals), library_with_data.owl, test_individuals.owl, rules_swrl.owl
scripts/             00_download.sh, 01_clean.py, build_ontology.py, check_ontology.py, draw_diagrams.py, 02_convert_to_rdf.py, check_rdf.py, setup_graphdb.py,
                     materialise_inferences.py, 03_link_wikidata.py,
                     04_queries.py, 05_reasoning.py, 06_charts.py
rdf/                 books.ttl, links_wikidata.ttl, inferred_hermit.ttl, inferred_swrl.ttl
queries/             cq01.rq ... cq12.rq  (question as a comment on line 1)
app/                 app.py (Streamlit bonus; theme in .streamlit/config.toml)
report/              report notes, figures/ (screenshots, charts)
```

## Modelling conventions (from the proposal — keep consistent)
- Ontology namespace: `lib:` = `http://example.org/library#`
- Data base URI: `http://example.org/library/`
  - `edition/{bookID}`, `author/{slug}`, `publisher/{slug}`, `language/{code}`, `isbn13/{value}`,
    `isbn10/{value}`, `edition/{bookID}/rating`
- Reused vocabularies: `schema:` = `https://schema.org/`, `dcterms:` = `http://purl.org/dc/terms/`,
  plus rdf/rdfs/owl/xsd. Wikidata: `wd:` / `wdt:`.
- Central class is `lib:BookEdition` (an edition/catalogue entry, not an abstract work).
- Numbers and dates are typed literals (`xsd:integer`, `xsd:decimal`, `xsd:dateTime`), never plain strings.
  Dates use `xsd:dateTime` at midnight (`2006-09-16T00:00:00`) because HermiT rejects `xsd:date`
  (not in the OWL 2 datatype map).
- Language codes normalised (`en-US`, `en-GB`, `eng` → `en`).
- Open-world: assert `owl:AllDifferent` for authors of multi-author editions and for language individuals,
  and make `schema:inLanguage` functional, so MultiAuthor/NonEnglish classification can fire.

## Style
- Small, readable scripts runnable from the repo root (`.venv/bin/python scripts/01_clean.py`).
- Print counts at each step (rows in/out, triples, etc.) — these numbers go into the report.
- When a step produces something the report needs (counts, decisions, screenshots to take), note it in
  `report/notes.md`.
- Explain things simply; the team must be able to defend every choice in the viva.
