## 11. Composition and recipes (`composition:`)

**Purpose:** Make assembly, connections, alternatives, dependency resolution, and reusable construction strategies first-class.

### 11.1 Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `composition:Composition` | `core:Composition` | Actual or template assembly of artifacts. |
| `composition:CompositionPlan` | `core:Specification` | Planned assembly before materialization. |
| `composition:CompositionInstance` | `core:Implementation` | Materialized composition in a project or environment. |
| `composition:CompositionRecipe` | `core:CompositionRecipe` | Parameterized strategy to construct a capability. |
| `composition:CompositionStep` | `core:KnowledgeObject` | One construction step. |
| `composition:CompositionSlot` | `core:KnowledgeObject` | Place in a composition where an artifact can go. |
| `composition:Connection` | `core:KnowledgeObject` | Typed link between two endpoints. |
| `composition:Binding` | `core:KnowledgeObject` | Configuration or data binding. |
| `composition:ConfigurationBinding` | `composition:Binding` | Parameter-to-value binding for a composition. |
| `composition:Adapter` | `artifact:AdapterArtifact` | Artifact that translates between contracts. |
| `composition:InputPort` | `contract:InputPort` | Input endpoint. |
| `composition:OutputPort` | `contract:OutputPort` | Output endpoint. |
| `composition:Dependency` | `core:Dependency` | Required artifact, capability, or package. |
| `composition:DependencyConstraint` | `core:Constraint` | Version or capability limit. |
| `composition:CompatibilityRule` | `core:Constraint` | Rule for compatibility. |
| `composition:CompatibilityAssessment` | `core:KnowledgeObject` | Result of evaluating compatibility. |
| `composition:Substitution` | `core:KnowledgeObject` | Replacement of one artifact by another. |
| `composition:AlternativeImplementation` | `core:KnowledgeObject` | Alternative implementation option. |
| `composition:CompositionConflict` | `core:KnowledgeObject` | Incompatible combination. |
| `composition:CompositionConstraint` | `core:Constraint` | Constraint on composition choices. |
| `composition:CompositionValidation` | `core:KnowledgeObject` | Validation result. |
| `composition:ResolutionStrategy` | `core:KnowledgeObject` | Strategy used to resolve dependencies. |
| `composition:CapabilityRequirement` | `core:KnowledgeObject` | Required capability for a slot or step. |

### 11.2 Recipe properties

A recipe is more than a template. It describes a construction strategy with constraints, dependencies, alternatives, and verification obligations.

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `composition:hasRecipeStep` | Object | `composition:CompositionRecipe` → `composition:CompositionStep` | Ordered or dependent step. |
| `composition:hasAlternative` | Object | `composition:CompositionRecipe`/`composition:CompositionStep` → `core:KnowledgeObject` | Alternative path. |
| `composition:requiresArtifact` | Object | `composition:CompositionRecipe` → `core:Artifact`/`core:Template` | Required artifact. |
| `composition:requiresCapability` | Object | `core:KnowledgeObject` → `core:Capability` | Subproperty of `core:requiresCapability`. |
| `composition:producesArtifact` | Object | `composition:CompositionRecipe`/`composition:CompositionStep` → `core:Artifact` | Produced artifact. |
| `composition:requiresVerification` | Object | `composition:CompositionRecipe` → `test:TestSuite`/`test:TestSpecification` | Required verification. |
| `composition:stepDependsOn` | Object | `composition:CompositionStep` → `composition:CompositionStep` | Step dependency. |
| `composition:hasStepConstraint` | Object | `composition:CompositionStep` → `core:Constraint` | Step constraint. |
| `composition:hasSlot` | Object | `composition:CompositionRecipe`/`composition:Composition` → `composition:CompositionSlot` | Available slot. |
| `composition:fillsSlot` | Object | `core:Artifact`/`composition:Binding` → `composition:CompositionSlot` | Slot filler. |

Recipes compose and refine. A CRM application recipe can use contact management, account management, opportunity management, and workflow management recipes.

