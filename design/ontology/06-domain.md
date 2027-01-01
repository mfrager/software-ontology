## 7. Domain and business semantics (`domain:`)

**Purpose:** Describe the business world the software supports, independent of implementation.

### 7.1 Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `domain:BusinessDomain` | `core:KnowledgeObject` | Top-level area of business activity. |
| `domain:Subdomain` | `domain:BusinessDomain` | Focused part of a domain. |
| `domain:BusinessCapability` | `core:Capability` | Ability of the business to achieve an outcome. |
| `domain:BusinessProcess` | `core:KnowledgeObject` | Ordered business activity. |
| `domain:BusinessFunction` | `core:KnowledgeObject` | Repeated business operation. |
| `domain:BusinessEntity` | `core:Concept` | Business object type; see also `data:Entity`. |
| `domain:BusinessRelationship` | `core:KnowledgeObject` | Semantic relation between business entities. |
| `domain:BusinessEvent` | `core:KnowledgeObject` | Business occurrence; see also `event:EventType`. |
| `domain:BusinessRule` | `knowledge:Rule` | Rule governing business behavior. |
| `domain:BusinessPolicy` | `knowledge:Rule` | Organizational policy. |
| `domain:BusinessRole` | `core:KnowledgeObject` | Role played in the business. |
| `domain:BusinessActor` | `core:KnowledgeObject` | Person or organization acting in the business. |
| `domain:Stakeholder` | `core:KnowledgeObject` | Interested party. |
| `domain:BusinessObject` | `core:KnowledgeObject` | Object manipulated in a process. |
| `domain:BusinessTransaction` | `core:KnowledgeObject` | Business exchange or unit of work. |
| `domain:BusinessState` | `core:KnowledgeObject` | State in a business lifecycle. |
| `domain:BusinessLifecycle` | `core:KnowledgeObject` | Allowed states and transitions. |
| `domain:BusinessTerm` | `knowledge:Term` | Defined business vocabulary term. |
| `domain:BusinessMetric` | `core:KnowledgeObject` | Business measure; see `bi:Metric`. |
| `domain:BusinessObjective` | `core:KnowledgeObject` | Desired outcome. |
| `domain:BusinessOutcome` | `core:KnowledgeObject` | Achieved result. |
| `domain:BusinessScenario` | `core:KnowledgeObject` | Concrete business situation. |
| `domain:BusinessException` | `core:KnowledgeObject` | Allowed departure from normal rule. |
| `domain:BusinessInvariant` | `core:Invariant` | Condition that always holds in the business. |

### 7.2 Object properties

| Term | Domain → Range | Description |
| --- | --- | --- |
| `domain:containsDomain` | `domain:BusinessDomain` → `domain:Subdomain` | Domain containment. |
| `domain:containsCapability` | `domain:BusinessDomain` → `domain:BusinessCapability` | Capability ownership. |
| `domain:realizesCapability` | `core:Artifact`/`domain:BusinessProcess` → `domain:BusinessCapability` | Implements a business capability. |
| `domain:supportsProcess` | `domain:BusinessCapability`/`core:Artifact` → `domain:BusinessProcess` | Enables a process. |
| `domain:participatesInProcess` | `domain:BusinessActor`/`domain:BusinessRole` → `domain:BusinessProcess` | Participation. |
| `domain:ownsBusinessObject` | `domain:BusinessEntity`/`domain:BusinessActor` → `domain:BusinessObject` | Ownership. |
| `domain:governs` | `domain:BusinessPolicy`/`domain:BusinessRule` → `core:KnowledgeObject` | Policy scope. |
| `domain:triggers` | `domain:BusinessEvent`/`domain:BusinessProcess` → `domain:BusinessProcess`/`event:EventType` | Initiates a process or event. |
| `domain:changesStateOf` | `domain:BusinessEvent`/`domain:BusinessProcess` → `domain:BusinessEntity` | Changes business state. |
| `domain:dependsOnCapability` | `domain:BusinessCapability` → `domain:BusinessCapability` | Capability dependency. |
| `domain:producesOutcome` | `domain:BusinessProcess`/`domain:BusinessCapability` → `domain:BusinessOutcome` | Result produced. |
| `domain:measuredBy` | `domain:BusinessObjective`/`domain:BusinessCapability` → `bi:Metric`/`domain:BusinessMetric` | Measurement link. |
| `domain:hasLifecycle` | `domain:BusinessEntity` → `domain:BusinessLifecycle` | Lifecycle of entity. |
| `domain:hasState` | `domain:BusinessLifecycle` → `domain:BusinessState` | State membership. |
| `domain:hasTransition` | `domain:BusinessLifecycle` → `data:Transition`/`domain:BusinessTransition` | Allowed transition. |

Lifecycle transitions and business rules are business semantics. Implementations can realize them in services, database constraints, and UI controls.

---

