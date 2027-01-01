# Forms (`form:`)

**Purpose:** Model forms, fields, validation, conditional display, submissions, and attachments. Form models connect UI, data, and workflow.

## Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `form:FormDefinition` | `core:Template` | Reusable form definition. |
| `form:FormSection` | `core:KnowledgeObject` | Logical section of a form. |
| `form:FormField` | `core:KnowledgeObject` | One field in a form. |
| `form:FieldValidation` | `core:Constraint` | Validation rule for a field. |
| `form:ConditionalVisibility` | `core:Constraint` | Rule that shows or hides a field. |
| `form:Submission` | `core:KnowledgeObject` | Submitted form data. |
| `form:FormDraft` | `core:KnowledgeObject` | Saved incomplete form. |
| `form:Attachment` | `file:FileObject` | File attached to a form or submission. |
| `form:FormVersion` | `core:Version` | Version of a form definition. |
| `form:FormState` | `interaction:State` | Interaction state of a form. |

## Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `form:hasSection` | Object | `form:FormDefinition` → `form:FormSection` | Form section. |
| `form:hasField` | Object | `form:FormDefinition`/`form:FormSection` → `form:FormField` | Form field. |
| `form:fieldFor` | Object | `form:FormField` → `data:Attribute`/`contract:SchemaProperty`/`core:Parameter` | Bound data field. |
| `form:hasValidation` | Object | `form:FormField` → `form:FieldValidation` | Field validation. |
| `form:hasConditionalVisibility` | Object | `form:FormField`/`form:FormSection` → `form:ConditionalVisibility` | Visibility rule. |
| `form:visibilityCondition` | Object | `form:ConditionalVisibility` → `core:Constraint`/`interaction:Guard` | Condition. |
| `form:submittedForm` | Object | `form:Submission` → `form:FormDefinition`/`form:FormVersion` | Submitted form. |
| `form:submissionData` | Object | `form:Submission` → `data:Entity`/`data:DataTransferObject` | Submitted data. |
| `form:submittedBy` | Object | `form:Submission` → `auth:Principal` | Submitter. |
| `form:hasDraft` | Object | `form:FormDefinition`/`auth:Principal` → `form:FormDraft` | Draft. |
| `form:hasAttachment` | Object | `form:Submission`/`form:FormDraft` → `form:Attachment` | Attachment. |
| `form:hasFormVersion` | Object | `form:FormDefinition` → `form:FormVersion` | Version. |
