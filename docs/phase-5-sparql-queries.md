# Phase 5 — SPARQL queries for the 12 competency questions

## What this phase does
Answers each of the 12 competency questions (CQs) from the proposal with a saved SPARQL query.
- **Local** queries (CQ1–5, CQ9) use only our graph.
- **Reasoning** queries (CQ6–8) ask for classes the reasoner inferred.
- **Federated** queries (CQ10–12) join our graph with live Wikidata through the `owl:sameAs` links.

Every query is checked against an **expected answer that was computed independently**, not from the
RDF. A query that returns *something* is not proof that it is correct.

## Why it matters for KRR
The CQs were the requirements we designed the ontology for (Phase 2). If every CQ is answered
correctly, the ontology, the conversion, the reasoning and the links all work together. The
federated queries show what linked data adds: our CSV has no citizenship, awards or birth dates, but
the graph can answer questions about them.

## How to run
```bash
.venv/bin/python scripts/materialise_inferences.py   # HermiT -> rdf/inferred_hermit.ttl  (~1 min)
.venv/bin/python scripts/setup_graphdb.py            # (re)load GraphDB, now incl. the HermiT graph
.venv/bin/python scripts/04_queries.py               # all 12 CQs on GraphDB, compare with expected
.venv/bin/python scripts/04_queries.py --local       # CQ1-9 with RDFLib, no GraphDB needed
```
Windows: use `.venv\Scripts\python`.

## The CQs
| CQ | Type | Question (parameter) | Expected answer, and how it was computed |
|---|---|---|---|
| 1 | local | Editions by an author (J.K. Rowling) | 17 (CSV) |
| 2 | local | Editions by a publisher in a language (Gallimard, French) | 11 (CSV) |
| 3 | local | Authors with editions from > 1 publisher | 58 authors (CSV) |
| 4 | local | Editions published in a date range (year 2000) | 31 (CSV) |
| 5 | local | Top-10 rated editions with ≥ 1,000 ratings | exact ordered list (CSV); ties broken by rating count, then ID |
| 6 | reasoning | Editions with ≥ 2 verified authors (`MultiAuthorEdition`) | 6 (CSV) |
| 7 | reasoning | Long vs compact editions (`LongEdition`, `CompactEdition`) | 151 / 649 (CSV) |
| 8 | reasoning | Recommended editions (`RecommendedEdition`) | 276 (CSV) |
| 9 | local | Same author and same language as a selected edition (edition/1, HP Half-Blood Prince) | 10 (CSV) |
| 10 | federated | Editions by authors with a citizenship (UK, `wd:Q145`) | 169 editions, 11 authors (direct Wikidata query) |
| 11 | federated | Linked authors with awards, and which awards | 38 authors, 394 awards (direct Wikidata query) |
| 12 | federated + reasoning | `HighlyRatedEdition`s by authors born 1900–1950 | 112 editions, 22 authors (direct Wikidata query) |

**The expected answers for CQ10–12 come from Wikidata, so they can change** if Wikidata is edited.
The script recomputes them every run, so expected and actual always come from the same Wikidata
state. The numbers above are from 2026-12-22.

## Results
**All 12 CQs PASS on GraphDB**, run from Python with SPARQLWrapper (`report/phase5_results.md`):
- local and reasoning queries: under 0.1 s each;
- federated queries: 5–12 s each.

CQ1–9 also pass with RDFLib (`report/phase5_results_local.md`).

Reasoning evidence (`report/phase5_reasoning_evidence.md`):
- **Every derived class has 0 members asserted in `books.ttl`**, but 6–649 members after HermiT. The
  reasoner produced all of these facts.
- **GraphDB's own OWL2-RL rules**, comparing *Include inferred* OFF and ON:
  - `schema:Book` goes 0 → 800 (from `BookEdition ⊑ schema:Book`);
  - `schema:Person` goes 0 → 336;
  - `lib:authoredEdition`, the inverse of `schema:author`, goes 0 → 336 authors.
  - The 336 is our 286 authors plus the 50 Wikidata IRIs that `owl:sameAs` merges with them.

## Key design decisions
- **HermiT inferences are exported into GraphDB** (`rdf/inferred_hermit.ttl`, named graph
  `…/graph/hermit-inferences`).
  - GraphDB's OWL2-RL rules cannot evaluate number ranges (`pages < 200`), "at least 2 authors" or
    complements. Without this file, CQ6–8 would return 0 rows.
  - HermiT runs in batches of 100 editions, which takes about 1 minute; one run over everything took
    33 minutes. This is safe because each edition is classified only from its own facts.
  - The result matches the CSV-predicted members of all 10 classes exactly.
- **Federation runs in GraphDB, not RDFLib.** RDFLib's `SERVICE` sends one HTTP request per local
  result row, with a generic user agent that Wikidata rejects (HTTP 502). GraphDB batches the bindings
  into the `SERVICE` call, which is how federation is meant to work.
