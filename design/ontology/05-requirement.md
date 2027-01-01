## 6. Requirements engineering (`requirement:`)

**Purpose:** Convert a request into a complete, testable construction specification.

### 6.1 Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `requirement:Requirement` | `core:Specification` | General requirement. |
| `requirement:FunctionalRequirement` | `requirement:Requirement` | Required system behavior. |
| `requirement:NonFunctionalRequirement` | `requirement:Requirement` | Quality or operational requirement. |
| `requirement:BusinessRequirement` | `requirement:Requirement` | Business objective. |
| `requirement:UserRequirement` | `requirement:Requirement` | User-facing need. |
| `requirement:TechnicalRequirement` | `requirement:Requirement` | Engineering constraint or obligation. |
| `requirement:DataRequirement` | `requirement:Requirement` | Data-related requirement. |
| `requirement:SecurityRequirement` | `requirement:Requirement` | Security obligation. |
| `requirement:InterfaceRequirement` | `requirement:Requirement` | UI or API requirement. |
| `requirement:IntegrationRequirement` | `requirement:Requirement` | External integration requirement. |
| `requirement:PerformanceRequirement` | `requirement:NonFunctionalRequirement` | Performance expectation. |
| `requirement:AvailabilityRequirement` | `requirement:NonFunctionalRequirement` | Availability target. |
| `requirement:AccessibilityRequirement` | `requirement:NonFunctionalRequirement` | Accessibility requirement. |
| `requirement:ComplianceRequirement` | `requirement:Requirement` | Regulatory or contractual obligation. |
| `requirement:ConstraintRequirement` | `requirement:Requirement` | Mandatory restriction. |
| `requirement:DerivedRequirement` | `requirement:Requirement` | Requirement derived from another. |
| `requirement:AcceptanceCriterion` | `core:Specification` | Testable completion condition. |
| `requirement:UseCase` | `core:KnowledgeObject` | User/system interaction scenario. |
| `requirement:UserStory` | `requirement:UserRequirement` | User-centered requirement statement. |
| `requirement:Scenario` | `core:KnowledgeObject` | Contextual behavior. |
| `requirement:Precondition` | `core:Constraint` | Required initial condition. |
| `requirement:Postcondition` | `core:Constraint` | Expected resulting condition. |
| `requirement:RequirementSet` | `core:KnowledgeObject` | Related requirements. |
| `requirement:RequirementConflict` | `core:KnowledgeObject` | Incompatible requirements. |
| `requirement:RequirementGap` | `core:KnowledgeObject` | Missing specification. |

### 6.2 Object properties

| Term | Domain → Range | Description |
| --- | --- | --- |
| `requirement:decomposesInto` | `requirement:Requirement` → `requirement:Requirement` | Parent-child decomposition. |
| `requirement:derivedFrom` | `requirement:Requirement` → `requirement:Requirement` | Derivation source. |
| `requirement:satisfies` | `core:Artifact` → `requirement:Requirement` | Artifact fulfills requirement; subproperty of `core:satisfies`. |
| `requirement:implements` | `core:Artifact` → `requirement:Requirement` | Realizes requirement. |
| `requirement:verifies` | `test:TestCase`/`test:TestSuite` → `requirement:Requirement` | Test covers requirement. |
| `requirement:conflictsWith` | `requirement:Requirement` → `requirement:Requirement` | Symmetric conflict. |
| `requirement:dependsOn` | `requirement:Requirement` → `requirement:Requirement` | Dependency. |
| `requirement:constrains` | `requirement:Requirement` → `core:KnowledgeObject` | Limits an artifact or design. |
| `requirement:supersedes` | `requirement:Requirement` → `requirement:Requirement` | Replaces older requirement. |
| `requirement:refines` | `requirement:Requirement` → `requirement:Requirement` | More specific requirement. |
| `requirement:allocatedTo` | `requirement:Requirement` → `core:Artifact`/`agent:Role`/`architecture:Subsystem` | Assigned owner or component. |
| `requirement:hasAcceptanceCriterion` | `requirement:Requirement` → `requirement:AcceptanceCriterion` | Completion condition. |
| `requirement:appliesTo` | `requirement:Requirement` → `core:KnowledgeObject` | Target of requirement. |
| `requirement:hasStakeholder` | `requirement:Requirement` → `domain:Stakeholder` | Interested party. |
| `requirement:hasRisk` | `requirement:Requirement` → `security:Risk` | Risk if unmet. |

### 6.3 Datatype properties

