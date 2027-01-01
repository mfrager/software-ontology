## 4. Core semantics (`core:`)

### 4.1 Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `core:KnowledgeObject` | `prov:Entity` | Root of every library resource. |
| `core:AbstractionLevel` | — | Class whose individuals classify conceptual granularity. |
| `core:EngineeringDomain` | `skos:Concept` | Class whose individuals classify subject area. |
| `core:Specification` | `core:KnowledgeObject` | Description of required behavior or structure. |
| `core:Contract` | `core:Specification` | Machine-checkable interface or behavioral obligation. |
| `core:CompositionRecipe` | `core:Specification` | Parameterized strategy for constructing a larger capability. |
| `core:Artifact` | `core:KnowledgeObject` | Concrete or reusable engineering artifact. |
| `core:Template` | `core:Artifact` | Parameterized reusable construction definition. |
| `core:Implementation` | `core:Artifact` | Actual realization of a specification or template. |
| `core:Composition` | `core:Artifact` | Explicit assembly of artifacts and connections. |
| `core:Interface` | `core:KnowledgeObject` | Boundary exposed or consumed by an artifact. |
| `core:Port` | `core:KnowledgeObject` | Input or output connection point. |
| `core:Parameter` | `core:KnowledgeObject` | Configurable property of a template or artifact. |
| `core:Dependency` | `core:KnowledgeObject` | Required capability, artifact, or package. |
| `core:Constraint` | `core:KnowledgeObject` | Condition that must be satisfied. |
| `core:Invariant` | `core:Constraint` | Property that must remain true. |
| `core:Capability` | `core:KnowledgeObject` | Behavior or function an artifact can provide. |
| `core:Version` | `core:KnowledgeObject` | Versioned state of a logical artifact. |
| `core:EngineeringDecision` | `core:KnowledgeObject` | Record of a chosen engineering option. |

`core:KnowledgeObject` subclasses defined in other modules include `knowledge:Concept`, `knowledge:Pattern`, `knowledge:Rule`, `knowledge:Example`, `knowledge:Claim`, `provenance:KnowledgeSource`, `test:VerificationEvidence`, `artifact:ApplicationArtifact`, `source:Source`, `requirement:Requirement`, `architecture:Architecture`, `data:DomainModel`, `ui:View`, `agent:Role`, and so on. Do not place all of these into `core:`.

### 4.2 Common metadata properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `core:id` | Datatype | `core:KnowledgeObject` → `xsd:string` | Stable internal identifier. |
| `core:name` | Datatype | `core:KnowledgeObject` → `xsd:string` | Canonical machine name. |
| `core:label` | Datatype | `core:KnowledgeObject` → `rdf:langString` | Human-readable label. |
| `core:description` | Datatype | `core:KnowledgeObject` → `rdf:langString` | Full explanation. |
| `core:summary` | Datatype | `core:KnowledgeObject` → `rdf:langString` | Short summary. |
| `core:abstractionLevel` | Object | `core:KnowledgeObject` → `core:AbstractionLevel` | Conceptual granularity. |
| `core:category` | Object | `core:KnowledgeObject` → `skos:Concept` | Primary classification. |
| `core:tag` | Object | `core:KnowledgeObject` → `skos:Concept` | Additional classifications; repeatable. |
| `core:engineeringDomain` | Object | `core:KnowledgeObject` → `core:EngineeringDomain` | Subject area; repeatable. |
| `core:hasLifecycleState` | Object | `core:KnowledgeObject` → `governance:LifecycleState` | Current lifecycle state. |
| `core:hasMaturityLevel` | Object | `core:KnowledgeObject` → `governance:MaturityLevel` | Validation maturity. |
| `core:version` | Datatype | `core:KnowledgeObject` → `xsd:string` | Version label literal. |
| `core:hasVersion` | Object | `core:KnowledgeObject` → `core:Version` | Version resource. |
| `core:createdAt` | Datatype | `core:KnowledgeObject` → `xsd:dateTime` | Creation time. |
| `core:updatedAt` | Datatype | `core:KnowledgeObject` → `xsd:dateTime` | Last modification time. |
| `core:owner` | Object | `core:KnowledgeObject` → `prov:Agent` | Responsible person or party. |
| `core:confidence` | Datatype | `core:KnowledgeObject` → `xsd:decimal` (0–1) | Confidence in the assertion. |
| `core:qualityScore` | Datatype | `core:KnowledgeObject` → `xsd:decimal` | Quality evaluation value. |
| `core:applicability` | Datatype | `core:KnowledgeObject` → `rdf:langString` | Where or when the object applies. |
| `core:limitation` | Datatype | `core:KnowledgeObject` → `rdf:langString` | Known boundary or weakness. |
| `core:relatedTo` | Object | `core:KnowledgeObject` → `core:KnowledgeObject` | Loose association; do not use in place of a typed relation. |

### 4.3 Foundational relationships

