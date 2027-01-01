## 19. Events and workflows (`event:`)

**Purpose:** Model business events separately from UI, activity records, notifications, subscriptions, and executable workflows.

### 19.1 Event classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `event:Event` | `core:KnowledgeObject` | Occurrence of something that happened. |
| `event:EventType` | `core:KnowledgeObject` | Category of event. |
| `event:EventSchema` | `contract:Schema` | Event payload structure. |
| `event:EventProducer` | `core:Artifact` | System producing events. |
| `event:EventConsumer` | `core:Artifact` | System consuming events. |
| `event:Subscription` | `core:KnowledgeObject` | Subscription specification. |
| `event:EventSubscription` | `event:Subscription` | Event-specific subscription. |
| `event:EventChannel` | `core:KnowledgeObject` | Channel for events. |
| `event:EventBroker` | `core:KnowledgeObject` | Event routing infrastructure. |
| `event:EventEnvelope` | `contract:DataContract` | Wrapper for event delivery. |
| `event:EventHandler` | `core:Artifact` | Handler for an event. |
| `event:Projection` | `core:KnowledgeObject` | Derived event-driven data representation. |
| `event:EventProjection` | `event:Projection` | Event-driven read model. |
| `event:EventStore` | `core:KnowledgeObject` | Durable event log. |
| `event:DeadLetterQueue` | `core:KnowledgeObject` | Store for failed messages. |
| `event:RetryPolicy` | `core:Constraint` | Retry behavior. |
| `event:CompensationAction` | `core:KnowledgeObject` | Action that reverses a prior effect. |
| `event:ActivityType` | `core:KnowledgeObject` | Category of business activity. |
| `event:ActivityRecord` | `core:KnowledgeObject` | Actual recorded activity. |
| `event:NotificationRule` | `core:Specification` | Notification policy. |
| `event:DeliveryChannel` | `core:KnowledgeObject` | Email, in-app, SMS, push, or webhook. |
| `event:Notification` | `core:KnowledgeObject` | Delivered information to a recipient. |
| `event:UIEventSubscription` | `event:Subscription` | UI subscription for live presentation. |
| `event:OrderingRule` | `core:Constraint` | Ordering guarantee. |
| `event:IdempotencyRule` | `core:Constraint` | Duplicate-suppression rule. |
| `event:DeliverySemantics` | `skos:Concept` | At-most-once, at-least-once, exactly-once intent. |

### 19.2 Workflow classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `event:Workflow` | `core:Artifact` | Executable workflow. |
| `event:WorkflowDefinition` | `core:Specification` | Workflow structure. |
| `event:WorkflowInstance` | `core:Implementation` | Running workflow instance. |
| `event:WorkflowStep` | `core:KnowledgeObject` | Node in a workflow graph. |
| `event:WorkflowTrigger` | `core:KnowledgeObject` | Trigger that starts a workflow. |
| `event:WorkflowAction` | `core:KnowledgeObject` | Action executed by a step. |
| `event:WorkflowCondition` | `core:Constraint` | Branch or guard condition. |
| `event:WorkflowBranch` | `event:WorkflowStep` | Conditional branch. |
| `event:WorkflowLoop` | `event:WorkflowStep` | Loop construct. |
| `event:WorkflowWait` | `event:WorkflowStep` | Wait state. |
| `event:WorkflowParallelBlock` | `event:WorkflowStep` | Parallel execution block. |
| `event:WorkflowJoin` | `event:WorkflowStep` | Join point for parallel paths. |
| `event:WorkflowTimer` | `event:WorkflowStep` | Scheduled or delayed step. |
| `event:WorkflowVariable` | `core:Parameter` | Workflow data variable. |
| `event:WorkflowResult` | `core:KnowledgeObject` | Output of a workflow run. |
| `event:WorkflowFailure` | `core:KnowledgeObject` | Failure outcome. |
| `event:WorkflowCompensation` | `event:CompensationAction` | Workflow compensation step. |

