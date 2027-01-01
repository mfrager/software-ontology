## 34. Human factors and usability (`human:`)

**Purpose:** Describe intended users, their tasks, and the cost of interaction. This supports choosing between dense table, board, guided workflow, or hybrid workspace.

### 34.1 Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `human:UserPersona` | `core:KnowledgeObject` | Archetypal user description. |
| `human:UserRole` | `domain:BusinessRole` | User's role. |
| `human:UserGoal` | `core:KnowledgeObject` | Desired user outcome. |
| `human:UserTask` | `core:KnowledgeObject` | Unit of user work. |
| `human:UserJourney` | `core:KnowledgeObject` | Sequence of tasks over time. |
| `human:UserWorkflow` | `core:KnowledgeObject` | User-facing workflow. |
| `human:InteractionContext` | `core:KnowledgeObject` | Situation of use. |
| `human:CognitiveLoad` | `core:KnowledgeObject` | Mental effort measure. |
| `human:UsabilityRequirement` | `requirement:NonFunctionalRequirement` | Usability obligation. |
| `human:UsabilityMetric` | `core:KnowledgeObject` | Measured usability. |
| `human:UsabilityTest` | `test:TestCase` | Usability test. |
| `human:UserFeedback` | `core:KnowledgeObject` | Feedback from users. |
| `human:UserError` | `core:KnowledgeObject` | Error made by a user. |
| `human:TaskCompletion` | `core:KnowledgeObject` | Completion record. |
| `human:InteractionCost` | `core:KnowledgeObject` | Time, clicks, and effort to interact. |

### 34.2 Properties

| Term | Domain → Range | Description |
| --- | --- | --- |
| `human:performedBy` | `human:UserTask`/`human:UserJourney` → `human:UserPersona`/`human:UserRole` | Actor. |
| `human:supportsUserGoal` | `ui:View`/`ui:Component`/`human:UserTask` → `human:UserGoal` | Supported goal. |
| `human:requiresKnowledge` | `human:UserTask` → `knowledge:Concept` | Required user knowledge. |
| `human:hasExpectedDuration` | `human:UserTask` → `xsd:duration` | Expected duration. |
| `human:hasErrorRecovery` | `human:UserTask`/`ui:View` → `interaction:ErrorRecovery` | Recovery behavior. |
| `human:hasUsabilityConstraint` | `human:UserTask`/`ui:View` → `human:UsabilityRequirement`/`core:Constraint` | Usability constraint. |
| `human:measuredBy` | `human:UsabilityRequirement`/`human:UserTask` → `human:UsabilityMetric` | Measurement. |
| `human:measuresTask` | `human:UsabilityMetric` → `human:UserTask` | Measured task. |
| `human:hasInteractionCost` | `human:UserTask`/`ui:View` → `human:InteractionCost` | Cost. |
| `human:hasStep` | `human:UserJourney`/`human:UserWorkflow` → `human:UserTask` | Step. |
| `human:testedBy` | `ui:View`/`human:UserTask` → `human:UsabilityTest` | Usability test. |
| `human:reportsError` | `human:UserFeedback`/`human:UsabilityTest` → `human:UserError` | Reported error. |
| `human:completionRate` | `human:TaskCompletion` → `xsd:decimal` | Completion rate. |
| `human:cognitiveLoadValue` | `human:CognitiveLoad` → `xsd:decimal` | Load measure. |

The best view is not always the one with the most information. It is the one that supports the user's task with acceptable cognitive and interaction cost.

---

