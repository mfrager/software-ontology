## 42. Query catalog

The ontology is designed around questions the construction engine must ask.

| Question | Graph pattern |
| --- | --- |
| Find compatible implementations | `?impl a core:Implementation ; core:providesCapability ?cap ; core:hasVersion ?v ; core:hasContract ?c . ?c core:verifiedBy ?evidence .` |
| Requirements with no implementation | `?req a requirement:Requirement . FILTER NOT EXISTS { ?artifact core:satisfies ?req }` |
| Unverified UI interactions | `?i a interaction:InteractionPattern . FILTER NOT EXISTS { ?test test:testsInteraction ?i }` |
| Artifacts affected by changed requirement | `?artifact core:satisfies+ ?req` plus dependency, contract, test, and generated-file traversal |
| Views exposing an entity | `?view ui:representsEntity crm:Opportunity` |
| Stale artifacts | `?artifact core:requires|core:hasDependency ?dep . ?dep core:hasLifecycleState governance:Deprecated` |
| Missing authorization coverage | `?view ui:representsEntity ?entity . FILTER NOT EXISTS { ?view auth:usesPolicy ?p }` |
| Compositions lacking current verification | `?comp a composition:Composition . FILTER NOT EXISTS { ?comp test:verifiedBy ?ev . ?ev test:artifactVersion ?compVersion }` |
| Data lineage for a metric | Follow `bi:measures`, `lineage:derivedFromData`, and `lineage:transformedBy` from `bi:Metric`. |
| Unresolved context questions | `?inv a context:RecursiveInvestigation ; context:unresolvedQuestion ?q .` |

Queries are part of the specification. Each new module must add its expected queries and validate that its properties support them.

---

