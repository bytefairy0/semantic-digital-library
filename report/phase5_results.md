# Phase 5 — competency-question results (GraphDB (SPARQLWrapper))

Run on 2026-12-22 01:53. Full result tables: `report/query_results/cqNN.csv`.

| CQ | Type | Query file | Question | Expected (how computed) | Expected | Actual | Result |
|---|---|---|---|---|---|---|---|
| CQ1 | local | `queries/cq01.rq` | Which book editions are listed for a specified author? | editions with author J.K. Rowling | 17 rows | 17 rows | **PASS** |
| CQ2 | local | `queries/cq02.rq` | Which editions are published by a specified publisher and available in a specified language? | editions by Gallimard in French | 11 rows | 11 rows | **PASS** |
| CQ3 | local | `queries/cq03.rq` | Which authors have editions associated with more than one publisher? | authors with > 1 publisher | 58 rows | 58 rows | **PASS** |
| CQ4 | local | `queries/cq04.rq` | Which editions were published in a specified date range? | editions published in 2000 | 31 rows | 31 rows | **PASS** |
| CQ5 | local | `queries/cq05.rq` | Which editions have the highest average rating among those with at least 1,000 ratings? | top-10 editions by rating (>= 1,000 ratings), in order | 10 rows | 10 rows | **PASS** |
| CQ6 | reasoning | `queries/cq06.rq` | Which editions have at least two verified distinct authors? | editions with >= 2 verified authors | 6 rows | 6 rows | **PASS** |
| CQ7 | reasoning | `queries/cq07.rq` | Which editions are inferred to be long or compact books based on page count? | count of Long (>= 500 p) and Compact (< 500 p) editions | LongEdition 151, CompactEdition 649 | CompactEdition 649, LongEdition 151 | **PASS** |
| CQ8 | reasoning | `queries/cq08.rq` | Which editions are inferred to be recommended because they are highly rated and popular? | editions with rating >= 4.0 and >= 1,000 ratings | 276 rows | 276 rows | **PASS** |
| CQ9 | local | `queries/cq09.rq` | Which editions share an author with a selected edition and are available in the same language? | editions sharing an author with edition/1, same language | 10 rows | 10 rows | **PASS** |
| CQ10 | federated | `queries/cq10.rq` | Which editions are written by authors with a specified country of citizenship? | editions by linked UK-citizen authors (11 authors, direct Wikidata query) | 169 rows | 169 rows | **PASS** |
| CQ11 | federated | `queries/cq11.rq` | Which authors in the graph have received awards, and what are those awards? | linked authors with awards -> number of awards (direct Wikidata query) | 38 authors, 394 awards | 38 authors, 394 awards | **PASS** |
| CQ12 | federated + reasoning | `queries/cq12.rq` | Which highly rated editions are written by authors with known birth dates in a specified period? | rating >= 4.0 editions by linked authors born 1900-1950 (22 authors) | 112 rows | 112 rows | **PASS** |
