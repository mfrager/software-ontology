## 36. Agents and roles (`agent:`)

**Purpose:** Represent reusable engineering capabilities as versioned roles, not only persistent agents. A role instance never owns durable knowledge.

### 36.1 Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `agent:Agent` | `prov:Agent` | Executing model-driven or deterministic agent. |
| `agent:Role` | `core:KnowledgeObject` | Reusable responsibility and capability definition. |
| `agent:RoleVersion` | `core:Version` | Versioned role definition. |
| `agent:RoleInstance` | `core:Implementation` | Runtime invocation of a role. |
| `agent:RoleProposal` | `core:KnowledgeObject` | Proposed new role. |
| `agent:RoleCapability` | `core:Capability` | Capability implemented by a role. |
| `agent:RoleContract` | `contract:Contract` | Role input/output contract. |
| `agent:RolePrompt` | `core:KnowledgeObject` | Prompt definition. |
| `agent:RoleTool` | `core:KnowledgeObject` | Tool available to a role. |
| `agent:RoleWorkflow` | `core:Specification` | Internal execution DAG. |
| `agent:RoleEvaluation` | `quality:QualityAssessment` | Role quality evaluation. |
| `agent:RoleRelationship` | `core:KnowledgeObject` | Role-to-role relationship. |
| `agent:RoleLifecycle` | `core:KnowledgeObject` | Lifecycle definition. |
| `agent:RoleMutation` | `evolution:Mutation` | Proposed change to a role. |
| `agent:RoleBenchmark` | `core:KnowledgeObject` | Evaluation task set. |

### 36.2 Role relationships

| Term | Domain → Range | Description |
| --- | --- | --- |
| `agent:delegatesTo` | `agent:Role`/`agent:Agent` → `agent:Role` | Delegation. |
| `agent:supervises` | `agent:Role`/`agent:Agent` → `agent:Role`/`agent:RoleInstance` | Supervision. |
| `agent:collaboratesWith` | `agent:Role` → `agent:Role` | Collaboration. |
| `agent:evaluates` | `agent:Role`/`agent:RoleEvaluation` → `agent:Role`/`core:KnowledgeObject` | Evaluation target. |
| `agent:specializesIn` | `agent:Role` → `core:Capability`/`core:EngineeringDomain` | Domain focus. |
| `agent:inheritsCapabilityFrom` | `agent:Role` → `agent:Role` | Inheritance. |
| `agent:requiresContext` | `agent:Role` → `context:ContextRequirement` | Context needs. |
| `agent:producesArtifact` | `agent:Role`/`agent:RoleInstance` → `core:Artifact`/`core:Specification` | Output artifact. |
| `agent:consumesArtifact` | `agent:Role`/`agent:RoleInstance` → `core:Artifact`/`core:Specification` | Input artifact. |
| `agent:usesTool` | `agent:Role` → `agent:RoleTool` | Tool use. |
| `agent:hasPrompt` | `agent:Role` → `agent:RolePrompt` | Prompt definition. |
| `agent:hasWorkflow` | `agent:Role` → `agent:RoleWorkflow` | Internal DAG. |
| `agent:hasContract` | `agent:Role` → `agent:RoleContract` | Input/output contract. |
| `agent:hasCapability` | `agent:Role` → `agent:RoleCapability` | Role capability. |
| `agent:hasVersion` | `agent:Role` → `agent:RoleVersion` | Role version. |
| `agent:hasRoleRelationship` | `agent:Role` → `agent:RoleRelationship` | Role relation. |
| `agent:instantiatedAs` | `agent:Role` → `agent:RoleInstance` | Runtime invocation. |
| `agent:usesAgent` | `agent:RoleInstance` → `agent:Agent` | Executing agent. |
| `agent:hasEvaluation` | `agent:Role`/`agent:RoleVersion` → `agent:RoleEvaluation` | Evaluation. |
| `agent:hasBenchmark` | `agent:Role` → `agent:RoleBenchmark` | Benchmark. |
| `agent:proposesRole` | `agent:RoleProposal` → `agent:Role`/`agent:RoleVersion` | Proposed role. |