### 19.3 Event properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `event:hasSchema` | Object | `event:EventType` → `event:EventSchema` | Event payload schema. |
| `event:producedBy` | Object | `event:EventType` → `event:EventProducer` | Producer. |
| `event:consumedBy` | Object | `event:EventType` → `event:EventConsumer` | Consumer. |
| `event:subscribesTo` | Object | `event:Subscription`/`ui:View` → `event:EventType` | Subscribed event types. |
| `event:projectsTo` | Object | `event:Subscription`/`event:EventProjection` → `event:Projection`/`ui:View`/`data:ReadModel` | Projection target. |
| `event:hasProjection` | Object | `event:EventType` → `event:Projection` | Derived projection. |
| `event:handledBy` | Object | `event:EventType` → `event:EventHandler` | Handler. |
| `event:hasRetryPolicy` | Object | `event:Subscription`/`event:EventHandler`/`event:EventChannel` → `event:RetryPolicy` | Retry policy. |
| `event:hasDeadLetterQueue` | Object | `event:Subscription`/`event:EventChannel` → `event:DeadLetterQueue` | Dead-letter target. |
| `event:hasOrderingRule` | Object | `event:EventType`/`event:EventChannel` → `event:OrderingRule` | Ordering rule. |
| `event:hasIdempotencyRule` | Object | `event:EventType`/`event:EventHandler` → `event:IdempotencyRule` | Idempotency rule. |
| `event:deliverySemantics` | Object | `event:Subscription`/`event:EventChannel` → `event:DeliverySemantics` | Delivery guarantee. |
| `event:tenantScoped` | Datatype | `event:EventType`/`event:Subscription` → `xsd:boolean` | Tenant scope. |
| `event:requiredPermission` | Object | `event:Subscription`/`event:EventType` → `auth:Permission` | Authorization requirement. |
| `event:eventVersion` | Object | `event:EventType`/`event:EventSchema` → `core:Version` | Schema version. |
| `event:hasCompensation` | Object | `event:EventType`/`event:WorkflowStep` → `event:CompensationAction` | Compensation action. |

### 19.4 Notification and activity properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `event:notifies` | Object | `event:NotificationRule` → `auth:Principal`/`domain:BusinessRole` | Recipient. |
| `event:triggeredByEvent` | Object | `event:NotificationRule`/`event:ActivityType` → `event:EventType` | Triggering event. |
| `event:deliversVia` | Object | `event:NotificationRule`/`event:Notification` → `event:DeliveryChannel` | Channel. |
| `event:hasActivityType` | Object | `event:ActivityRecord` → `event:ActivityType` | Activity category. |
| `event:performedBy` | Object | `event:ActivityRecord` → `auth:Principal`/`prov:Agent` | Actor. |
| `event:about` | Object | `event:ActivityRecord`/`event:Event` → `core:KnowledgeObject` | Subject entity. |
| `event:occurredAt` | Datatype | `event:Event`/`event:ActivityRecord` → `xsd:dateTime` | Occurrence time. |
| `event:notificationTemplate` | Object | `event:NotificationRule` → `ui:ViewTemplate`/`documentation:DocumentationPage` | Notification content. |

