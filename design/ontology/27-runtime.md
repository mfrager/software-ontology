## 28. Runtime and observability (`runtime:`, `observe:`)

**Purpose:** Describe running services and links among runtime resources; model logs, metrics, traces, alerts, and SLOs with OpenTelemetry-aligned semantics.

### 28.1 Runtime classes (`runtime:`)

| Term | Subclass of | Description |
| --- | --- | --- |
| `runtime:RuntimeService` | `core:Artifact` | Running service definition. |
| `runtime:RuntimeInstance` | `core:Implementation` | Running instance. |
| `runtime:Process` | `architecture:Process` | Running process. |
| `runtime:Worker` | `core:Artifact` | Background worker. |
| `runtime:ScheduledJob` | `core:Artifact` | Scheduled job. |
| `runtime:Queue` | `core:KnowledgeObject` | Work or message queue. |
| `runtime:QueueConsumer` | `core:Artifact` | Consumer of a queue. |
| `runtime:RuntimeDependency` | `core:Dependency` | Dependency at runtime. |
| `runtime:RuntimeConfiguration` | `core:KnowledgeObject` | Runtime configuration. |
| `runtime:RuntimeDefinition` | `core:Specification` | Description of how an artifact runs. |
| `runtime:ResourceRequirement` | `core:KnowledgeObject` | Resource need. |
| `runtime:HealthStatus` | `skos:Concept` | Healthy, degraded, unhealthy, or unknown. |
| `runtime:OperationalIncident` | `core:KnowledgeObject` | Operational disruption. |
| `runtime:Runbook` | `documentation:Runbook` | Operational procedure. |
| `runtime:IncidentResponse` | `core:KnowledgeObject` | Response process or record. |
| `runtime:RecoveryAction` | `core:KnowledgeObject` | Recovery step. |

### 28.2 Runtime properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `runtime:instanceOf` | Object | `runtime:RuntimeInstance` → `runtime:RuntimeService`/`core:Artifact` | Instantiated service. |
| `runtime:runsOnNode` | Object | `runtime:RuntimeInstance`/`runtime:Process` → `deploy:Node` | Host. |
| `runtime:dependsOnService` | Object | `runtime:RuntimeService`/`runtime:RuntimeInstance` → `runtime:RuntimeService`/`core:Artifact` | Runtime dependency. |
| `runtime:usesQueue` | Object | `runtime:RuntimeService`/`runtime:Worker` → `runtime:Queue` | Queue. |
| `runtime:consumesQueue` | Object | `runtime:QueueConsumer` → `runtime:Queue` | Consumed queue. |
| `runtime:usesConfiguration` | Object | `runtime:RuntimeInstance`/`runtime:RuntimeService` → `runtime:RuntimeConfiguration` | Configuration. |
| `runtime:hasHealthStatus` | Object | `runtime:RuntimeInstance`/`runtime:RuntimeService` → `runtime:HealthStatus` | Health. |
| `runtime:recoversThrough` | Object | `runtime:OperationalIncident` → `runtime:RecoveryAction`/`runtime:Runbook` | Recovery. |
| `runtime:incidentAffects` | Object | `runtime:OperationalIncident` → `runtime:RuntimeService`/`runtime:RuntimeInstance` | Affected resource. |
| `runtime:hasResourceRequirement` | Object | `runtime:RuntimeService`/`runtime:RuntimeInstance` → `runtime:ResourceRequirement` | Requirement. |
| `runtime:cpuRequest` | Datatype | `runtime:ResourceRequirement` → `xsd:string` | CPU request. |
| `runtime:memoryRequest` | Datatype | `runtime:ResourceRequirement` → `xsd:string` | Memory request. |
| `runtime:storageRequest` | Datatype | `runtime:ResourceRequirement` → `xsd:string` | Storage request. |



## Runtime expansion

### Additional classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `runtime:OnCallSchedule` | `core:KnowledgeObject` | Rotation schedule for on-call responders. |
| `runtime:OnCallRotation` | `core:KnowledgeObject` | One rotation in an on-call schedule. |
| `runtime:EscalationPolicy` | `core:Specification` | Escalation path for alerts or incidents. |
| `runtime:ServiceDependencyGraph` | `core:KnowledgeObject` | Runtime dependency graph. |
| `runtime:CircuitBreakerState` | `core:KnowledgeObject` | Open, half-open, or closed state of a circuit breaker. |

### Additional properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `runtime:hasOnCallSchedule` | Object | `runtime:RuntimeService`/`architecture:System` → `runtime:OnCallSchedule` | On-call schedule. |
| `runtime:hasRotation` | Object | `runtime:OnCallSchedule` → `runtime:OnCallRotation` | Rotation. |
| `runtime:rotationMember` | Object | `runtime:OnCallRotation` → `prov:Agent`/`auth:Principal` | Responder. |
| `runtime:rotationStart` | Datatype | `runtime:OnCallRotation` → `xsd:dateTime` | Start time. |
| `runtime:rotationEnd` | Datatype | `runtime:OnCallRotation` → `xsd:dateTime` | End time. |
| `runtime:usesEscalationPolicy` | Object | `runtime:OnCallSchedule`/`runtime:OperationalIncident` → `runtime:EscalationPolicy` | Escalation policy. |
| `runtime:escalatesTo` | Object | `runtime:EscalationPolicy`/`runtime:OperationalIncident` → `auth:Principal`/`agent:Role` | Escalation target. |
| `runtime:hasDependencyGraph` | Object | `runtime:RuntimeService`/`architecture:System` → `runtime:ServiceDependencyGraph` | Dependency graph. |
| `runtime:graphContains` | Object | `runtime:ServiceDependencyGraph` → `runtime:RuntimeService` | Graph node. |
| `runtime:hasBreakerState` | Object | `runtime:RuntimeService`/`runtime:CircuitBreaker` → `runtime:CircuitBreakerState` | Breaker state. |
