## 15. Authorization (`auth:`)

**Purpose:** Model access semantics separately from runtime policy evaluation. Supports RBAC, ABAC, and relationship-based access as composable mechanisms.

### 15.1 Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `auth:Principal` | `core:KnowledgeObject` | User, service, or agent. |
| `auth:HumanUser` | `auth:Principal` | Human principal. |
| `auth:ServicePrincipal` | `auth:Principal` | Service account. |
| `auth:AgentPrincipal` | `auth:Principal` | Automated agent principal. |
| `auth:Role` | `core:KnowledgeObject` | Named authorization role. |
| `auth:Permission` | `core:KnowledgeObject` | Allowed operation. |
| `auth:Action` | `core:KnowledgeObject` | Operation verb. |
| `auth:Resource` | `core:KnowledgeObject` | Protected object. |
| `auth:ResourceType` | `core:KnowledgeObject` | Class or type of protected object. |
| `auth:Policy` | `core:Specification` | Authorization rule. |
| `auth:PolicyRule` | `core:Rule`/`core:Constraint` | Individual rule in a policy. |
| `auth:Condition` | `core:Constraint` | Conditional evaluation. |
| `auth:PolicyCondition` | `auth:Condition` | Condition used by a policy. |
| `auth:Relationship` | `core:KnowledgeObject` | Relationship relevant to access. |
| `auth:OwnershipRelationship` | `auth:Relationship` | Ownership link. |
| `auth:Scope` | `core:KnowledgeObject` | Tenant, team, organization, or object scope. |
| `auth:TenantScope` | `auth:Scope` | Tenant boundary. |
| `auth:OrganizationScope` | `auth:Scope` | Organization boundary. |
| `auth:TeamScope` | `auth:Scope` | Team boundary. |
| `auth:Grant` | `core:KnowledgeObject` | Explicit permission assignment. |
| `auth:Revocation` | `core:KnowledgeObject` | Explicit removal of permission. |
| `auth:Delegation` | `core:KnowledgeObject` | Delegated authority. |
| `auth:SeparationOfDutyConstraint` | `core:Constraint` | Mutually exclusive duties. |
| `auth:AccessContext` | `core:KnowledgeObject` | Runtime context of an access request. |
| `auth:Obligation` | `core:KnowledgeObject` | Required action when access is granted. |
| `auth:AuthorizationObligation` | `auth:Obligation` | Access-specific obligation. |
| `auth:Decision` | `core:KnowledgeObject` | Authorization outcome. |
| `auth:PolicyDecision` | `auth:Decision` | Policy evaluation result. |

### 15.2 Object properties

| Term | Domain → Range | Description |
| --- | --- | --- |
| `auth:grantsPermission` | `auth:Role`/`auth:Grant` → `auth:Permission` | Grants permission. |
| `auth:grants` | `auth:Policy`/`auth:Role` → `auth:Permission`/`auth:Action` | Grants. |
| `auth:denies` | `auth:Policy`/`auth:PolicyRule` → `auth:Permission`/`auth:Action` | Denies. |
| `auth:operation` | `auth:Permission` → `auth:Action` | Operation verb. |
| `auth:resourceType` | `auth:Permission`/`auth:Policy` → `auth:ResourceType`/`data:Entity` | Protected type. |
| `auth:appliesTo` | `auth:Policy` → `auth:Resource`/`auth:ResourceType`/`data:Entity`/`ui:View` | Policy scope. |
| `auth:requiresPermission` | `auth:Policy` → `auth:Permission` | Needed permission. |
| `auth:requiresRelationship` | `auth:Policy` → `auth:Relationship`/`auth:OwnershipRelationship` | Needed relation. |
| `auth:requiresCondition` | `auth:Policy` → `auth:Condition` | Condition. |
| `auth:evaluates` | `auth:Policy` → `auth:Condition`/`auth:AccessContext` | Evaluates. |
| `auth:inheritsFrom` | `auth:Role`/`auth:Policy` → `auth:Role`/`auth:Policy` | Inheritance. |
| `auth:overrides` | `auth:Policy` → `auth:Policy` | Override. |
| `auth:delegatesTo` | `auth:Principal`/`auth:Role` → `auth:Principal`/`auth:Role` | Delegation. |
| `auth:constrainedBy` | `auth:Policy`/`auth:Role` → `core:Constraint`/`auth:SeparationOfDutyConstraint` | Constraint. |
| `auth:auditedBy` | `auth:Policy` → `test:TestCase`/`security:SecurityReview` | Audit evidence. |
| `auth:hasScope` | `auth:Grant`/`auth:Policy` → `auth:Scope` | Scope. |
| `auth:hasPrincipal` | `auth:Grant` → `auth:Principal` | Grantee. |
| `auth:hasRole` | `auth:Principal` → `auth:Role` | Role assignment. |
| `auth:hasObligation` | `auth:Policy` → `auth:Obligation` | Obligation. |
| `auth:reportsDecision` | `auth:Decision` → `auth:Policy`/`auth:PolicyRule` | Source policy. |
| `auth:decidedFor` | `auth:Decision` → `auth:Principal`/`auth:Resource` | Subject/object. |
| `auth:usesPolicy` | `ui:View`/`contract:Contract`/`data:Table` → `auth:Policy` | Applies policy. |

### 15.3 Datatype properties

| Term | Domain → Range | Description |
| --- | --- | --- |
| `auth:effect` | `auth:PolicyDecision`/`auth:Decision` → `xsd:string` | `allow`, `deny`, or `not-applicable`. |
| `auth:policyExpression` | `auth:PolicyCondition` → `xsd:string` | Structured or textual condition expression. |
| `auth:defaultDeny` | `auth:Policy` → `xsd:boolean` | Default-deny marker. |
| `auth:decisionTime` | `auth:Decision` → `xsd:dateTime` | Evaluation time. |

Default-deny is an operational policy outside OWL. OWL supplies structured policy vocabulary; SHACL validates policy definitions; a policy engine evaluates runtime access. OWL open-world reasoning must not treat a missing authorization fact as an explicit denial.

---

