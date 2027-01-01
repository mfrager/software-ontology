## 29. Governance and lifecycle (`governance:`)

**Purpose:** Manage the library's own lifecycle, ownership, review, approval, publication, and maturity.

### 29.1 Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `governance:Library` | `core:KnowledgeObject` | The knowledge library as a whole. |
| `governance:LibraryCollection` | `core:KnowledgeObject` | Curated collection of entries. |
| `governance:LibraryEntry` | `core:KnowledgeObject` | Entry linking a resource into the library. |
| `governance:LibraryRelease` | `core:KnowledgeObject` | Versioned library release. |
| `governance:LibrarySnapshot` | `core:KnowledgeObject` | Immutable library state capture. |
| `governance:LibraryMaintainer` | `prov:Agent` | Maintainer of the library. |
| `governance:ArtifactOwner` | `prov:Agent` | Owner of an artifact. |
| `governance:Review` | `core:KnowledgeObject` | Review process or record. |
| `governance:ReviewComment` | `core:KnowledgeObject` | Comment in a review. |
| `governance:Approval` | `core:KnowledgeObject` | Approval decision. |
| `governance:Rejection` | `core:KnowledgeObject` | Rejection decision. |
| `governance:Deprecation` | `core:KnowledgeObject` | Deprecation notice. |
| `governance:Retirement` | `core:KnowledgeObject` | Retirement record. |
| `governance:Replacement` | `core:KnowledgeObject` | Replacement record. |
| `governance:LifecycleState` | `skos:Concept` | Lifecycle state. |
| `governance:MaturityLevel` | `skos:Concept` | Maturity level. |
| `governance:MaturityDimension` | `skos:Concept` | Separate maturity dimension. |
| `governance:Publication` | `core:KnowledgeObject` | Publication event/record. |
| `governance:AccessPolicy` | `auth:Policy` | Library access policy. |
| `governance:Contribution` | `core:KnowledgeObject` | Contribution to the library. |
| `governance:ChangeProposal` | `core:KnowledgeObject` | Proposed change. |
| `governance:ChangeLog` | `core:KnowledgeObject` | Log of changes. |
| `governance:ReleaseNote` | `core:KnowledgeObject` | Release notes. |
| `governance:ChangeImpact` | `core:KnowledgeObject` | Impact of a change; cross-cutting bridge object. |
| `governance:EvolutionProposal` | `core:KnowledgeObject` | Proposed library improvement. |
| `governance:ArtifactLineage` | `core:KnowledgeObject` | Derivation and version history. |

### 29.2 Lifecycle states

`governance:Proposed`, `governance:Draft`, `governance:InReview`, `governance:Approved`, `governance:Published`, `governance:Deprecated`, `governance:Retired`, `governance:Rejected`, `governance:Active`, `governance:Experimental`, `governance:Sandbox`, `governance:Shadow`, `governance:Degraded`, `governance:Dormant`.

### 29.3 Maturity levels

| Individual | Meaning |
| --- | --- |
| `governance:Raw` (0) | Imported or extracted, not curated. |
| `governance:Classified` (1) | Categorized and indexed. |
| `governance:Specified` (2) | Contracts and constraints documented. |
| `governance:Implemented` (3) | Concrete implementation exists. |
| `governance:Validated` (4) | Automated verification passed. |
| `governance:Integrated` (5) | Successfully composed with other artifacts. |
| `governance:ProductionProven` (6) | Used successfully in production. |
| `governance:ContinuouslyMaintained` (7) | Versioned, monitored, and regularly reassessed. |

Maturity is not one universal ranking. For knowledge objects without implementations, use maturity dimensions: `governance:KnowledgeAuthority`, `governance:SpecificationCompleteness`, `governance:ImplementationCompleteness`, `governance:VerificationStrength`, `governance:ProductionExperience`, `governance:MaintenanceHealth`.