### 19.5 Workflow properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `event:hasStep` | Object | `event:Workflow`/`event:WorkflowDefinition` → `event:WorkflowStep` | Step membership. |
| `event:triggeredBy` | Object | `event:Workflow`/`event:WorkflowDefinition` → `event:WorkflowTrigger` | Trigger. |
| `event:triggerEvent` | Object | `event:WorkflowTrigger` → `event:EventType` | Event trigger. |
| `event:triggerSchedule` | Datatype | `event:WorkflowTrigger` → `xsd:string` | Schedule or cron expression. |
| `event:executes` | Object | `event:WorkflowStep` → `event:WorkflowAction` | Executed action. |
| `event:branchesTo` | Object | `event:WorkflowStep` → `event:WorkflowBranch`/`event:WorkflowStep` | Branch target. |
| `event:waitsFor` | Object | `event:WorkflowStep` → `event:EventType`/`event:WorkflowStep` | Wait condition. |
| `event:runsInParallelWith` | Object | `event:WorkflowStep` → `event:WorkflowStep` | Parallel relation. |
| `event:joinsWith` | Object | `event:WorkflowJoin` → `event:WorkflowStep` | Join target. |
| `event:compensatesFor` | Object | `event:WorkflowCompensation`/`event:CompensationAction` → `event:WorkflowStep`/`event:EventType` | Compensated action. |
| `event:producesEvent` | Object | `event:WorkflowStep`/`event:WorkflowAction` → `event:EventType` | Produced event. |
| `event:consumesEvent` | Object | `event:WorkflowStep`/`event:WorkflowTrigger` → `event:EventType` | Consumed event. |
| `event:hasCondition` | Object | `event:WorkflowStep`/`event:WorkflowBranch` → `event:WorkflowCondition` | Condition. |
| `event:usesVariable` | Object | `event:WorkflowStep` → `event:WorkflowVariable` | Variable. |
| `event:hasResult` | Object | `event:WorkflowInstance` → `event:WorkflowResult` | Result. |
| `event:hasFailure` | Object | `event:WorkflowInstance` → `event:WorkflowFailure` | Failure. |

A workflow is an executable graph with typed nodes and edges, not a string of instructions.

---



## Events and workflow expansion

### Additional classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `event:HumanTask` | `event:WorkflowStep` | Task assigned to a person or role. |
| `event:WorkflowApproval` | `event:HumanTask` | Task that requests approval. |
| `event:WorkflowEscalation` | `event:WorkflowStep` | Step that escalates an overdue or blocked task. |
| `event:ProcessManager` | `core:Artifact` | Coordinator that reacts to events and drives a long-running process. |
| `event:EventCatalogEntry` | `core:KnowledgeObject` | Catalog entry for an event type. |
| `event:SchemaUpcastRule` | `core:Specification` | Rule that transforms an old event schema to a newer one. |
| `event:EventSnapshot` | `core:KnowledgeObject` | Point-in-time state derived from an event stream. |
| `event:AssigneeRule` | `core:Specification` | Rule for assigning a human task. |
| `event:EscalationPolicy` | `runtime:EscalationPolicy` | Policy for overdue tasks. |

### Additional properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `event:assignedTo` | Object | `event:HumanTask` → `auth:Principal`/`auth:Role`/`agent:Role` | Task assignee. |
| `event:assignedByRule` | Object | `event:HumanTask` → `event:AssigneeRule` | Assignment rule. |
| `event:dueDate` | Datatype | `event:HumanTask` → `xsd:dateTime` | Task due time. |
| `event:dueIn` | Datatype | `event:HumanTask` → `xsd:duration` | Relative due time. |
| `event:hasEscalationPolicy` | Object | `event:HumanTask`/`event:WorkflowApproval` → `event:EscalationPolicy`/`runtime:EscalationPolicy` | Escalation policy. |
| `event:approvalDecision` | Datatype | `event:WorkflowApproval` → `xsd:string` | Approved, rejected, or pending. |
| `event:hasProcessManager` | Object | `event:EventType`/`event:WorkflowDefinition` → `event:ProcessManager` | Process manager. |
| `event:hasCatalogEntry` | Object | `event:EventType` → `event:EventCatalogEntry` | Catalog entry. |
| `event:catalogOwner` | Object | `event:EventCatalogEntry` → `prov:Agent` | Catalog owner. |
| `event:hasUpcastRule` | Object | `event:EventSchema`/`event:EventType` → `event:SchemaUpcastRule` | Upcast rule. |
| `event:upcastFromVersion` | Object | `event:SchemaUpcastRule` → `core:Version`/`event:EventSchema` | Source version. |
| `event:upcastToVersion` | Object | `event:SchemaUpcastRule` → `core:Version`/`event:EventSchema` | Target version. |
| `event:hasSnapshot` | Object | `event:EventStore`/`event:Projection` → `event:EventSnapshot` | Snapshot. |
| `event:snapshotOf` | Object | `event:EventSnapshot` → `event:EventStore`/`bi:QueryDefinition` | Snapshot source. |
