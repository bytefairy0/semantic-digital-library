# Phase 5 — reasoning evidence

## 1. Derived classes: nothing asserted, everything inferred by HermiT

| Class | Asserted in books.ttl | After HermiT (graph hermit-inferences) |
|---|---|---|
| ShortEdition | 0 | 188 |
| MediumEdition | 0 | 461 |
| LongEdition | 0 | 151 |
| CompactEdition | 0 | 649 |
| HighlyRatedEdition | 0 | 398 |
| PopularEdition | 0 | 525 |
| RecommendedEdition | 0 | 276 |
| MultiAuthorEdition | 0 | 6 |
| EnglishEdition | 0 | 618 |
| NonEnglishEdition | 0 | 182 |

No edition is asserted to be in any derived class. GraphDB's OWL2-RL rules cannot evaluate data
ranges, cardinality or complement, so these come from HermiT (rdf/inferred_hermit.ttl).
(OWL2-RL alone does infer EnglishEdition = 618, measured in Phase 4 before the HermiT graph existed.)

## 2. GraphDB's own OWL2-RL inference (Include inferred OFF vs ON)

| Pattern | Inferred OFF | Inferred ON |
|---|---|---|
| members of schema:Book (BookEdition ⊑ schema:Book) | 0 | 800 |
| members of schema:Person (Author ⊑ schema:Person) \* | 0 | 336 |
| authors with lib:authoredEdition (inverse of schema:author) \* | 0 | 336 |

\* 336 = our 286 authors + the 50 Wikidata IRIs, which owl:sameAs makes the same individuals as our authors.