### 29.4 Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `governance:proposedAt` | Datatype | `core:KnowledgeObject` → `xsd:dateTime` | Proposal time. |
| `governance:reviewedAt` | Datatype | `core:KnowledgeObject` → `xsd:dateTime` | Review time. |
| `governance:approvedAt` | Datatype | `core:KnowledgeObject` → `xsd:dateTime` | Approval time. |
| `governance:publishedAt` | Datatype | `core:KnowledgeObject` → `xsd:dateTime` | Publication time. |
| `governance:deprecatedAt` | Datatype | `core:KnowledgeObject` → `xsd:dateTime` | Deprecation time. |
| `governance:retiredAt` | Datatype | `core:KnowledgeObject` → `xsd:dateTime` | Retirement time. |
| `governance:maintainedBy` | Object | `core:KnowledgeObject` → `governance:LibraryMaintainer`/`prov:Agent` | Maintainer. |
| `governance:approvedBy` | Object | `core:KnowledgeObject`/`governance:Approval` → `prov:Agent` | Approver. |
| `governance:replacedBy` | Object | `core:KnowledgeObject` → `core:KnowledgeObject` | Replacement. |
| `governance:supersedes` | Object | `core:KnowledgeObject` → `core:KnowledgeObject` | Supersession; subproperty of `core:supersedes`. |
| `governance:requiresReview` | Datatype | `core:KnowledgeObject` → `xsd:boolean` | Review requirement. |
| `governance:hasReview` | Object | `core:KnowledgeObject` → `governance:Review` | Review. |
| `governance:hasComment` | Object | `governance:Review` → `governance:ReviewComment` | Comment. |
| `governance:hasApproval` | Object | `core:KnowledgeObject` → `governance:Approval` | Approval. |
| `governance:hasRejection` | Object | `core:KnowledgeObject` → `governance:Rejection` | Rejection. |
| `governance:hasDeprecation` | Object | `core:KnowledgeObject` → `governance:Deprecation` | Deprecation. |
| `governance:hasRetirement` | Object | `core:KnowledgeObject` → `governance:Retirement` | Retirement. |
| `governance:hasContribution` | Object | `governance:Library` → `governance:Contribution` | Contribution membership. |
| `governance:hasChangeProposal` | Object | `governance:Library` → `governance:ChangeProposal` | Proposal. |
| `governance:hasChangeImpact` | Object | `governance:ChangeProposal`/`evolution:Mutation` → `governance:ChangeImpact` | Impact analysis. |
| `governance:affectsArtifact` | Object | `governance:ChangeImpact` → `core:Artifact`/`core:Specification`/`test:TestSuite` | Affected resource. |
| `governance:impactDescription` | Datatype | `governance:ChangeImpact` → `rdf:langString` | Impact description. |
| `governance:hasLineage` | Object | `core:KnowledgeObject` → `governance:ArtifactLineage` | Lineage record. |
| `governance:lineageFrom` | Object | `governance:ArtifactLineage` → `core:KnowledgeObject` | Ancestor. |
| `governance:lineageTo` | Object | `governance:ArtifactLineage` → `core:KnowledgeObject` | Descendant. |
| `governance:maturityDimension` | Object | `governance:MaturityLevel` → `governance:MaturityDimension` | Dimension of maturity. |
| `governance:hasMaturityDimension` | Object | `core:KnowledgeObject` → `governance:MaturityDimension` | Dimension assignment. |
| `governance:hasLibraryEntry` | Object | `governance:Library`/`governance:LibraryCollection` → `governance:LibraryEntry` | Entry membership. |
| `governance:entryFor` | Object | `governance:LibraryEntry` → `core:KnowledgeObject` | Linked resource. |
| `governance:inCollection` | Object | `governance:LibraryEntry` → `governance:LibraryCollection` | Collection membership. |

Evolution proposals need independent evaluation and deterministic promotion gates. An agent cannot certify its own change.

---