| Term | Type | Domain → Range | Inverse / notes |
| --- | --- | --- | --- |
| `core:abstracts` | Object | `core:KnowledgeObject` → `core:KnowledgeObject` | `owl:inverseOf core:refines`. |
| `core:refines` | Object | `core:KnowledgeObject` → `core:KnowledgeObject` | Increased specificity. |
| `core:decomposesInto` | Object | `core:KnowledgeObject` → `core:KnowledgeObject` | Subproperty of `core:composedOf`; inverse `core:partOf`. |
| `core:composedOf` | Object | `core:KnowledgeObject` → `core:KnowledgeObject` | Structural composition; inverse `core:partOf`. |
| `core:partOf` | Object | `core:KnowledgeObject` → `core:KnowledgeObject` | Structural containment. |
| `core:implementedBy` | Object | `core:Specification`/`core:Template` → `core:Implementation` | Inverse `core:realizes`. |
| `core:realizes` | Object | `core:Implementation` → `core:Specification`/`core:Template` | Inverse of `implementedBy`. |
| `core:generalizes` | Object | `core:KnowledgeObject` → `core:KnowledgeObject` | Inverse `core:specializes`. |
| `core:specializes` | Object | `core:KnowledgeObject` → `core:KnowledgeObject` | More specific kind. |
| `core:alternativeTo` | Symmetric object | `core:KnowledgeObject` → `core:KnowledgeObject` | Interchangeable option. |
| `core:compatibleWith` | Symmetric object | `core:KnowledgeObject` → `core:KnowledgeObject` | General compatibility assertion; detailed compatibility uses `composition:CompatibilityRule`. |
| `core:requires` | Object | `core:KnowledgeObject` → `core:KnowledgeObject` | General dependency or obligation. |
| `core:satisfies` | Object | `core:Artifact`/`core:Implementation` → `core:Specification`/`requirement:Requirement` | Realizes a requirement or specification. |
| `core:verifiedBy` | Object | `core:KnowledgeObject` → `test:VerificationEvidence` | Evidence supporting a claim. |
| `core:derivedFrom` | Object | `core:KnowledgeObject` → `core:KnowledgeObject` | `rdfs:subPropertyOf prov:wasDerivedFrom`. |
| `core:generatedBy` | Object | `core:KnowledgeObject` → `core:KnowledgeObject`/`prov:Activity` | `rdfs:subPropertyOf prov:wasGeneratedBy`. |
| `core:hasContract` | Object | `core:Artifact` → `core:Contract` | Contract implemented or promised. |
| `core:hasInterface` | Object | `core:Artifact` → `core:Interface` | Exposed or used interface. |
| `core:hasPort` | Object | `core:Artifact`/`core:Interface` → `core:Port` | Connection point. |
| `core:providesCapability` | Object | `core:KnowledgeObject` → `core:Capability` | Capability supplied. |
| `core:requiresCapability` | Object | `core:KnowledgeObject` → `core:Capability` | Capability needed. |
| `core:hasDependency` | Object | `core:Artifact` → `core:Dependency` | Declared dependency. |
| `core:hasConstraint` | Object | `core:KnowledgeObject` → `core:Constraint` | Applicable constraint. |
| `core:hasInvariant` | Object | `core:KnowledgeObject` → `core:Invariant` | Preserved invariant. |
| `core:hasParameter` | Object | `core:Template` → `core:Parameter` | Configurable parameter. |

### 4.4 Abstraction-level individuals

These are `owl:NamedIndividual` of `core:AbstractionLevel`. They are also `skos:Concept` members of the `taxonomy:AbstractionLevelScheme`.

| Individual | Meaning |
| --- | --- |
| `core:DomainLevel` | Business domain or conceptual level. |
| `core:ArchitectureLevel` | Whole-system structure. |
| `core:SubsystemLevel` | Major bounded part of a system. |
| `core:ModuleLevel` | Cohesive functional unit. |
| `core:ComponentLevel` | Replaceable part with a contract. |
| `core:PatternLevel` | Reusable solution structure. |
| `core:PrimitiveLevel` | Smallest reusable element. |

Abstraction level is independent of artifact type. An `architecture:Architecture` may be at `ArchitectureLevel`; a business concept at `DomainLevel`; a `ui:Button` at `PrimitiveLevel`. Do not encode one strict tree as the only structure.

### 4.5 Versioning model

A logical artifact has one stable identity. Each version is a separate `core:Version` resource.

```
ContactTable (stable logical artifact)
  ├── ContactTable:v1 (core:Version)
  ├── ContactTable:v2
  └── ContactTable:v3
```

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `core:Version` | Class | `core:KnowledgeObject` | One revision of a logical artifact. |
| `core:versionOf` | Object | `core:Version` → `core:KnowledgeObject` | The logical artifact this revision belongs to. |
| `core:versionNumber` | Datatype | `core:Version` → `xsd:string` | Version label, e.g. `3.1.0`. |
| `core:previousVersion` | Object | `core:Version` → `core:Version` | Preceding revision. |
| `core:hasVersion` | Object | `core:KnowledgeObject` → `core:Version` | Links logical artifact to its revisions. |
| `core:supersedes` | Object | `core:KnowledgeObject` → `core:KnowledgeObject` | Newer object replaces an older one. |

A `composition:Composition` pins exact versions for every dependency. It does not point to "latest".

Keep these dimensions separate: identity, version, provenance, confidence, maturity, quality measurements.

---