- **Filter locally first, then call Wikidata (a subquery forces the order).**
  - Each federated query starts with an inner `{ SELECT DISTINCT ?wd … }` that gets our 50 verified
    Wikidata IRIs. Only those are sent to Wikidata in the `SERVICE` call, and the editions are joined
    back locally afterwards.
  - Measured on CQ11: the flat query took 25 s without labels and hit Wikidata's 60 s timeout with
    labels. The subquery version took **5 s**.
  - Sending one row per *edition* instead of per author made CQ10 take 140 s, because GraphDB sent
    hundreds of duplicate IRIs.
- **GraphDB needs a descriptive User-Agent.**
  - Wikidata rejects requests carrying Java's default user agent: *"Please set a user-agent and
    respect our robot policy"*.
  - Start GraphDB with `scripts/start_graphdb.sh`, which sets
    `JAVA_TOOL_OPTIONS=-Dhttp.agent=SemanticDigitalLibrary-StudentProject/1.0…`.
  - On Windows, set `JAVA_TOOL_OPTIONS` once with `setx` (the command is in the script's comments),
    then restart GraphDB.
- **Wikidata rate limits.**
  - Wikidata allows about 60 s of query time per minute per client. After a few slow queries it
    stops answering for a while (*"query.wikidata.org failed to respond"*).
  - If that happens, wait 2–3 minutes and run again. Don't run the federated queries in a fast loop.
- **`owl:sameAs` side effects.**
  - With sameAs reasoning on, an author has two IRIs: ours and Wikidata's.
  - So the queries filter `?author` to our namespace and `?wd` to `wikidata.org/entity/`, and use
    `DISTINCT`. Otherwise rows would be duplicated.
- **String comparison uses `STR(?name) = "…"`.** Names are typed `xsd:string`, and engines differ on
  whether a plain `"…"` matches a typed one.

## Outputs
| File | What it is |
|---|---|
| `queries/cq01.rq … cq12.rq` | One query per CQ; the question is in the first line |
| `scripts/materialise_inferences.py` | HermiT → `rdf/inferred_hermit.ttl` (5,057 triples), validated against the CSV |
| `scripts/04_queries.py` | Runs the queries, computes expected answers, writes the results table |
| `report/query_results/cqNN.csv` | The full result of each query |
| `report/phase5_results.md` / `_local.md` | The CQ / file / expected / actual / PASS-FAIL table for the report |
| `report/phase5_reasoning_evidence.md` | Members per derived class: asserted / GraphDB OWL2-RL / + HermiT (GraphDB run only) |

## Manual steps (GraphDB)
1. Done: licence set, `setup_graphdb.py` and `04_queries.py` run (12 × PASS). On another laptop,
   start GraphDB with `scripts/start_graphdb.sh`, or set `JAVA_TOOL_OPTIONS` on Windows; see
   "GraphDB needs a descriptive User-Agent" above.
2. Keep GraphDB running for the screenshots.
3. **Screenshots: done automatically** (9 files `report/figures/graphdb/phase5_*.png`). To retake them, with GraphDB running:
   `node scripts/screenshots/capture_graphdb.mjs` (headless Chrome; add e.g. `cq10` to retake one).
   To take them by hand instead, go to Workbench → SPARQL. Paste the query file and run it. Then take:
   - **CQ1, CQ5:** one screenshot each (local).
   - **CQ8:** run it → 276 rows; screenshot. Then run
     `SELECT (COUNT(*) AS ?n) WHERE { GRAPH <http://example.org/library/graph/books> { ?x a <http://example.org/library#RecommendedEdition> } }`
     → 0; screenshot. This shows that nothing is asserted and HermiT inferred everything.
   - **GraphDB inference on/off:** run
     `SELECT (COUNT(*) AS ?n) WHERE { ?x a <https://schema.org/Book> }` with the **>>** toggle
     *Include inferred* ON (800) and OFF (0). Screenshot both; this is GraphDB's own OWL2-RL
     reasoning.
   - **CQ10, CQ11, CQ12:** one screenshot each (federated). Each takes 5–30 s. Wait about 10 s
     between them, because of Wikidata's rate limit.
   - Save them as `report/figures/graphdb/phase5_*.png`.

## Known limitations
- The federated answers depend on Wikidata being online and on its current content.
- Only our 50 linked authors (of 286) can appear in CQ10–12. Missing links mean missing answers,
  never wrong ones.
- CQ10 uses Wikidata's "United Kingdom" (`Q145`). Authors whose citizenship is recorded as the older
  "United Kingdom of Great Britain and Ireland" (`Q174193`), e.g. Dickens and Austen, do not match.
  That is how Wikidata models history.
- `rdf/inferred_hermit.ttl` is a snapshot. Regenerate it after any change to the ontology or the data.

## Viva angle
- *"How do you know a query is correct?"* The expected answer was computed from the CSV, or from a
  direct Wikidata query, before running it, and compared automatically. A PASS is an exact match of
  the edition sets, not only of the counts.
- *"Why does GraphDB need HermiT's output?"* OWL2-RL is a rule subset that is fast on big data but
  cannot do number ranges, cardinality or complement. HermiT does full OWL 2 DL, and we store its
  conclusions as a clearly separate graph.
- *"How does a federated query work?"* Our graph finds the books and the Wikidata IRIs. GraphDB then
  sends only those IRIs to Wikidata's endpoint in a `SERVICE` call and joins the answers back in.
