# Phase 7 (part 1) — Streamlit app (bonus)

The report, slides and viva prep are the other parts of Phase 7. They are not covered here.

## What this part does
`app/app.py` is a small web app for end users, built on the knowledge graph. **Every screen is a
SPARQL query.** The app never reads the CSV.

| Tab | What it shows | KRR point |
|---|---|---|
| 🔎 Search | Filter editions by author, title, language, minimum rating, minimum number of ratings, and **inferred class** (Recommended, Long, Multi-author…) | The class filters only work because a reasoner filled those classes |
| 📖 Edition & reasoning | One edition's facts, then its classes in three groups: asserted in the data, **inferred by HermiT** (with the reason, e.g. "652 pages ≥ 500"), and **inferred by GraphDB OWL2-RL** (e.g. `schema:Book`). Also lists the same author's editions in the same language (CQ9) | Asserted vs inferred knowledge |
| 🌍 Authors & Wikidata | Stats for each of the 50 linked authors, the *Acclaimed author* badge (the SWRL rule), and **live Wikidata facts** (birth, birthplace, citizenship, awards, portrait) | Linked data and federation through `owl:sameAs` |
| ❓ Competency questions | Runs any of the 12 saved queries from `queries/` | The CQs are answered by the graph |
| 📊 Overview | Counts, editions per language, size of each inferred class | Visualisation |

The **"Show the SPARQL"** switch in the sidebar shows the query behind every screen, which is useful in
the demo.

## Why it matters for KRR
It is the course's bonus item: "an end-user application that uses the graph as its back end". It also
makes the viva demo easy. One click shows a fact the reasoner added, and another shows a fact that
only Wikidata knows.

## How to run
1. Start GraphDB: `scripts/start_graphdb.sh`. On Windows, start GraphDB after setting
   `JAVA_TOOL_OPTIONS`.
2. Start the app:
   ```bash
   .venv/bin/streamlit run app/app.py
   ```
   On Windows: `.venv\Scripts\streamlit run app/app.py`.
3. Open http://localhost:8501.

**No GraphDB?** The sidebar switches to **Local files (RDFLib)** automatically.
- It loads the same RDF files, in the same named graphs.
- Search, edition, CQ1–9 and the overview give the same answers.
- Wikidata look-ups and GraphDB's own OWL2-RL classes are not available in this mode.

Use a different endpoint with `GRAPHDB_ENDPOINT=http://host:7200/repositories/semantic-library`.

## Design
- **Palette:** cream `#FBEED2` (background), mauve `#AA817E` (main colour, GraphDB chips), peach
  `#FCCEAB` (cards, header), sage `#A19D70` (HermiT chips, charts), brown `#504027` (text, sidebar).
- **Fonts** (Google Fonts): *Cormorant Garamond* for headings and *Nunito Sans* for text.
- The theme is in `.streamlit/config.toml`, and the small style touches (chips, cards) are in
  `app/app.py`.

## Testing done
The same checks were run in both modes (GraphDB and local), with Streamlit's `AppTest`:
- Search "rowling" → **17** editions; adding *Recommended* → **14**. Both match the CSV.
- French → **48**.
- An injection attempt (`x" } DROP ALL #`) matches 0 editions and runs nothing. All user text is
  escaped into a SPARQL string.
- Edition/80 (French) → Short, Compact, NonEnglish. Edition/1202 (Freakonomics) → MultiAuthor and
  others.
- CQ6 → 6 rows. No exceptions on any tab.
- Wikidata author card (J.K. Rowling): born 1965-07-31 in Yate, United Kingdom, 28 awards. Takes about
  1.5 s.

Screenshots are in `report/figures/app/app_0…4_*.png`.

## Known limitations
- Wikidata look-ups need GraphDB and the internet, and Wikidata limits how often a client can ask. If
  it doesn't answer, wait a minute.
- **Portraits** come from Wikimedia Commons. On this laptop's network Commons could not be reached (a
  TLS error), so the app shows a monogram card instead of a broken image. On other networks the photo
  appears.
- The Acclaimed-author badge shows the SWRL rule's result, computed in the query as "has a
  HighlyRatedEdition". The SWRL output itself (`rdf/inferred_swrl.ttl`) is not loaded into GraphDB.

## Viva angle
- *"Where does the app get its data?"* From GraphDB's SPARQL endpoint. Turn on "Show the SPARQL" to
  see the queries.
- *"Show me a fact nobody typed in."* Edition tab → the HermiT chips. Each one comes with the reason
  for it.
- *"What did linking to Wikidata add?"* Authors tab: birth date, citizenship and awards are not in our
  CSV, and arrive through `owl:sameAs` + `SERVICE`.
- *"Is the search box safe?"* User text is escaped into a SPARQL string literal, and IRIs are checked
  before use. We tested an injection string and it matched nothing.
