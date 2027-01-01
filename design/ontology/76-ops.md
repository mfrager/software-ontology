# IT operations and service management (`ops:`)

**Purpose:** Model service catalogs, configuration items, ITIL-style change, problem, and incident records, postmortems, maintenance tasks, runbook execution, teams, shifts, and handovers. Runtime health and telemetry stay in `runtime:`, `observe:`, and `test:`.

## Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `ops:ServiceCatalogItem` | `core:KnowledgeObject` | Published service offered to users. |
| `ops:ServiceRequest` | `core:KnowledgeObject` | User request for a catalog service. |
| `ops:ServiceDeskTicket` | `support:SupportCase` | Support or service desk ticket. |
| `ops:ConfigurationItem` | `core:KnowledgeObject` | Asset or service component under configuration management. |
| `ops:CMDB` | `core:KnowledgeObject` | Configuration management database. |
| `ops:ConfigurationBaseline` | `core:KnowledgeObject` | Approved state of configuration items. |
| `ops:ConfigurationRelationship` | `core:Dependency` | Relationship between configuration items. |
| `ops:ChangeRecord` | `core:KnowledgeObject` | Record of a change. |
| `ops:ChangeAdvisoryBoard` | `domain:BusinessActor` | Group that approves changes. |
| `ops:StandardChange` | `ops:ChangeRecord` | Pre-approved low-risk change. |
| `ops:NormalChange` | `ops:ChangeRecord` | Change that needs review. |
| `ops:EmergencyChange` | `ops:ChangeRecord` | Urgent change with expedited review. |
| `ops:ProblemRecord` | `core:KnowledgeObject` | Root cause investigation for incidents. |
| `ops:KnownError` | `core:KnowledgeObject` | Problem with known cause and workaround. |
| `ops:IncidentRecord` | `core:KnowledgeObject` | Operational incident record. |
| `ops:MajorIncident` | `ops:IncidentRecord` | High-impact incident. |
| `ops:IncidentTimelineEntry` | `core:KnowledgeObject` | Event in an incident timeline. |
| `ops:Postmortem` | `core:KnowledgeObject` | Review after an incident. |
| `ops:ActionItem` | `delivery:WorkItem` | Follow-up action from a review. |
| `ops:CorrectiveAction` | `core:KnowledgeObject` | Action to prevent recurrence. |
| `ops:OperationalReadinessReview` | `core:KnowledgeObject` | Review before a release or service launch. |
| `ops:MaintenanceTask` | `core:KnowledgeObject` | Planned maintenance work. |
| `ops:MaintenancePlan` | `core:Specification` | Plan of maintenance tasks. |
| `ops:OperationsTeam` | `delivery:Team` | Team that operates services. |
| `ops:Shift` | `time:Interval` | Work shift. |
| `ops:Handover` | `core:KnowledgeObject` | Handover notes between shifts. |
| `ops:RunbookExecution` | `core:KnowledgeObject` | Execution of a runbook. |
| `ops:AlertRoute` | `core:KnowledgeObject` | Route from alert to team or responder. |
| `ops:OperationalRisk` | `security:Risk` | Risk to service operations. |
| `ops:CapacityReview` | `core:KnowledgeObject` | Review of capacity against demand. |
| `ops:ServiceHealthReview` | `core:KnowledgeObject` | Periodic review of service health. |
| `ops:OperationalMetric` | `bi:Metric` | Metric used for operations. |
| `ops:ShiftSchedule` | `core:KnowledgeObject` | Schedule of shifts and teams. |
| `ops:EscalationMatrix` | `core:Specification` | Matrix of escalation contacts and triggers. |

## Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `ops:hasCatalogItem` | Object | `ops:ServiceCatalog`/`delivery:Project` → `ops:ServiceCatalogItem` | Catalog item. |
| `ops:requestsService` | Object | `ops:ServiceRequest` → `ops:ServiceCatalogItem` | Requested service. |
| `ops:requestedBy` | Object | `ops:ServiceRequest` → `auth:Principal`/`domain:BusinessActor` | Requester. |
| `ops:fulfilledBy` | Object | `ops:ServiceRequest` → `ops:ServiceDeskTicket`/`delivery:WorkItem` | Fulfillment record. |
| `ops:hasConfigurationItem` | Object | `ops:CMDB`/`architecture:System` → `ops:ConfigurationItem` | Configuration item. |
| `ops:configurationOf` | Object | `ops:ConfigurationItem` → `core:Artifact`/`deploy:InfrastructureResource`/`hardware:HardwareAsset` | Represented asset or service. |
| `ops:hasRelationship` | Object | `ops:ConfigurationItem` → `ops:ConfigurationRelationship` | CI relationship. |
| `ops:relatedCI` | Object | `ops:ConfigurationRelationship` → `ops:ConfigurationItem` | Related CI. |
| `ops:hasBaseline` | Object | `ops:CMDB`/`architecture:System` → `ops:ConfigurationBaseline` | Configuration baseline. |
| `ops:baselineIncludes` | Object | `ops:ConfigurationBaseline` → `ops:ConfigurationItem` | CI in baseline. |
| `ops:hasChangeRecord` | Object | `ops:ConfigurationItem`/`core:Artifact` → `ops:ChangeRecord` | Change record. |
| `ops:changeOf` | Object | `ops:ChangeRecord` → `ops:ConfigurationItem`/`devops:ChangeRequest` | Changed item. |
| `ops:approvedByBoard` | Object | `ops:ChangeRecord` → `ops:ChangeAdvisoryBoard` | Approving board. |
| `ops:hasProblemRecord` | Object | `ops:IncidentRecord`/`ops:ConfigurationItem` → `ops:ProblemRecord` | Problem record. |
| `ops:problemHasKnownError` | Object | `ops:ProblemRecord` → `ops:KnownError` | Known error. |
| `ops:knownErrorWorkaround` | Datatype | `ops:KnownError` → `rdf:langString` | Workaround. |
| `ops:hasIncidentRecord` | Object | `ops:ConfigurationItem`/`runtime:RuntimeService` → `ops:IncidentRecord` | Incident record. |
| `ops:hasTimelineEntry` | Object | `ops:IncidentRecord` → `ops:IncidentTimelineEntry` | Timeline entry. |
| `ops:timelineTime` | Datatype | `ops:IncidentTimelineEntry` → `xsd:dateTime` | Entry time. |
| `ops:incidentOf` | Object | `ops:IncidentRecord` → `ops:ConfigurationItem`/`runtime:RuntimeService` | Affected item. |
| `ops:hasPostmortem` | Object | `ops:IncidentRecord` → `ops:Postmortem` | Postmortem. |
| `ops:postmortemAction` | Object | `ops:Postmortem` → `ops:ActionItem`/`ops:CorrectiveAction` | Follow-up action. |
| `ops:hasCorrectiveAction` | Object | `ops:ProblemRecord`/`security:SecurityFinding` → `ops:CorrectiveAction` | Corrective action. |
| `ops:hasReadinessReview` | Object | `deploy:Release`/`runtime:RuntimeService` → `ops:OperationalReadinessReview` | Readiness review. |
| `ops:hasMaintenanceTask` | Object | `ops:MaintenancePlan` → `ops:MaintenanceTask` | Maintenance task. |
| `ops:hasMaintenancePlan` | Object | `runtime:RuntimeService`/`architecture:System` → `ops:MaintenancePlan` | Maintenance plan. |
| `ops:maintenanceFor` | Object | `ops:MaintenanceTask` → `ops:ConfigurationItem`/`runtime:RuntimeService` | Maintained item. |
| `ops:maintenanceWindow` | Object | `ops:MaintenanceTask`/`ops:MaintenancePlan` → `deploy:MaintenanceWindow` | Window. |
| `ops:hasOperationsTeam` | Object | `runtime:RuntimeService`/`ops:ConfigurationItem` → `ops:OperationsTeam` | Operating team. |
| `ops:hasShift` | Object | `ops:OperationsTeam`/`ops:ShiftSchedule` → `ops:Shift` | Shift. |
| `ops:shiftMember` | Object | `ops:Shift` → `auth:Principal`/`prov:Agent` | Shift member. |
| `ops:hasHandover` | Object | `ops:Shift` → `ops:Handover` | Handover. |
| `ops:handoverTo` | Object | `ops:Handover` → `ops:OperationsTeam`/`ops:Shift` | Receiving team or shift. |
| `ops:executesRunbook` | Object | `ops:RunbookExecution` → `documentation:Runbook`/`runtime:Runbook` | Executed runbook. |
| `ops:runbookFor` | Object | `ops:RunbookExecution` → `ops:IncidentRecord`/`runtime:OperationalIncident` | For incident. |
| `ops:hasAlertRoute` | Object | `observe:Alert`/`ops:OperationsTeam` → `ops:AlertRoute` | Alert route. |
| `ops:alertRouteTarget` | Object | `ops:AlertRoute` → `ops:OperationsTeam`/`auth:Principal`/`runtime:OnCallSchedule` | Route target. |
| `ops:hasOperationalRisk` | Object | `runtime:RuntimeService`/`ops:ConfigurationItem` → `ops:OperationalRisk` | Operational risk. |
| `ops:hasCapacityReview` | Object | `runtime:RuntimeService`/`architecture:System` → `ops:CapacityReview` | Capacity review. |
| `ops:hasHealthReview` | Object | `runtime:RuntimeService` → `ops:ServiceHealthReview` | Health review. |
| `ops:hasShiftSchedule` | Object | `ops:OperationsTeam` → `ops:ShiftSchedule` | Shift schedule. |
| `ops:hasEscalationMatrix` | Object | `ops:OperationsTeam`/`runtime:RuntimeService` → `ops:EscalationMatrix` | Escalation matrix. |
