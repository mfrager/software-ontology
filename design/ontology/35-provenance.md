## 35. Provenance, confidence, and evidence (`provenance:`)

**Purpose:** Make origin, derivation, confidence, and history foundational. Use PROV-O as the base.

### 35.1 Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `provenance:ProvenanceRecord` | `prov:Entity` | Record describing origin of an object. |
| `provenance:EngineeringActivity` | `prov:Activity` | Engineering activity that creates or modifies objects. |
| `provenance:KnowledgeSource` | `prov:Entity` | Original information source. |
| `provenance:Evidence` | `prov:Entity` | Support for a claim; superclass of `test:VerificationEvidence`. |
| `provenance:SourceSnapshot` | `source:SourceSnapshot` | Captured source state. |
| `provenance:StatementAnnotation` | `core:KnowledgeObject` | Statement-level provenance annotation. |
| `provenance:ClaimContext` | `core:KnowledgeObject` | Context in which a statement was asserted. |
| `provenance:DerivationRecord` | `prov:Entity` | Record of a derivation step. |

### 35.2 Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `provenance:derivedFrom` | Object | `core:KnowledgeObject` → `core:KnowledgeObject` | Subproperty of `prov:wasDerivedFrom`; equivalent to `core:derivedFrom`. |
| `provenance:generatedBy` | Object | `core:KnowledgeObject` → `prov:Activity`/`core:KnowledgeObject` | Subproperty of `prov:wasGeneratedBy`. |
| `provenance:attributedTo` | Object | `core:KnowledgeObject` → `prov:Agent` | Attribution; subproperty of `prov:wasAttributedTo`. |
| `provenance:hasSource` | Object | `core:KnowledgeObject` → `provenance:KnowledgeSource`/`source:Source` | Source reference. |
| `provenance:hasConfidence` | Datatype | `core:KnowledgeObject` → `xsd:decimal` | Alias of `core:confidence`. |
| `provenance:sourceType` | Object | `provenance:KnowledgeSource` → `skos:Concept` | Authoritative spec, framework docs, research paper, repository, internal template, LLM proposal, successful implementation, verification result. |
| `provenance:assertedBy` | Object | `provenance:StatementAnnotation` → `prov:Agent` | Asserting agent. |
| `provenance:inferredBy` | Object | `provenance:StatementAnnotation` → `prov:Activity` | Inference activity. |
| `provenance:verifiedBy` | Object | `provenance:StatementAnnotation` → `test:VerificationEvidence` | Evidence. |
| `provenance:disputedBy` | Object | `provenance:StatementAnnotation` → `prov:Agent`/`knowledge:Claim` | Challenger. |
| `provenance:annotationSubject` | Object | `provenance:StatementAnnotation` → `rdf:Statement`/`core:KnowledgeObject` | Annotated statement or subject. |
| `provenance:annotationProperty` | Object | `provenance:StatementAnnotation` → `rdf:Property` | Statement predicate. |
| `provenance:annotationObject` | Object | `provenance:StatementAnnotation` → `core:KnowledgeObject`/`xsd:anyLiteral` | Statement object. |
| `provenance:inContext` | Object | `provenance:StatementAnnotation` → `prov:NamedGraph`/`provenance:ClaimContext` | Source or version context. |
| `provenance:confidence` | Datatype | `provenance:StatementAnnotation` → `xsd:decimal` | Statement confidence. |
| `provenance:provenance` | Object | `provenance:StatementAnnotation` → `core:KnowledgeObject`/`prov:Entity` | Statement provenance. |
| `provenance:recordedAt` | Datatype | `provenance:ProvenanceRecord` → `xsd:dateTime` | Recording time. |

Provenance distinguishes asserted facts from inferences and unverified proposals. Named graphs mark source and version boundaries; statement-level annotations mark claims that require independent provenance. For example: `(ContactTable, conforms_to, AccessibleTableContract)` has context `component-library-v3`, confidence `0.99`, provenance `accessibility-test-run-482`.

---

