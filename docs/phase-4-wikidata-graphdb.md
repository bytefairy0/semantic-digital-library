# Phase 4 — Wikidata links and GraphDB

**Status:** all 64 links done (50 authors, 14 languages). Everything is imported into GraphDB and the endpoint works.
Only the screenshots are left.

## What this phase does
1. Links our authors and languages to the same people and languages on **Wikidata**, with `owl:sameAs`.
2. Loads the ontology, the 800 editions and the links into **GraphDB**, which gives us a live SPARQL
   endpoint.

## Why it matters for KRR
- Our CSV knows nothing about an author except the name. Once `author/j-k-rowling` is linked to
  `wd:Q34660`, a query can fetch her citizenship, awards and birth date from Wikidata (CQ10–CQ12).
- Links to other datasets are what make data "5-star" linked data.

## How to run
On Windows use `.venv\Scripts\python`, on Mac/Linux `.venv/bin/python`.
```bash
python scripts/03_link_wikidata.py find    # suggests matches -> data/links/*.csv
# a person checks data/links/author_links.csv and fills in checked_by
python scripts/03_link_wikidata.py build   # writes rdf/links_wikidata.ttl
python scripts/setup_graphdb.py            # creates the repository, imports everything, prints counts
```
GraphDB must be running and have a licence set for the last command.

## Steps
1. **Pick 50 authors:** all co-authors, then the authors with the most editions.
2. **Find candidates:** people on Wikidata whose name or alias is exactly our author's name. The
   Wikidata search API is only a fallback, because it limits how many requests we can send.
3. **Score them:** the candidate must be a human and a writer. The best one is the candidate with the
   most of *our* book titles listed under them on Wikidata.
4. **Check by hand:** a team member confirms each row and writes their name in `checked_by`.
5. **Build:** only rows with a `checked_by` become `owl:sameAs` links.
6. **Languages:** matched by ISO 639 code, which identifies a language exactly.
7. **GraphDB:** repository `semantic-library`, ruleset OWL2-RL, import order ontology → books → links.

## Outputs
| File | What it is |
|---|---|
| `data/links/author_links.csv` | 50 suggested matches with evidence, and who checked them |
| `data/links/language_links.csv` | 14 language matches |
| `rdf/links_wikidata.ttl` | The `owl:sameAs` links |
| GraphDB `semantic-library` | Endpoint `http://localhost:7200/repositories/semantic-library` |

## Known limitations
- **Not every author is linked.** We link up to 50 of 286. A missing link is only missing
  information; a wrong one would merge two different people.
- **OWL2-RL is weaker than HermiT.** It does not support number ranges (`pages < 200`,
  `rating ≥ 4.0`), "at least 2 authors", or membership in a complement class. So GraphDB does
  not infer Short/Medium/Long, Compact, HighlyRated, Popular, Recommended, MultiAuthor or NonEnglish
  (confirmed after import: 0 members); HermiT does (Phase 3). GraphDB does infer EnglishEdition (618)
  and the ISBN-10/13 identifier classes (800 each). Phase 5 needs those classes for CQ6–CQ8; one solution is to export HermiT's results and load them too.

- **Double rows.** With `owl:sameAs`, each linked author or language counts under both IRIs (ours and
  Wikidata's), e.g. 336 authors = 286 + 50. Use `SELECT DISTINCT` or `COUNT(DISTINCT ?title)`-style
  queries, or filter on our own IRIs.

## Viva angle
- *"How do you know the links are right?"* Each candidate had to be a writer with our own book titles
  on Wikidata, and then a person checked it. `checked_by` records who.
- *"What does `owl:sameAs` mean?"* Both IRIs name the same thing, so every fact about one holds for
  the other. That is why a wrong link is serious.
- *"Why does GraphDB infer less than HermiT?"* OWL2-RL is a rule-based subset of OWL that scales to
  large data. HermiT covers full OWL 2 DL, but took 33 minutes on 800 books.
