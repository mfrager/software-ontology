### 5.1 Knowledge management (`knowledge:`)

**Purpose:** Represent knowledge itself, separate from software artifacts.

#### Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `knowledge:Concept` | `core:KnowledgeObject` | Abstract idea or domain concept. |
| `knowledge:Term` | `knowledge:Concept` | Named vocabulary term. |
| `knowledge:Definition` | `core:KnowledgeObject` | Formal or informal definition of a term or concept. |
| `knowledge:Fact` | `knowledge:Claim` | Asserted knowledge accepted as true in context. |
| `knowledge:Claim` | `core:KnowledgeObject` | Proposition that may need evidence. |
| `knowledge:Principle` | `core:KnowledgeObject` | General engineering principle. |
| `knowledge:Guideline` | `core:KnowledgeObject` | Recommended practice. |
| `knowledge:Rule` | `core:KnowledgeObject` | Enforceable or advisory rule. |
| `knowledge:Heuristic` | `core:KnowledgeObject` | Approximate decision procedure. |
| `knowledge:AntiPattern` | `core:KnowledgeObject` | Known undesirable design. |
| `knowledge:Pattern` | `core:KnowledgeObject` | Reusable solution to a recurring problem. |
| `knowledge:Example` | `core:KnowledgeObject` | Concrete illustration. |
| `knowledge:CounterExample` | `knowledge:Example` | Demonstration of failure or limitation. |
| `knowledge:Explanation` | `core:KnowledgeObject` | Supporting descriptive material. |
| `knowledge:Decision` | `core:EngineeringDecision` | Engineering choice with rationale. |
| `knowledge:Assumption` | `core:KnowledgeObject` | Unverified premise. |
| `knowledge:Limitation` | `core:KnowledgeObject` | Known boundary of applicability. |
| `knowledge:Tradeoff` | `core:KnowledgeObject` | Competing engineering considerations. |
| `knowledge:OpenQuestion` | `core:KnowledgeObject` | Unresolved knowledge gap. |
| `knowledge:ResearchFinding` | `knowledge:Claim` | Result from a source or investigation. |
| `knowledge:Recommendation` | `core:KnowledgeObject` | Proposed course of action. |
| `knowledge:ArchitecturePattern` | `knowledge:Pattern` | Reusable architectural solution; owned by `architecture:` in detailed usage. |
| `knowledge:Documentation` | `core:KnowledgeObject` | Explanatory documentation resource. |

#### Object properties

| Term | Domain → Range | Description |
| --- | --- | --- |
| `knowledge:defines` | `core:KnowledgeObject` → `core:KnowledgeObject` | Provides the definition or meaning. |
| `knowledge:explains` | `core:KnowledgeObject` → `core:KnowledgeObject` | Gives explanatory material. |
| `knowledge:describes` | `core:KnowledgeObject` → `core:KnowledgeObject` | Gives a description. |
| `knowledge:illustrates` | `knowledge:Example` → `core:KnowledgeObject` | Example shows the object. |
| `knowledge:exemplifies` | `core:KnowledgeObject` → `knowledge:Pattern`/`knowledge:Principle` | Object is an instance of the pattern or principle. |
| `knowledge:contradicts` | `knowledge:Claim` → `knowledge:Claim` | Opposite assertion. |
| `knowledge:supports` | `knowledge:Claim`/`test:VerificationEvidence` → `knowledge:Claim` | Provides support. |
| `knowledge:supersedes` | `knowledge:KnowledgeObject` → `knowledge:KnowledgeObject` | Replaces an older claim or object. |
| `knowledge:generalizes` | `knowledge:Concept` → `knowledge:Concept` | Broader concept; subproperty of `core:generalizes`. |
| `knowledge:specializes` | `knowledge:Concept` → `knowledge:Concept` | Narrower concept; subproperty of `core:specializes`. |
| `knowledge:requires` | `knowledge:KnowledgeObject` → `knowledge:KnowledgeObject` | Knowledge prerequisite. |
| `knowledge:constrains` | `knowledge:Rule`/`knowledge:Principle` → `core:KnowledgeObject` | Applies a limit. |
| `knowledge:motivates` | `core:KnowledgeObject` → `core:KnowledgeObject` | Gives reason for an object or decision. |
| `knowledge:basedOn` | `knowledge:KnowledgeObject` → `core:KnowledgeObject` | Foundation of a claim or design. |
| `knowledge:applicableTo` | `core:KnowledgeObject` → `core:KnowledgeObject` | Scope where knowledge applies. |
| `knowledge:notApplicableTo` | `core:KnowledgeObject` → `core:KnowledgeObject` | Explicit exclusion. |
| `knowledge:assertedBy` | `knowledge:Claim` → `prov:Agent` | Who made the claim. |
| `knowledge:verifiedBy` | `knowledge:Claim` → `test:VerificationEvidence` | Evidence supporting the claim; subproperty of `core:verifiedBy`. |
| `knowledge:inferredBy` | `knowledge:Claim` → `prov:Activity` | Inference process that produced it. |
| `knowledge:disputedBy` | `knowledge:Claim` → `knowledge:Claim`/`prov:Agent` | What challenges the claim. |
| `knowledge:validDuring` | `core:KnowledgeObject` → `prov:Interval`/`time:ProperInterval` | Temporal applicability. |
| `knowledge:validForVersion` | `core:KnowledgeObject` → `core:Version`/`technology:VersionRange` | Software versions to which it applies. |
| `knowledge:broaderThan` | `knowledge:Concept` → `knowledge:Concept` | Taxonomic generalization; map to `skos:broader`. |
| `knowledge:narrowerThan` | `knowledge:Concept` → `knowledge:Concept` | Taxonomic specialization; map to `skos:narrower`. |
| `knowledge:hasPart` | `core:KnowledgeObject` → `core:KnowledgeObject` | Knowledge containment. |

#### Granularity relationships

Use distinct edges, not a generic `relatedTo`:

| Relationship | Meaning |
| --- | --- |
| `core:partOf` | Structural containment. |
| `knowledge:broaderThan` / `skos:broader` | Taxonomic generalization. |
| `core:refines` | Increased specificity. |
| `core:derivedFrom` | Provenance. |
| `core:relatedTo` | Loose semantic link only. |

**Example hierarchy:** Database Normalization → First Normal Form, Second Normal Form, Third Normal Form, Boyce-Codd Normal Form, Functional Dependencies, Denormalization Tradeoffs, Practical Schema Patterns.