| Term | Domain → Range | Description |
| --- | --- | --- |
| `requirement:priority` | `requirement:Requirement` → `xsd:string`/`skos:Concept` | Priority, e.g. `requirement:Critical`. |
| `requirement:criticality` | `requirement:Requirement` → `xsd:string` | Criticality rating. |
| `requirement:mandatory` | `requirement:Requirement` → `xsd:boolean` | Mandatory flag. |
| `requirement:rationale` | `requirement:Requirement` → `rdf:langString` | Why the requirement exists. |
| `requirement:acceptanceMethod` | `requirement:Requirement` → `xsd:string` | How acceptance is judged. |
| `requirement:verificationMethod` | `requirement:Requirement` → `test:VerificationMethod` | How to verify. |
| `requirement:riskIfUnmet` | `requirement:Requirement` → `rdf:langString` | Consequence of failure. |
| `requirement:scope` | `requirement:Requirement` → `rdf:langString` | Scope boundary. |
| `requirement:changeFrequency` | `requirement:Requirement` → `xsd:string` | Expected rate of change. |
| `requirement:volatility` | `requirement:Requirement` → `xsd:decimal` | Stability measure. |

Priority individuals include `requirement:Critical`, `requirement:High`, `requirement:Medium`, `requirement:Low`.

### 6.4 Traceability chain

`Requirement` → `domain` concept → `architecture:ArchitecturalDecision` → `artifact:Artifact`/`artifact:Template` → `core:Implementation` → `test:TestSpecification` → `test:TestResult`.

The graph must answer: Which requirements have no implementation? Which components have no requirement or rationale? Which requirements have no verification? Which tests verify several requirements? Which changes invalidate acceptance evidence?

---



## Requirements expansion

### Additional classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `requirement:Goal` | `core:KnowledgeObject` | Desired business or system outcome. |
| `requirement:GoalModel` | `core:Specification` | Structured model of goals and their dependencies. |
| `requirement:RequirementBaseline` | `core:KnowledgeObject` | Approved fixed set of requirements at a point in time. |
| `requirement:RequirementState` | `skos:Concept` | Lifecycle state of a requirement. |
| `requirement:TraceLink` | `core:KnowledgeObject` | Explicit trace relation between requirement and another object. |
| `requirement:VerificationObligation` | `core:Specification` | Required evidence that a requirement is met. |
| `requirement:GherkinScenario` | `requirement:AcceptanceCriterion` | Scenario in Given/When/Then form. |
| `requirement:GivenWhenThenStep` | `core:KnowledgeObject` | One step of a Gherkin scenario. |
| `requirement:PriorityLevel` | `skos:Concept` | Priority classification, such as MoSCoW. |
| `requirement:RequirementChange` | `core:KnowledgeObject` | Change to a requirement or baseline. |

### Additional properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `requirement:hasGoal` | Object | `requirement:Requirement`/`core:Artifact` → `requirement:Goal` | Supported goal. |
| `requirement:hasSubgoal` | Object | `requirement:Goal` → `requirement:Goal` | Goal decomposition. |
| `requirement:hasGoalModel` | Object | `core:Artifact`/`requirement:RequirementSet` → `requirement:GoalModel` | Goal model. |
| `requirement:hasBaseline` | Object | `requirement:RequirementSet` → `requirement:RequirementBaseline` | Requirement baseline. |
| `requirement:baselineContains` | Object | `requirement:RequirementBaseline` → `requirement:Requirement` | Requirement in baseline. |
| `requirement:hasState` | Object | `requirement:Requirement` → `requirement:RequirementState` | Lifecycle state. |
| `requirement:hasTraceLink` | Object | `requirement:Requirement`/`core:KnowledgeObject` → `requirement:TraceLink` | Trace link. |
| `requirement:tracesTo` | Object | `requirement:TraceLink` → `core:KnowledgeObject` | Target of trace. |
| `requirement:tracesFrom` | Object | `requirement:TraceLink` → `core:KnowledgeObject` | Source of trace. |
| `requirement:hasVerificationObligation` | Object | `requirement:Requirement` → `requirement:VerificationObligation` | Required verification. |
| `requirement:obligationSatisfiedBy` | Object | `requirement:VerificationObligation` → `test:VerificationEvidence` | Satisfying evidence. |
| `requirement:hasStep` | Object | `requirement:GherkinScenario` → `requirement:GivenWhenThenStep` | Scenario step. |
| `requirement:given` | Datatype | `requirement:GivenWhenThenStep` → `xsd:string` | Precondition text. |
| `requirement:when` | Datatype | `requirement:GivenWhenThenStep` → `xsd:string` | Action text. |
| `requirement:then` | Datatype | `requirement:GivenWhenThenStep` → `xsd:string` | Expected outcome text. |
| `requirement:priorityLevel` | Object | `requirement:Requirement` → `requirement:PriorityLevel` | Priority classification. |
