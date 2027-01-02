# LLM prompts, provenance, tools, DSPy, and search association (`llm:`)

**Purpose:** Add LLM-specific terms on top of PROV-O for prompt structures, content-addressed exchange content, generation runs, structured extraction, DSPy flows, and ontology-search schema association.

## Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `llm:GenerationRun` | `prov:Activity` | One LLM call or model-backed step. |
| `llm:PromptInput` | `prov:Entity` | Canonical prompt input sent to a model call. |
| `llm:TextOutput` | `prov:Entity` | Raw text or Markdown output of a generation run. |
| `llm:StructuredOutputResult` | `prov:Entity` | Validated structured output of an extraction run. |
| `llm:DesignAnalysisPacket` | `prov:Entity` | Markdown snapshot of a design analysis scope. |
| `llm:RequirementInput` | `prov:Entity` | One verbatim natural-language requirement statement. |
| `llm:Scope` | `core:KnowledgeObject` | Scope descriptor used by project JSON for a requirement input or plan. |
| `llm:Message` | `prov:Entity` | One immutable message entry. |
| `llm:MessageArray` | `prov:Entity` | Ordered conversation or prompt sequence. |
| `llm:ToolSpec` | `prov:Entity` | Immutable tool definition supplied to a model. |
| `llm:ToolCall` | `prov:Entity` | Immutable model request to call a tool. |
| `llm:ToolResult` | `prov:Entity` | Immutable tool result content. |
| `llm:ToolInvocation` | `prov:Activity` | Run-specific execution of a tool call. |
| `llm:JSONSchema` | `prov:Entity` | Canonical JSON Schema document. |
| `llm:StructuredOutputSchema` | `prov:Entity` | Agno output schema identified by name, version, and JSON Schema. |
| `llm:Flow` | `core:Specification` | Reusable flow definition. |
| `llm:DSPyFlow` | `llm:Flow` | DSPy program or flow. |
| `llm:FlowStep` | `core:KnowledgeObject` | Step in a flow. |
| `llm:DSPyModule` | `llm:FlowStep` | DSPy module invocation such as Predict, ChainOfThought, ReAct, or ProgramOfThought. |
| `llm:Signature` | `core:Specification` | Typed input and output contract with instructions. |
| `llm:SignatureField` | `core:KnowledgeObject` | One typed input or output field of a signature. |
| `llm:Binding` | `core:KnowledgeObject` | Input or output binding between flow steps. |
| `llm:Optimizer` | `core:Specification` | DSPy optimizer strategy, configuration, metric, and search settings. |
| `llm:OptimizationRun` | `evolution:OptimizationExperiment` | One DSPy optimization execution. |
| `llm:CandidateFlow` | `evolution:CandidateVersion` | Candidate flow or prompt configuration evaluated by an optimization run. |
| `llm:OptimizationTrial` | `core:KnowledgeObject` | Trial record linking a run to a candidate, evaluation, trace, and score. |
| `llm:Trajectory` | `core:KnowledgeObject` | Ordered record of model steps and rewards. |
| `llm:CompiledFlow` | `core:Artifact` | Optimized flow produced by an optimization run. |
| `llm:Demonstration` | `core:KnowledgeObject` | Few-shot example selected into a compiled prompt. |
| `llm:SchemaAssociationRun` | `prov:Activity` | One search-mode decoding and schema association run. |

## Individuals

| Individual | Description |
| --- | --- |
| `llm:SystemRole` | System message role. |
| `llm:UserRole` | User message role. |
| `llm:AssistantRole` | Assistant message role. |
| `llm:ToolRole` | Tool message role. |

## Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `llm:inputText` | Datatype | `llm:RequirementInput` → `rdf:langString` | Verbatim requirement statement. |
| `llm:inputLanguage` | Datatype | `llm:RequirementInput` → `xsd:string` | BCP 47 language tag of a requirement statement. |
| `llm:scopeKind` | Datatype | `llm:Scope` → `xsd:string` | Scope kind: project or part. |
| `llm:scopePath` | Datatype | `llm:RequirementInput`/`plan:Plan`/`llm:Scope` → `xsd:string` | Canonical project path for an audited scope. |
| `llm:scope` | Object | `llm:RequirementInput`/`plan:Plan` → `llm:Scope` | Scope descriptor stored by generic project JSON conversion. |
| `llm:appliesToProject` | Object | `llm:RequirementInput`/`plan:Plan` → `delivery:Project` | Whole-program scope target. |
| `llm:appliesToPart` | Object | `llm:RequirementInput`/`plan:Plan` → `core:KnowledgeObject` | Part scope target. |
| `llm:proposalStatus` | Datatype | `llm:RequirementInput`/`plan:Plan`/`core:KnowledgeObject` → `xsd:string` | Proposal status: received, proposed, accepted, or rejected. |
| `llm:confidence` | Datatype | `core:KnowledgeObject` → `xsd:decimal` | Model confidence from 0 to 1. |
| `llm:rationale` | Datatype | `core:KnowledgeObject` → `rdf:langString` | Why a candidate was proposed. |
| `llm:evidence` | Datatype | `core:KnowledgeObject` → `rdf:langString` | Quoted support or packet path for a candidate. |
| `llm:origin` | Datatype | `core:KnowledgeObject` → `xsd:string` | Origin of a candidate such as manual or llm. |
| `llm:usedPrompt` | Object | `llm:GenerationRun` → `llm:PromptInput` | Exact prompt input of a run. Subproperty of `prov:used`. |
| `llm:usedMessageArray` | Object | `llm:PromptInput`/`llm:GenerationRun` → `llm:MessageArray` | Ordered message sequence used by a prompt or run. |
| `llm:usedToolSpec` | Object | `llm:PromptInput` → `llm:ToolSpec` | Tool available to a prompt. |
| `llm:usedOutputSchema` | Object | `llm:PromptInput`/`llm:GenerationRun`/`llm:StructuredOutputResult` → `llm:StructuredOutputSchema` | Requested output schema. |
| `llm:producedOutput` | Object | `llm:GenerationRun` → `llm:TextOutput`/`llm:StructuredOutputResult` | Output produced by a run. Subproperty of `prov:generated`. |
| `llm:generatedOutputFor` | Object | `llm:TextOutput`/`llm:StructuredOutputResult` → `core:KnowledgeObject` | Design object or artifact that uses an output. |
| `llm:extractedFrom` | Object | `core:KnowledgeObject` → `llm:StructuredOutputResult` | Structured result that produced a candidate instance. |
| `llm:derivedFromAnalysis` | Object | `core:KnowledgeObject` → `llm:TextOutput` | Analysis text that described a candidate. |
| `llm:derivedFromRequirementInput` | Object | `requirement:Requirement` → `llm:RequirementInput` | Structured requirement derived from a raw statement. |
| `llm:hasDerivedRequirement` | Object | `llm:RequirementInput` → `requirement:Requirement` | Reverse link to a structured requirement derived from an input. |
| `llm:contentDigest` | Datatype | `prov:Entity` → `xsd:string` | Canonical SHA-256 digest of an entity or content node. |
| `llm:mediaType` | Datatype | `llm:TextOutput`/`llm:StructuredOutputResult` → `xsd:string` | Media type such as text/markdown, text/plain, or application/json. |
| `llm:usedModel` | Object | `llm:GenerationRun` → `ai:Model`/`ai:ModelVersion` | Model used by a generation run. |
| `llm:modelVersion` | Datatype | `llm:GenerationRun` → `xsd:string` | Recorded model version identifier. |
| `llm:finishReason` | Datatype | `llm:GenerationRun` → `xsd:string` | Stop reason of a model call. |
| `llm:providerRequestId` | Datatype | `llm:GenerationRun` → `xsd:string` | Provider correlation ID when available. |
| `llm:redacted` | Datatype | `llm:Message`/`llm:TextOutput`/`llm:StructuredOutputResult` → `xsd:boolean` | True when secret redaction changed stored text. |
| `llm:role` | Object | `llm:Message` → `skos:Concept` | Role individual of a message. |
| `llm:text` | Datatype | `llm:Message`/`llm:TextOutput`/`llm:DesignAnalysisPacket` → `rdf:langString` | Text content of a message, text output, or analysis packet. |
| `llm:contentPart` | Object | `llm:Message` → `core:KnowledgeObject` | Ordered content part for non-text message content. |
| `llm:contentPartType` | Datatype | `llm:Message` → `xsd:string` | Content part type such as text, image, or json. |
| `llm:toolCall` | Object | `llm:Message` → `llm:ToolCall` | Tool call referenced by an assistant message. |
| `llm:toolResult` | Object | `llm:Message` → `llm:ToolResult` | Tool result referenced by a tool message. |
| `llm:messageDigest` | Datatype | `llm:Message` → `xsd:string` | Digest used in message identity. |
| `llm:parentArray` | Object | `llm:MessageArray` → `llm:MessageArray` | Prior prefix state of a message array. |
| `llm:appendedMessages` | Object | `llm:MessageArray` → `rdf:List` | Ordered messages appended after the parent state. |
| `llm:messageCount` | Datatype | `llm:MessageArray` → `xsd:integer` | Number of messages in the full flattened array. |
| `llm:baseMessages` | Object | `llm:MessageArray` → `rdf:List` | Ordered initial messages of a root message array. |
| `llm:toolName` | Datatype | `llm:ToolSpec`/`llm:ToolCall`/`llm:Message` → `xsd:string` | Tool name. |
| `llm:toolDescription` | Datatype | `llm:ToolSpec` → `rdf:langString` | Tool description. |
| `llm:inputSchema` | Object | `llm:ToolSpec` → `llm:JSONSchema` | Tool argument schema. |
| `llm:outputSchema` | Object | `llm:ToolSpec` → `llm:JSONSchema` | Optional tool result schema. |
| `llm:callsTool` | Object | `llm:ToolCall` → `llm:ToolSpec` | Target tool of a tool call. |
| `llm:argumentsJson` | Datatype | `llm:ToolCall` → `xsd:string` | Canonical JSON arguments of a tool call. |
| `llm:resultOfCall` | Object | `llm:ToolResult` → `llm:ToolCall` | Correlated call of a tool result. |
| `llm:resultJson` | Datatype | `llm:ToolResult`/`llm:StructuredOutputResult` → `xsd:string` | Canonical JSON result or validated DTO. |
| `llm:isError` | Datatype | `llm:ToolResult` → `xsd:boolean` | Tool error flag. |
| `llm:invokesCall` | Object | `llm:ToolInvocation` → `llm:ToolCall` | Executed tool call. |
| `llm:producedToolResult` | Object | `llm:ToolInvocation` → `llm:ToolResult` | Result produced by a tool invocation. |
| `llm:providerCallId` | Datatype | `llm:ToolInvocation` → `xsd:string` | Provider correlation ID excluded from content identity. |
| `llm:schemaJson` | Datatype | `llm:JSONSchema` → `xsd:string` | Canonical JSON schema text. |
| `llm:schemaName` | Datatype | `llm:StructuredOutputSchema` → `xsd:string` | Pydantic model name. |
| `llm:schemaVersion` | Datatype | `llm:StructuredOutputSchema` → `xsd:string` | Schema version. |
| `llm:jsonSchema` | Object | `llm:StructuredOutputSchema` → `llm:JSONSchema` | Structural schema of an output schema. |
| `llm:validationStatus` | Datatype | `llm:StructuredOutputResult` → `xsd:string` | Validation status: valid or invalid. |
| `llm:usedSchema` | Object | `llm:StructuredOutputResult` → `llm:StructuredOutputSchema` | Schema used by a structured result. |
| `llm:representsRdfGraph` | Object | `llm:StructuredOutputResult` → `prov:NamedGraph` | Project or candidate graph produced by the converter. |
| `llm:fieldName` | Datatype | `llm:SignatureField` → `xsd:string` | Signature field name. |
| `llm:fieldType` | Datatype | `llm:SignatureField` → `xsd:string` | Declared signature field type. |
| `llm:fieldDescription` | Datatype | `llm:SignatureField` → `rdf:langString` | Signature field description. |
| `llm:fieldDirection` | Datatype | `llm:SignatureField` → `xsd:string` | Signature field direction: input or output. |
| `llm:fieldOrder` | Datatype | `llm:SignatureField` → `xsd:integer` | Signature field order. |
| `llm:hasSignature` | Object | `llm:DSPyModule`/`llm:Flow` → `llm:Signature` | Module signature. |
| `llm:hasInputField` | Object | `llm:Signature` → `llm:SignatureField` | Input field of a signature. |
| `llm:hasOutputField` | Object | `llm:Signature` → `llm:SignatureField` | Output field of a signature. |
| `llm:instructions` | Datatype | `llm:Signature`/`llm:DSPyModule` → `rdf:langString` | Natural-language instruction text. |
| `llm:moduleType` | Datatype | `llm:DSPyModule` → `xsd:string` | DSPy module class or custom module kind. |
| `llm:hasStep` | Object | `llm:Flow` → `rdf:List` | Ordered flow steps. |
| `llm:hasBinding` | Object | `llm:FlowStep` → `llm:Binding` | Input or output binding of a flow step. |
| `llm:sourceField` | Datatype | `llm:Binding` → `xsd:string` | Source field name of a binding. |
| `llm:targetField` | Datatype | `llm:Binding` → `xsd:string` | Target field name of a binding. |
| `llm:fromStep` | Object | `llm:Binding` → `llm:FlowStep` | Source step of a dataflow binding. |
| `llm:toStep` | Object | `llm:Binding` → `llm:FlowStep` | Target step of a dataflow binding. |
| `llm:subFlow` | Object | `llm:DSPyModule` → `llm:Flow` | Nested flow of a DSPy module. |
| `llm:usesTool` | Object | `llm:DSPyModule` → `llm:ToolSpec` | Tool available to a DSPy module. |
| `llm:implementationRef` | Datatype | `llm:DSPyFlow`/`llm:DSPyModule` → `xsd:string` | Optional import path or artifact reference for execution. |
| `llm:optimizerStrategy` | Datatype | `llm:Optimizer` → `xsd:string` | Optimizer strategy such as BootstrapFewShot, MIPROv2, GEPA, or COPRO. |
| `llm:optimizes` | Object | `llm:OptimizationRun` → `llm:DSPyFlow` | Base flow optimized by a run. |
| `llm:usesOptimizer` | Object | `llm:OptimizationRun` → `llm:Optimizer` | Optimizer configuration of a run. |
| `llm:usesDataset` | Object | `llm:OptimizationRun` → `evolution:EvaluationDataset` | Training or evaluation dataset of a run. |
| `llm:usesMetric` | Object | `llm:OptimizationRun` → `evolution:FitnessMetric` | Metric used by a run. |
| `llm:hasCandidate` | Object | `llm:OptimizationRun` → `llm:CandidateFlow` | Candidate flow produced by a run. |
| `llm:hasTrial` | Object | `llm:OptimizationRun` → `llm:OptimizationTrial` | Optimization trial of a run. |
| `llm:hasTrajectory` | Object | `llm:OptimizationRun` → `llm:Trajectory` | Trajectory of an optimization run. |
| `llm:compiledFrom` | Object | `llm:CompiledFlow` → `llm:DSPyFlow` | Base flow of a compiled flow. |
| `llm:optimizedBy` | Object | `llm:CompiledFlow` → `llm:OptimizationRun` | Optimization run that produced a compiled flow. |
| `llm:hasDemonstration` | Object | `llm:CompiledFlow`/`llm:DSPyFlow` → `llm:Demonstration` | Selected demonstrations of a compiled prompt or flow. |
| `llm:promptInput` | Object | `llm:CompiledFlow`/`llm:OptimizationTrial` → `llm:PromptInput` | Canonical prompt input used at evaluation. |
| `llm:ontologyIndex` | Object | `llm:SchemaAssociationRun` → `search:SearchIndex` | Search index used by an association run. |
| `llm:associationMode` | Datatype | `llm:SchemaAssociationRun` → `xsd:string` | Association mode: structured-output, ontology-search, or direct-reference. |
| `llm:sectionFilter` | Datatype | `llm:SchemaAssociationRun` → `xsd:string` | One field=value section filter used by a query. |
| `llm:matchedTerm` | Object | `core:KnowledgeObject` → `rdfs:Resource` | Matched ontology or schema term of a proposed candidate. |
| `llm:associationScore` | Datatype | `core:KnowledgeObject` → `xsd:decimal` | Fused search score for the matched term. |
| `llm:associationRank` | Datatype | `core:KnowledgeObject` → `xsd:integer` | Rank of the matched term in the query result. |
| `llm:matchStatus` | Datatype | `core:KnowledgeObject` → `xsd:string` | Match status: matched, ambiguous, or unmatched. |
| `llm:ontologyDigest` | Datatype | `llm:SchemaAssociationRun`/`search:SearchIndex` → `xsd:string` | Digest of the ontology graph used to build an index or run association. |
| `llm:embeddingModel` | Datatype | `llm:SchemaAssociationRun`/`search:SearchIndex` → `xsd:string` | Embedding model identity. |
| `llm:embeddingModelRevision` | Datatype | `llm:SchemaAssociationRun`/`search:SearchIndex` → `xsd:string` | Pinned embedding model revision. |
| `llm:embeddingDimension` | Datatype | `llm:SchemaAssociationRun`/`search:SearchIndex` → `xsd:integer` | Embedding vector size. |
| `llm:fusionMethod` | Datatype | `llm:SchemaAssociationRun` → `xsd:string` | Fusion method such as rrf or weighted-sum with parameters. |
| `llm:filterField` | Datatype | `search:SearchIndex` → `xsd:string` | Indexed section attribute that accepts optional query filtering. |
| `llm:indexedTermCount` | Datatype | `search:SearchIndex` → `xsd:integer` | Number of indexed RDF terms and sections. |
| `llm:palette` | Datatype | `design:Theme` → `xsd:string` | Proposed color palette of a theme candidate. |
| `llm:typography` | Datatype | `design:Theme` → `xsd:string` | Proposed typography settings of a theme candidate. |
| `llm:spacing` | Datatype | `design:Theme` → `xsd:string` | Proposed spacing settings of a theme candidate. |
| `llm:density` | Datatype | `design:Theme` → `xsd:string` | Proposed density setting of a theme candidate. |
| `llm:motion` | Datatype | `design:Theme` → `xsd:string` | Proposed motion settings of a theme candidate. |
| `llm:softwareType` | Datatype | `technology:Platform` → `xsd:string` | Candidate software platform type such as runtime, framework, library, operating system, database, protocol, platform, or toolchain. |
| `llm:softwareRole` | Datatype | `technology:Platform` → `xsd:string` | Role of a software platform candidate. |
| `llm:hardwareType` | Datatype | `hardware:SystemSpecification` → `xsd:string` | Candidate hardware type such as system, CPU, memory, storage, GPU, network, or other. |
| `llm:quantity` | Datatype | `hardware:SystemSpecification` → `xsd:integer` | Quantity of a hardware platform candidate. |
| `llm:specifications` | Datatype | `hardware:SystemSpecification` → `xsd:string` | Specifications of a hardware platform candidate. |
