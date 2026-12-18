# Phase 0 — Environment setup

## What this phase does
Prepares the project so every later phase has a place to put its files and the tools it needs.
No knowledge-graph work happens here. It just removes "it doesn't run on my laptop" problems before
they start.

## What was created
| Item | Purpose |
|---|---|
| `data/ ontology/ scripts/ rdf/ queries/ app/ report/` | One folder per kind of artifact, following the workflow guide's layout |
| `.venv/` | Python virtual environment, so packages don't clash with the system Python |
| `requirements.txt` | The packages: pandas (cleaning), rdflib (RDF + SPARQL in code), owlready2 (reasoner from Python), SPARQLWrapper (query GraphDB/Wikidata), kaggle (download), streamlit (bonus app) |
| `.gitignore` | Keeps the venv, the raw CSV and secrets out of git |
| `scripts/00_download.sh` | Downloads the dataset from Kaggle into `data/raw/` |
| `instructions.md` + `CLAUDE.md` | Rules and conventions for Claude (namespaces, URI scheme, never push) |
| `.claude/settings.json` | Technically blocks `git push` for Claude; the team pushes themselves |
| `docs/PHASES.md` | Checklist of all phases |
| `report/notes.md` | Running notes (counts, decisions) that feed the final report |

## How to set up on another machine
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
./scripts/00_download.sh
```
Java 17 or newer is required for the HermiT reasoner (owlready2 and Protégé).

## Installed by hand (not scripted)
- **Protégé** (desktop): ontology editing and the HermiT reasoner (Phase 2).
- **GraphDB Free**: SPARQL endpoint at `http://localhost:7200` (Phase 4).

## Viva angle
"Why a virtual environment / pinned requirements?" → Reproducibility: anyone can re-run every script
and get the same RDF.