### 11.3 Connection model

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `composition:sourceComponent` | Object | `composition:Connection` → `core:Artifact`/`core:Template` | Source artifact. |
| `composition:sourcePort` | Object | `composition:Connection` → `core:Port` | Source port. |
| `composition:targetComponent` | Object | `composition:Connection` → `core:Artifact`/`core:Template` | Target artifact. |
| `composition:targetPort` | Object | `composition:Connection` → `core:Port` | Target port. |
| `composition:adapter` | Object | `composition:Connection` → `composition:Adapter`/`artifact:AdapterTemplate` | Intermediate adapter. |
| `composition:dataContract` | Object | `composition:Connection` → `contract:DataContract` | Contract carried by the link. |
| `composition:protocol` | Object | `composition:Connection` → `contract:Protocol` | Protocol. |
| `composition:transformation` | Object | `composition:Connection` → `lineage:DataTransformation`/`code:Function` | Transformation applied. |
| `composition:securityContext` | Object | `composition:Connection` → `security:SecurityContext`/`auth:AccessContext` | Security context. |
| `composition:errorPolicy` | Object | `composition:Connection` → `event:RetryPolicy`/`contract:ErrorContract` | Error behavior. |
| `composition:versionConstraint` | Object | `composition:Connection` → `contract:DependencyConstraint` | Version constraint. |
| `composition:hasConnection` | Object | `composition:Composition` → `composition:Connection` | Connection membership. |
| `composition:hasBinding` | Object | `composition:Composition`/`composition:CompositionRecipe` → `composition:Binding`/`composition:ConfigurationBinding` | Binding. |
| `composition:hasValidation` | Object | `composition:Composition` → `composition:CompositionValidation` | Validation record. |
| `composition:conflictsWith` | Object | `composition:Composition` → `composition:CompositionConflict` | Conflict. |
| `composition:resolvedBy` | Object | `core:Dependency`/`composition:CompositionConflict` → `core:Artifact`/`composition:ResolutionStrategy` | Resolution. |
| `composition:substitutes` | Object | `composition:Substitution` → `core:Artifact` | Replacement. |
| `composition:alternativeTo` | Object | `core:Artifact` → `core:Artifact` | Subproperty of `core:alternativeTo`. |

### 11.4 Compatibility dimensions

Compatibility is multi-dimensional. Define an assessment with one status per dimension rather than one boolean.

| Dimension individual | Example consideration |
| --- | --- |
| `composition:InterfaceCompatibility` | Method and schema compatibility |
| `composition:DataCompatibility` | Type, cardinality, semantics |
| `composition:VersionCompatibility` | Dependency version ranges |
| `composition:RuntimeCompatibility` | Runtime and platform |
| `composition:SecurityCompatibility` | Trust boundaries and authorization |
| `composition:TransactionCompatibility` | Transaction boundaries |
| `composition:ConcurrencyCompatibility` | Threading and async behavior |
| `composition:PerformanceCompatibility` | Latency and throughput |
| `composition:FailureCompatibility` | Error, retry, and failure behavior |
| `composition:LifecycleCompatibility` | Initialization and shutdown |
| `composition:ObservabilityCompatibility` | Trace and metric propagation |
| `composition:AccessibilityCompatibility` | UI interaction compatibility |

Rules: `composition:dimension`, `composition:assessmentStatus` (`Compatible`, `Incompatible`, `Unknown`), `composition:assessedFor`, `composition:assessedBy` (validation run or agent).

### 11.5 Composition algorithm inputs

Represent decision variables and constraints explicitly:

- Required capability satisfaction (`core:Capability`).
- Version range (`contract:DependencyConstraint`).
- Dependency cycles (`composition:CompositionConstraint`).
- Mutually exclusive modules (`composition:CompositionConstraint`).
- Required adapters (`composition:Adapter`).
- Resource budgets (`runtime:ResourceRequirement`).
- Performance targets (`requirement:PerformanceRequirement`).
- Security requirements (`requirement:SecurityRequirement`).
- Architectural boundaries (`architecture:BoundaryInvariant`).
- Deployment constraints (`deploy:DeploymentConstraint`).

OWL does not solve combinatorial optimization. A deterministic constraint solver or planning engine consumes these graph inputs.

---

