# Project delivery (`delivery:`)

**Purpose:** Model projects, work items, estimates, capacity, sprints, milestones, and delivery flow.

## Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `delivery:Project` | `core:KnowledgeObject` | Collection of work with a goal and boundary. |
| `delivery:Epic` | `delivery:WorkItem` | Large body of work that contains stories. |
| `delivery:Story` | `delivery:WorkItem` | User-valued unit of work. |
| `delivery:Task` | `delivery:WorkItem` | Technical unit of work. |
| `delivery:WorkItem` | `core:KnowledgeObject` | Any tracked unit of work. |
| `delivery:Sprint` | `time:Interval` | Fixed time box for work. |
| `delivery:Milestone` | `core:KnowledgeObject` | Significant delivery point. |
| `delivery:Estimate` | `core:KnowledgeObject` | Size or effort estimate. |
| `delivery:Capacity` | `core:KnowledgeObject` | Available effort in a period. |
| `delivery:DependencyLink` | `core:Dependency` | Dependency between work items. |
| `delivery:DeliveryBoard` | `core:KnowledgeObject` | Board that shows work flow. |
| `delivery:Burndown` | `bi:Visualization` | Chart of remaining work over time. |
| `delivery:Team` | `domain:BusinessActor` | Group that performs work. |
| `delivery:Backlog` | `core:KnowledgeObject` | Ordered list of planned work. |
| `delivery:ProjectBootstrap` | `core:Specification` | Inputs, steps, and checks that initialize a project workspace. |
| `delivery:BootstrapStep` | `core:KnowledgeObject` | One ordered action in a project bootstrap. |
| `delivery:DesignSpecification` | `core:Specification` | Generated design specification for a project, ready for a coding agent. |
| `delivery:DesignElement` | `core:KnowledgeObject` | Node in a hierarchical project design breakdown. |
| `delivery:ElementDetail` | `core:KnowledgeObject` | Key-value detail on a design element. |

## Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `delivery:belongsToProject` | Object | `delivery:WorkItem`/`delivery:Sprint`/`delivery:Milestone` → `delivery:Project` | Project membership. |
| `delivery:hasWorkItem` | Object | `delivery:Project`/`delivery:Epic`/`delivery:Sprint`/`delivery:Backlog` → `delivery:WorkItem` | Work item. |
| `delivery:parentWorkItem` | Object | `delivery:WorkItem` → `delivery:WorkItem` | Parent item. |
| `delivery:assignedToTeam` | Object | `delivery:WorkItem`/`delivery:Project` → `delivery:Team` | Assigned team. |
| `delivery:assignedToPerson` | Object | `delivery:WorkItem` → `auth:Principal` | Assignee. |
| `delivery:hasEstimate` | Object | `delivery:WorkItem` → `delivery:Estimate` | Estimate. |
| `delivery:estimateValue` | Datatype | `delivery:Estimate` → `xsd:decimal` | Estimate value. |
| `delivery:hasCapacity` | Object | `delivery:Team`/`delivery:Sprint` → `delivery:Capacity` | Capacity. |
| `delivery:capacityValue` | Datatype | `delivery:Capacity` → `xsd:decimal` | Capacity value. |
| `delivery:hasDependencyLink` | Object | `delivery:WorkItem` → `delivery:DependencyLink` | Dependency. |
| `delivery:dependsOnWorkItem` | Object | `delivery:DependencyLink` → `delivery:WorkItem` | Dependency target. |
| `delivery:inSprint` | Object | `delivery:WorkItem` → `delivery:Sprint` | Sprint membership. |
| `delivery:hasMilestone` | Object | `delivery:Project` → `delivery:Milestone` | Milestone. |
| `delivery:hasBoard` | Object | `delivery:Project`/`delivery:Sprint` → `delivery:DeliveryBoard` | Delivery board. |
| `delivery:hasBurndown` | Object | `delivery:Sprint`/`delivery:Project` → `delivery:Burndown` | Burndown chart. |
| `delivery:backlogItem` | Object | `delivery:Backlog` → `delivery:WorkItem` | Ordered work item. |
| `delivery:hasBootstrap` | Object | `delivery:Project` → `delivery:ProjectBootstrap` | Project bootstrap plan. |
| `delivery:hasBootstrapStep` | Object | `delivery:ProjectBootstrap` → `delivery:BootstrapStep` | Ordered bootstrap step. |
| `delivery:bootstrapOrder` | Datatype | `delivery:BootstrapStep` → `xsd:integer` | Step order. |
| `delivery:bootstrapCommand` | Datatype | `delivery:BootstrapStep` → `xsd:string` | Command or action for a bootstrap step. |
| `delivery:bootstrapPrerequisite` | Datatype | `delivery:ProjectBootstrap` → `xsd:string` | Required condition or tool before bootstrap. |
| `delivery:bootstrapVerification` | Datatype | `delivery:ProjectBootstrap` → `xsd:string` | Check that proves bootstrap succeeded. |
| `delivery:hasDesignSpecification` | Object | `delivery:Project` → `delivery:DesignSpecification` | Design specification for the project. |
| `delivery:specFormat` | Datatype | `delivery:DesignSpecification` → `xsd:string` | Output format, such as Markdown. |
| `delivery:specOutputPath` | Datatype | `delivery:DesignSpecification` → `xsd:string` | Output path relative to the project directory. |
| `delivery:elementKind` | Datatype | `delivery:DesignElement` → `xsd:string` | Kind of design element, such as requirement, module, interface, rule, or test. |
| `delivery:elementStatus` | Datatype | `delivery:DesignElement` → `xsd:string` | Status of a design element. |
| `delivery:elementPriority` | Datatype | `delivery:DesignElement` → `xsd:string` | Priority of a design element. |
| `delivery:elementOwner` | Datatype | `delivery:DesignElement` → `xsd:string` | Person or team responsible for a design element. |
| `delivery:elementTag` | Datatype | `delivery:DesignElement` → `xsd:string` | Tag on a design element; repeatable. |
| `delivery:elementReference` | Datatype | `delivery:DesignElement` → `xsd:string` | Identifier of a related element, requirement, module, or artifact; repeatable. |
| `delivery:hasElementDetail` | Object | `delivery:DesignElement` → `delivery:ElementDetail` | Key-value detail of a design element. |
| `delivery:hasChildElement` | Object | `delivery:DesignElement` → `delivery:DesignElement` | Child design element; subproperty of `core:composedOf`. |
