## 37. RLM and context compiler (`context:`)

**Purpose:** Govern how roles access the knowledge library and build bounded, sufficient context.

### 37.1 Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `context:ContextEnvironment` | `core:KnowledgeObject` | Context assembly environment. |
| `context:ContextPackage` | `core:KnowledgeObject` | Bounded set of context for a task and role. |
| `context:ContextView` | `core:KnowledgeObject` | Query or filtered view over the library for context. |
| `context:ContextRequirement` | `core:Specification` | What context a role or task needs. |
| `context:ContextCandidate` | `core:KnowledgeObject` | Candidate item for inclusion. |
| `context:ContextSource` | `core:KnowledgeObject` | Source of context. |
| `context:ContextSelection` | `core:KnowledgeObject` | Chosen context items. |
| `context:ContextAssembly` | `core:KnowledgeObject` | Assembly process or result. |
| `context:ContextBudget` | `core:Constraint` | Token or item budget. |
| `context:ContextPartition` | `core:KnowledgeObject` | Partition of sources or context. |
| `context:ContextFragment` | `core:KnowledgeObject` | Fragment included in context. |
| `context:ContextSnapshot` | `core:KnowledgeObject` | Immutable context capture. |
| `context:ContextInvalidation` | `core:KnowledgeObject` | Trigger for context expiry. |
| `context:ContextRefresh` | `core:KnowledgeObject` | Context refresh operation. |
| `context:ContextExpansionRequest` | `core:KnowledgeObject` | Request to expand context. |
| `context:RecursiveInvestigation` | `core:KnowledgeObject` | Recursive RLM investigation. |
| `context:InvestigationNode` | `core:KnowledgeObject` | Node in an investigation graph. |
| `context:InvestigationResult` | `core:KnowledgeObject` | Result of an investigation. |
| `context:Subquestion` | `core:KnowledgeObject` | Child question of an investigation. |
| `context:EvidenceBundle` | `core:KnowledgeObject` | Collected evidence. |
| `context:ContextSufficiencyAssessment` | `quality:QualityAssessment` | Whether context is sufficient. |
| `context:Transcript` | `core:KnowledgeObject` | Active working transcript. |
| `context:TranscriptMessage` | `core:KnowledgeObject` | Message in a transcript. |
| `context:TranscriptMutation` | `core:KnowledgeObject` | Change to a transcript. |
| `context:TranscriptCheckpoint` | `core:KnowledgeObject` | Restorable transcript state. |
| `context:CompactionOperation` | `context:TranscriptMutation` | Compaction of a transcript. |

### 37.2 Context relationships and metadata

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `context:derivedFrom` | Object | `context:ContextPackage`/`context:ContextFragment` → `core:KnowledgeObject`/`context:ContextSource` | Derivation. |
| `context:includesEvidence` | Object | `context:ContextPackage` → `core:KnowledgeObject`/`test:VerificationEvidence` | Included evidence. |
| `context:excludes` | Object | `context:ContextPackage`/`context:ContextSelection` → `core:KnowledgeObject` | Explicit exclusion. |
| `context:requires` | Object | `context:ContextRequirement`/`context:ContextPackage` → `core:KnowledgeObject`/`core:Capability` | Context requirement. |
| `context:satisfies` | Object | `context:ContextPackage` → `context:ContextRequirement` | Satisfied requirement. |
| `context:invalidatedBy` | Object | `context:ContextPackage`/`context:ContextSnapshot` → `context:ContextInvalidation`/`core:Version` | Invalidation trigger. |
| `context:refreshedBy` | Object | `context:ContextPackage` → `context:ContextRefresh` | Refresh. |
| `context:supersedes` | Object | `context:ContextPackage`/`context:ContextSnapshot` → `context:ContextPackage`/`context:ContextSnapshot` | Supersession. |
| `context:partitionedInto` | Object | `context:ContextSource`/`context:RecursiveInvestigation` → `context:ContextPartition` | Partition. |
| `context:investigates` | Object | `context:RecursiveInvestigation` → `context:Subquestion`/`knowledge:OpenQuestion` | Investigated question. |
| `context:answers` | Object | `context:InvestigationResult` → `context:Subquestion`/`knowledge:OpenQuestion` | Answered question. |
| `context:hasChildInvestigation` | Object | `context:RecursiveInvestigation` → `context:RecursiveInvestigation` | Child investigation. |
| `context:hasInvestigationNode` | Object | `context:RecursiveInvestigation` → `context:InvestigationNode` | Node. |
| `context:hasResult` | Object | `context:RecursiveInvestigation`/`context:InvestigationNode` → `context:InvestigationResult` | Result. |
| `context:hasEvidenceBundle` | Object | `context:RecursiveInvestigation`/`context:ContextPackage` → `context:EvidenceBundle` | Evidence bundle. |
| `context:hasSufficiencyAssessment` | Object | `context:ContextPackage` → `context:ContextSufficiencyAssessment` | Sufficiency. |
| `context:hasFragment` | Object | `context:ContextPackage`/`context:ContextSelection` → `context:ContextFragment` | Fragment. |
| `context:fragmentOf` | Object | `context:ContextFragment` → `source:Source`/`core:KnowledgeObject` | Origin fragment. |
| `context:inEnvironment` | Object | `context:ContextPackage`/`context:ContextAssembly` → `context:ContextEnvironment` | Environment. |
| `context:forRole` | Object | `context:ContextPackage` → `agent:Role`/`agent:RoleInstance` | Target role. |
| `context:forArtifact` | Object | `context:ContextPackage` → `core:KnowledgeObject` | Target artifact. |
| `context:hasTranscript` | Object | `context:ContextPackage`/`agent:RoleInstance` → `context:Transcript` | Transcript. |
| `context:hasMessage` | Object | `context:Transcript` → `context:TranscriptMessage` | Message. |
| `context:hasMutation` | Object | `context:Transcript` → `context:TranscriptMutation` | Mutation. |
| `context:hasCheckpoint` | Object | `context:Transcript`/`context:TranscriptMutation` → `context:TranscriptCheckpoint` | Checkpoint. |
| `context:taskId` | Datatype | `context:ContextPackage` → `xsd:string` | Task identifier. |
| `context:targetRole` | Object | `context:ContextPackage` → `agent:Role` | Target role. |
| `context:targetArtifact` | Object | `context:ContextPackage` → `core:KnowledgeObject` | Target artifact. |
| `context:tokenBudget` | Datatype | `context:ContextPackage`/`context:ContextBudget` → `xsd:integer` | Token budget. |
| `context:sourceVersions` | Object | `context:ContextPackage` → `core:Version` | Pinned source versions. |
| `context:mandatoryCoverage` | Datatype | `context:ContextPackage` → `xsd:decimal` | Required coverage. |
| `context:evidenceCoverage` | Datatype | `context:ContextPackage` → `xsd:decimal` | Evidence coverage. |
| `context:conflictCount` | Datatype | `context:ContextPackage` → `xsd:integer` | Detected conflicts. |
| `context:staleness` | Datatype | `context:ContextPackage` → `xsd:duration`/`xsd:decimal` | Staleness. |
| `context:sufficiencyScore` | Datatype | `context:ContextPackage`/`context:ContextSufficiencyAssessment` → `xsd:decimal` | Sufficiency score. |
| `context:createdAt` | Datatype | `context:ContextPackage` → `xsd:dateTime` | Creation time. |
| `context:expiresAt` | Datatype | `context:ContextPackage` → `xsd:dateTime` | Expiry time. |
| `context:recursionDepth` | Datatype | `context:RecursiveInvestigation` → `xsd:integer` | Current depth. |
| `context:budgetAllocation` | Datatype | `context:RecursiveInvestigation` → `xsd:integer` | Allocated budget. |
| `context:terminationCondition` | Datatype | `context:RecursiveInvestigation` → `rdf:langString` | Stop condition. |
| `context:mergeOperation` | Datatype | `context:RecursiveInvestigation` → `rdf:langString` | How child results merge. |
| `context:unresolvedQuestion` | Object | `context:RecursiveInvestigation`/`context:InvestigationResult` → `context:Subquestion` | Unresolved question. |

