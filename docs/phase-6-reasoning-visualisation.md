# Phase 6 — Reasoning in Python + visualisation

## What this phase does
- Runs the **HermiT** reasoner from Python (owlready2) over all 800 editions.
  - It checks that the data is **consistent**.
  - It lists the members every derived class **gained**, and compares them with the CSV.
- Shows a **before/after table**: what we asserted about six real editions, and what HermiT inferred.
- Runs **six reasoning scenarios**, including two deliberate errors that the reasoner catches. For one
  of them, the script finds out **which individuals** caused the problem.
- Adds one **SWRL rule** (bonus): an author of a highly rated edition becomes an `AcclaimedAuthor`.
- Draws three **result charts** from SPARQL queries.

## Why it matters for KRR
Phases 2–5 *use* the reasoner. This phase *shows* what it does:
- a fact appears that nobody typed (classification);
- a definition built from other definitions works (intersection);
- two records turn out to be one thing (identity);
- missing information is not treated as false (open world);
- contradictions are rejected (consistency).

The SWRL rule shows a second kind of reasoning: an if-then **rule**, next to the OWL class definitions.

## How to run
```bash
.venv/bin/python scripts/05_reasoning.py   # reasoning + scenarios + SWRL  (~1.5 min, needs Java)
.venv/bin/python scripts/06_charts.py      # charts from SPARQL (RDFLib, no GraphDB needed)
```
Windows: use `.venv\Scripts\python`. `matplotlib` was added to `requirements.txt`; install it with
`pip install -r requirements.txt`.

## Steps and results (`report/phase6_reasoning.md`, OVERALL: PASS)
1. **All 800 editions.**
   - HermiT runs in 8 batches of 100 editions (the same method as Phase 5, about 1 minute).
   - Every batch is consistent.
   - Every derived class has **0 asserted and 6–649 inferred** members. All 10 match the CSV exactly.
2. **SWRL.** The rule is `HighlyRatedEdition(?e) ∧ schema:author(?e, ?a) → AcclaimedAuthor(?a)`.
   - It gives **144 of 286 authors**, and the CSV expects 144.
   - The rule needs `HighlyRatedEdition`, which is itself inferred (rating ≥ 4.0). So the OWL
     reasoning and the rule work together.
3. **Before/after table** for six real editions. Each is asserted only as `BookEdition`, and HermiT
   adds 3–6 classes. Examples:
   - HP Half-Blood Prince (652 p., 4.57★) → Long, HighlyRated, Popular, Recommended, English.
   - Freakonomics → MultiAuthor.
   - *La Place de la Concorde Suisse* → NonEnglish, Short.
   - Anna Karenina (4.05★, 474 ratings) → HighlyRated but **not** Recommended.
4. **Scenarios** (all PASS):

| # | Scenario | What happens |
|---|---|---|
| S1 | Classification | Only "650 pages" is asserted → inferred `LongEdition` |
| S2 | Intersection | 4.3★ with 5,000 ratings → `RecommendedEdition`; 4.3★ with 500 ratings → only `HighlyRatedEdition` |
| S3 | Inverse-functional identity | A record with no page count shares an ISBN-13 with a 650-page edition → it becomes `LongEdition`, because they must be the same edition |
| S4 | Open world | Without `owl:AllDifferent`, a French edition is **not** NonEnglish and two author names are **not** MultiAuthor (the names could be the same thing). With it, both are inferred |
| S5 | Inconsistency in real data + diagnosis | 12 real editions are consistent. Copying edition/5's ISBN-13 onto edition/13 makes them INCONSISTENT. Taking one edition out at a time finds the culprits: **edition/5 and edition/13** |
| S6 | Wrong class assertion | A 6-page edition asserted as `LongEdition` is INCONSISTENT, because Short/Medium/Long are disjoint |

5. **Charts** (`report/figures/charts/`). Each chart is a SPARQL query over books.ttl + HermiT
   inferences:
   - `1_editions_per_language.png`: English 618, Spanish 91, French 48, …
   - `2_rating_per_publisher.png`: the 12 biggest publishers. Dover has the highest average rating
     (4.10) and Simon & Schuster the lowest (3.84).
   - `3_inferred_class_sizes.png`: members per derived class, all of them inferred.

The other visualisations are already there:
- ontology: `report/figures/1–3_*.png`, `protege/ontograf.png`, `protege/protege_inferred_hierarchy.png`;
- data graph: `graphdb/phase4_graph_rowling.png`, `graphdb/phase4_graph_good_omens.png`.

## Outputs
| File | What it is |
|---|---|
| `scripts/05_reasoning.py` | Reasoning, before/after table, scenarios, SWRL |
| `scripts/06_charts.py` | The three charts |
| `scripts/materialise_inferences.py` | Refactored: `prepare()` and `reason_in_batches()` can now be reused (same output) |
| `report/phase6_reasoning.md` | All tables and scenario results, for the report |
| `report/phase6_class_members.csv` | One row per inferred membership (class, bookID, title) |
| `ontology/rules_swrl.owl` | `AcclaimedAuthor` + the SWRL rule; imports library.owl, so it opens in Protégé |
| `rdf/inferred_swrl.ttl` | The 144 `AcclaimedAuthor` memberships (not loaded into GraphDB) |
| `report/figures/charts/*.png` | The charts |

## Manual steps (optional)
- **Protégé SWRL screenshot.**
  1. Open `ontology/rules_swrl.owl`; the catalog file finds library.owl.
  2. Go to Window → Tabs → **SWRLTab** (or the *Rules* view).
  3. Screenshot the rule and save it as `report/figures/protege/phase6_swrl_rule.png`.
- **GraphDB** (only if the app should show acclaimed authors): add `rdf/inferred_swrl.ttl` to `FILES`
  in `setup_graphdb.py`.

## Known limitations
- Reasoning runs in batches because one HermiT run over everything takes about 33 minutes. This is
  safe because each edition's classes depend only on its own facts. The SWRL rule's body also uses
  one edition at a time, so taking the union over the batches gives the full answer.
- owlready2 does not return the `owl:sameAs` that HermiT infers. S3 shows the identity through what
  follows from it: the copy inherits the page count and becomes `LongEdition`.
- The S5 diagnosis removes one edition at a time (12 extra reasoner runs). That is fine for a small
  sample, but it is not a full explanation like Protégé's "Explain inconsistency".
- "Acclaimed" means at least one edition rated ≥ 4.0. That is a simple, stated threshold, not a
  literary judgement.

## Viva angle
- *"What did the reasoner add?"* Every derived-class membership. The converted data asserts only
  `BookEdition`; 3,454 class memberships were inferred.
- *"Why did you need `owl:AllDifferent`?"* Because of the open-world and no-unique-name assumptions.
  S4 shows the same data with and without it.
- *"How do you find what causes an inconsistency?"* S5: take one individual out at a time. If the
  data becomes consistent again, that individual is involved. Edition/5 and edition/13 can't be one
  edition, but the shared ISBN-13 says they must be.
- *"OWL vs SWRL?"* OWL defines classes from an individual's own properties. A rule can pass a fact
  along a relation, from a book to its author: "if a book is highly rated, its author is acclaimed".
  We could also write that one in OWL (`Author ⊓ ∃authoredEdition.HighlyRatedEdition`), but the rule
  form is easier to read and shows the course's rule-language topic.
