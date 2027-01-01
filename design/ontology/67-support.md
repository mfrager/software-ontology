# Support and service management (`support:`)

**Purpose:** Model support cases, queues, service levels, escalations, knowledge articles, defects, triage, and root-cause records.

## Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `support:SupportCase` | `core:KnowledgeObject` | Customer or internal support request. |
| `support:Queue` | `core:KnowledgeObject` | Ordered work queue for cases. |
| `support:SLA` | `contract:Contract` | Service-level agreement for support. |
| `support:Escalation` | `core:KnowledgeObject` | Move of a case to a higher support tier. |
| `support:AgentAssignment` | `core:KnowledgeObject` | Assignment of a case to a support agent. |
| `support:KnowledgeArticle` | `documentation:DocumentationPage` | Reusable support article. |
| `support:Macro` | `core:Template` | Reusable response or action sequence for a case. |
| `support:SatisfactionScore` | `core:KnowledgeObject` | User satisfaction rating. |
| `support:Defect` | `core:KnowledgeObject` | Confirmed product defect. |
| `support:Triage` | `core:KnowledgeObject` | Assessment of priority, impact, and ownership. |
| `support:RootCause` | `core:KnowledgeObject` | Underlying cause of an issue. |
| `support:SupportTier` | `skos:Concept` | Tier zero, one, two, or three. |
| `support:CasePriority` | `skos:Concept` | Urgency and impact classification. |

## Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `support:hasCase` | Object | `support:Queue`/`delivery:Project` → `support:SupportCase` | Support case. |
| `support:inQueue` | Object | `support:SupportCase` → `support:Queue` | Queue membership. |
| `support:assignedToAgent` | Object | `support:SupportCase`/`support:AgentAssignment` → `auth:Principal`/`agent:Agent`/`agent:Role` | Assigned agent. |
| `support:hasAssignment` | Object | `support:SupportCase` → `support:AgentAssignment` | Assignment. |
| `support:hasSLA` | Object | `support:SupportCase`/`support:Queue`/`support:SLA` → `support:SLA`/`contract:Contract` | Service-level agreement. |
| `support:slaTarget` | Datatype | `support:SLA` → `xsd:duration` | Response or resolution target. |
| `support:hasEscalation` | Object | `support:SupportCase` → `support:Escalation` | Escalation. |
| `support:escalatesToTier` | Object | `support:Escalation` → `support:SupportTier` | Target tier. |
| `support:hasPriority` | Object | `support:SupportCase`/`support:Defect` → `support:CasePriority` | Priority. |
| `support:reportedBy` | Object | `support:SupportCase` → `auth:Principal`/`domain:BusinessActor` | Reporter. |
| `support:relatesToDefect` | Object | `support:SupportCase` → `support:Defect` | Related defect. |
| `support:hasTriage` | Object | `support:SupportCase`/`support:Defect` → `support:Triage` | Triage record. |
| `support:triageOwner` | Object | `support:Triage` → `auth:Principal`/`delivery:Team` | Triage owner. |
| `support:triageOutcome` | Datatype | `support:Triage` → `xsd:string` | Accepted, rejected, duplicate, or deferred. |
| `support:hasRootCause` | Object | `support:Defect`/`runtime:OperationalIncident`/`support:SupportCase` → `support:RootCause` | Root cause. |
| `support:hasMacro` | Object | `support:Queue`/`support:SupportCase` → `support:Macro` | Macro. |
| `support:hasKnowledgeArticle` | Object | `support:SupportCase`/`support:Queue` → `support:KnowledgeArticle` | Knowledge article. |
| `support:hasSatisfactionScore` | Object | `support:SupportCase` → `support:SatisfactionScore` | Satisfaction score. |
| `support:scoreValue` | Datatype | `support:SatisfactionScore` → `xsd:decimal` | Score value. |