### 36.3 Role properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `agent:purpose` | Datatype | `agent:Role` → `rdf:langString` | Why the role exists. |
| `agent:responsibilities` | Datatype | `agent:Role` → `rdf:langString` | Responsibilities. |
| `agent:capabilities` | Object | `agent:Role` → `agent:RoleCapability` | Capabilities. |
| `agent:inputContract` | Object | `agent:Role` → `agent:RoleContract` | Input contract. |
| `agent:outputContract` | Object | `agent:Role` → `agent:RoleContract` | Output contract. |
| `agent:autonomyLevel` | Datatype/Object | `agent:Role` → `xsd:string`/`skos:Concept` | Autonomy level. |
| `agent:scope` | Datatype | `agent:Role` → `rdf:langString` | Scope. |
| `agent:costProfile` | Object | `agent:Role` → `quality:QualityProfile`/`core:KnowledgeObject` | Cost characteristics. |
| `agent:latencyProfile` | Object | `agent:Role` → `quality:QualityProfile`/`core:KnowledgeObject` | Latency characteristics. |
| `agent:reliabilityProfile` | Object | `agent:Role` → `quality:QualityProfile`/`core:KnowledgeObject` | Reliability characteristics. |
| `agent:promptVersion` | Object | `agent:RoleVersion` → `core:Version`/`agent:RolePrompt` | Prompt version. |
| `agent:toolSet` | Object | `agent:RoleVersion` → `agent:RoleTool` | Tool set. |
| `agent:roleState` | Object | `agent:Role` → `governance:LifecycleState` | Role lifecycle state. |

Role lifecycle: `Proposed` → `Sandbox` → `Shadow` → `Active` → `Degraded`/`Dormant` → `Retired`.

Roles have stable identities with separately versioned prompts, tools, policies, and internal DAGs. Role instances receive task context and return results, which are validated and stored in the appropriate knowledge or artifact graph.

---



## Agent expansion

### Additional classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `agent:PromptPerformanceRecord` | `core:KnowledgeObject` | Measured performance of a prompt version. |
| `agent:ToolCallLog` | `core:KnowledgeObject` | Record of one tool call. |
| `agent:GuardrailOutcome` | `core:KnowledgeObject` | Result of a guardrail check on agent output or tool input. |
| `agent:EvaluationRubric` | `core:Specification` | Criteria and scoring guide for role evaluation. |
| `agent:FailureTaxonomy` | `core:KnowledgeObject` | Controlled list of agent failure types. |
| `agent:FailureCategory` | `skos:Concept` | One failure category. |

### Additional properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `agent:promptPerformanceFor` | Object | `agent:PromptPerformanceRecord` → `agent:RolePrompt`/`agent:RoleVersion` | Measured prompt. |
| `agent:performanceMetric` | Object | `agent:PromptPerformanceRecord` → `evolution:FitnessMetric`/`quality:QualityMetric` | Metric used. |
| `agent:performanceValue` | Datatype | `agent:PromptPerformanceRecord` → `xsd:decimal` | Measured value. |
| `agent:toolCallIn` | Object | `agent:ToolCallLog` → `agent:RoleInstance`/`context:ContextPackage` | Execution context. |
| `agent:callsTool` | Object | `agent:ToolCallLog` → `agent:RoleTool` | Called tool. |
| `agent:toolCallInput` | Datatype | `agent:ToolCallLog` → `xsd:string` | Input summary. |
| `agent:toolCallOutput` | Datatype | `agent:ToolCallLog` → `xsd:string` | Output summary. |
| `agent:hasGuardrailOutcome` | Object | `agent:RoleInstance`/`agent:ToolCallLog`/`ai:InferenceRun` → `agent:GuardrailOutcome` | Guardrail result. |
| `agent:guardrailPassed` | Datatype | `agent:GuardrailOutcome` → `xsd:boolean` | Pass flag. |
| `agent:hasRubric` | Object | `agent:RoleEvaluation`/`agent:RoleBenchmark` → `agent:EvaluationRubric` | Evaluation rubric. |
| `agent:hasCriterion` | Object | `agent:EvaluationRubric` → `core:Constraint`/`core:KnowledgeObject` | Rubric criterion. |
| `agent:hasFailureTaxonomy` | Object | `agent:RoleEvaluation`/`quality:QualityAssessment` → `agent:FailureTaxonomy` | Failure taxonomy. |
| `agent:hasFailureCategory` | Object | `agent:RoleEvaluation`/`agent:RoleInstance`/`agent:FailureTaxonomy` → `agent:FailureCategory` | Failure category. |