### 37.3 Experiment result

```text
ContextPackage
  context:forRole crm:ContactViewRole ;
  context:taskId "crm-contact-view-001" ;
  context:tokenBudget 8000 ;
  context:derivedFrom crm:ContactCollection, crm:ContactRequirement ;
  context:includesEvidence crm:ContactAccessTestRun ;
  context:sufficiencyScore 0.92 .
```

A recursive investigation records parent investigation, child questions, source partitions, recursion depth, budget, results, evidence, unresolved questions, merge operation, and termination condition. The system must detect when a recursive call repeats an investigation already done.

### 37.4 Transcript operations

`context:Inspect`, `context:Insert`, `context:Remove`, `context:Replace`, `context:Compact`, `context:Checkpoint`, `context:Restore`, `context:Reorder`, `context:Externalize`, `context:Summarize`, `context:Rehydrate` (individuals of a transcript operation vocabulary). Every destructive transcript mutation has a checkpoint and an integrity check.

---



## Context expansion

### Additional classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `context:ContextRetrievalTrace` | `core:KnowledgeObject` | Trace of how context items were retrieved and selected. |
| `context:TokenAccountingRecord` | `core:KnowledgeObject` | Token usage for a context assembly or agent run. |
| `context:RetrievalStep` | `core:KnowledgeObject` | One retrieval or filtering step. |
| `context:ContextPolicy` | `core:Constraint` | Rule for context inclusion, exclusion, and expiry. |

### Additional properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `context:hasRetrievalTrace` | Object | `context:ContextPackage`/`agent:RoleInstance` → `context:ContextRetrievalTrace` | Retrieval trace. |
| `context:hasRetrievalStep` | Object | `context:ContextRetrievalTrace` → `context:RetrievalStep` | Retrieval step. |
| `context:retrievedFragment` | Object | `context:RetrievalStep` → `context:ContextFragment`/`core:KnowledgeObject` | Retrieved item. |
| `context:retrievalQuery` | Datatype | `context:RetrievalStep` → `xsd:string` | Query text or query resource. |
| `context:retrievalScore` | Datatype | `context:RetrievalStep` → `xsd:decimal` | Relevance score. |
| `context:selected` | Datatype | `context:RetrievalStep` → `xsd:boolean` | Selection result. |
| `context:hasTokenAccounting` | Object | `context:ContextPackage`/`agent:RoleInstance`/`ai:InferenceRun` → `context:TokenAccountingRecord` | Token accounting. |
| `context:tokenCount` | Datatype | `context:TokenAccountingRecord` → `xsd:integer` | Total tokens. |
| `context:inputTokenCount` | Datatype | `context:TokenAccountingRecord` → `xsd:integer` | Input tokens. |
| `context:outputTokenCount` | Datatype | `context:TokenAccountingRecord` → `xsd:integer` | Output tokens. |
| `context:contextCost` | Datatype | `context:TokenAccountingRecord` → `xsd:decimal` | Cost value. |
| `context:governedByContextPolicy` | Object | `context:ContextPackage` → `context:ContextPolicy` | Governing policy. |
