# Design Specification Generator — LLM, Provenance, and Plan Extensions

**Status:** Proposed extension to `design/spec_generator_overview.md`  
**Scope:** Natural-language requirement input, LLM generation with PROV-O provenance, RDF prompt and tool exchange models, DSPy flow and optimization representation, generalized plans with Markdown round-trip, LLM-assisted design analysis with RDF extraction, and Laurus ontology hybrid search with schema association  
**Companion documents:** `design/spec_generator_overview.md`, `design/spec_generator_plan.md`, `design/templating_system_overview.md`, `design/templating_system_plan.md`

## 1. Purpose

The current program turns RDF project data into a deterministic Markdown design specification. Data enters through JSON, is stored as RDF, and is rendered through RDF templates.

This document extends the program so that it can also:

1. Accept requirements as natural-language statements for the whole program or for any part of it.
2. Generate text with an LLM and keep a durable provenance chain from that text back to the exact prompt input.
3. Record prompts, messages, tools, structured outputs, DSPy flows, and DSPy optimization runs as RDF, and reuse content nodes when messages or message prefixes repeat.
4. Represent plans with a portable RDF/OWL planning model compatible with PDDL, Web-PDDL, ANML, and HDDL, use Unified Planning as the solver-independent Python abstraction, generate delivery plans as Markdown with an LLM, decode plan Markdown back to RDF, and render plans inside the design specification.
5. Analyze all or part of the design schema as Markdown, ask an LLM to enumerate proposed requirements, design elements, layouts, themes, and software or hardware platform elements, extract those proposals as RDF instances, and template them into the design specification.
6. Build a Laurus hybrid-search index of the full ontology, filter queries by optional section attributes, embed descriptions with a standard local model, and use search as an additional mode to decode free-form LLM planning data and associate it with RDF schemas.

The generator remains deterministic. LLM calls happen during input, analysis, generation, and extraction operations. Search index builds and schema association use Laurus and the fixed embedding model only when requested. The normal `build` operation reads stored RDF and stored provenance metadata only. It never calls an LLM, opens a search index, or runs an embedding model.

## 2. Design goals and boundaries

- **Agno is the only Python LLM interface.** All direct model calls use `agno.agent.Agent`. Do not add another LLM client library or call a model provider SDK directly. Agno is an optional dependency; the core CLI and deterministic build must work without it.
- **`output_schema=` is for structured RDF extraction only.** When the program needs typed RDF instance data through a pre-structured DTO, pass a Pydantic model with Agno `output_schema=`. Do not pass `output_schema=` when generating text or Markdown. Markdown plan generation, prose analysis, and Markdown design text are plain text calls. The Laurus search association mode in Section 10 reads plain text output and does not use `output_schema=`.
- **The LLM does not write Turtle or mutate RDF directly.** For extraction, the LLM returns data that matches a Pydantic schema. A deterministic converter validates that data and turns it into RDF instances. Every write uses the normal project validation and atomic save path.
- **PROV-O is the provenance base.** Generated text, structured results, messages, prompts, runs, and extracted instances link with standard PROV-O terms. A small internal `llm:` vocabulary adds concepts that PROV-O does not model, such as message arrays, tool calls, DSPy flows, and structured output schemas.
- **Content reuse is explicit.** Immutable messages, tool specs, tool calls, tool results, schemas, and message arrays use content-addressed nodes. Duplicate entries and shared conversation prefixes reuse the same nodes.
- **Natural-language input is preserved.** Raw requirement text is stored verbatim. Conversion to structured requirements never destroys the original statement.
- **Scope is explicit and validated.** An input or LLM analysis can target the whole program or one existing part. The operation must resolve and record the target before it writes data.
- **Candidate output is marked.** LLM-produced design data starts as a proposal. It is stored as normal typed RDF with proposal metadata and provenance. Existing accepted design data is not overwritten without an explicit promotion step.
- **Build determinism is unchanged.** Rendered provenance uses stored resource IDs, model names, and content digests. No current time, random ID, or unordered graph iteration is added to generated Markdown.
- **Planning is portable and solver-independent.** The portable RDF/OWL planning model is the source of truth. PDDL, Web-PDDL, ANML, and HDDL are import and export formats. Unified Planning models problems, compiles them, validates plans, and solves problems through operation modes. Feature loss is never silent; an export or solve that needs an unsupported feature fails with a diagnostic.
- **Ontology search is optional and derived.** Laurus builds a derived hybrid-search index of the full ontology. The RDF store remains the source of truth. The search mode decodes free-form LLM output into proposed RDF associations with provenance. It does not replace pre-structured `output_schema=` extraction, and it never promotes candidates automatically.
- **Core dependencies stay small.** `rdflib` remains the core runtime dependency. Add an optional `llm` extra for Agno. Add an optional `dspy` extra for DSPy execution and import. DSPy representation in RDF does not require the DSPy package. Add an optional `planning` extra for `unified-planning`. Planning engines are installed separately. Add an optional `search` extra for the `laurus` Python package. The portable RDF schema, delivery-plan Markdown, structured extraction, and deterministic build do not require Unified Planning or Laurus.

## 3. Capability overview

| Capability | Input | RDF additions | Main output |
| --- | --- | --- | --- |
| Natural-language requirements | Text and a project or part scope | `llm:RequirementInput`, scope link, provenance link | Requirement input record and optional structured requirements |
| LLM text generation | Prompt message array, optional tools | `llm:GenerationRun`, `llm:PromptInput`, `llm:TextOutput` | Text or Markdown with provenance |
| Structured extraction | Prompt input and Pydantic schema | `llm:StructuredOutputSchema`, `llm:StructuredOutputResult` | Validated DTO and typed RDF instances |
| Prompt and tool model | Messages, tool specs, tool calls and results | `llm:Message`, `llm:MessageArray`, `llm:ToolSpec`, `llm:ToolCall`, `llm:ToolResult` | Reusable prompt graph |
| DSPy flows and optimization | DSPy signatures, modules, datasets, metrics, optimizer settings | `llm:DSPyFlow`, `llm:Signature`, `llm:OptimizationRun`, `llm:CompiledFlow` | Flow model, compiled artifact, and trace |
| Planning and plans | Portable planning model, PDDL/Web-PDDL/ANML/HDDL files, or Markdown plan | Portable `plan:` model, `plan:Plan`, delivery nodes, `plan:PlanningRun`, `plan:PlanResult` | Portable planning RDF, format import/export, solved plans, delivery-plan RDF, and templated Markdown |
| Design analysis | Markdown packet for all or part of the project | `llm:DesignAnalysisPacket`, analysis run, candidate instances | Analysis Markdown and proposed RDF instances |
| Ontology search and association | Ontology RDF, section metadata, and free-form LLM output | `search:SearchIndex`, `llm:SchemaAssociationRun`, `llm:matchedTerm`, `llm:associationMode`, query and result links | Laurus hybrid-indexed ontology, filtered search results, and proposed RDF associations |

## 4. Natural-language requirement input

### 4.1 Requirement input record

A natural-language requirement statement is a first-class project input. It is not forced into a title, priority, and acceptance-criteria shape before it is stored.

Add a top-level project section named `requirementInputs`. Each item has this JSON shape:

```json
{
  "id": "01mb9a55zqg6qdqw5evcamx79e",
  "title": "Quick task entry",
  "text": "A user must be able to enter a task in one line and press Enter to save it.",
  "language": "en",
  "scope": {
    "kind": "part",
    "target": "modules/01mb9a55zqg6qdqw5evcamx79e"
  },
  "status": "received"
}
```

| Field | Rule |
| --- | --- |
| `id` | Lowercase ULID. The CLI assigns it at ingress when it is absent. |
| `title` | Optional short label. |
| `text` | Required natural-language text. Store it verbatim. Do not trim inner text or rewrite it. |
| `language` | Optional BCP 47 language tag. Default is `en` when omitted. |
| `scope.kind` | `project` for the whole program, or `part` for one existing part. |
| `scope.target` | Omitted for `project`. For `part`, a valid project path or project instance ID, such as `modules/<ulid>`, `elements/<ulid>/children/<ulid>`, or `architecture/components/<id>`. |
| `status` | `received`, `analyzed`, `accepted`, or `rejected`. New input starts as `received`. |

The RDF representation uses `llm:RequirementInput`, `core:label`, `core:description` (or `llm:inputText`) for the verbatim text, `llm:inputLanguage`, `llm:proposalStatus` for status, and one of these scope links:

- `llm:appliesToProject` points to the project resource for whole-program input.
- `llm:appliesToPart` points to the target RDF resource for part-scoped input.
- `llm:scopePath` stores the canonical project path as an audit value.

The input scope does not restrict later promotion by itself. A structured requirement derived from a scoped input starts with `requirement:appliesTo` set to the same target. A user can change that target later with an explicit edit.

### 4.2 Input command

Add a convenience command for text entry. The normal `add` command also works after the schema section exists.

```bash
se-design require --project . \
  --scope project \
  --title "Quick task entry" \
  --text "A user must be able to enter a task in one line and press Enter to save it."

se-design require --project . \
  --scope modules/01mb9a55zqg6qdqw5evcamx79e \
  --file notes/billing-requirements.txt
```

`--file` accepts UTF-8 text. By default, the whole file is one statement. With `--split paragraphs`, each non-empty paragraph or bullet becomes one requirement input. Each created item gets its own ULID.

The intake operation is a provenance activity. It records the input author or session when available, the source file name when a file is used, the scope, and the input text digest. The raw text is never replaced when a structured requirement is created from it.

### 4.3 Promotion to structured requirements

A requirement input can become one or more `requirement:Requirement` resources in `requirements`:

- A user can create a structured requirement with `se-design add requirements --json ...` and manually copy or rewrite the text.
- An LLM analysis can propose a structured requirement from an input, using the extraction flow in Section 9.
- The derived requirement links to the input with `prov:wasDerivedFrom` and `llm:derivedFromRequirementInput`. The input links to the derived requirement with `llm:hasDerivedRequirement`.
- Promotion records `llm:proposalStatus "proposed"` until a reviewer changes it to `accepted`.

The raw `requirementInputs` entry remains in the project. The default template can render a "Requirement Inputs" section and trace each accepted structured requirement back to its source statement.

## 5. LLM interface with Agno

### 5.1 Adapter boundary

Add an internal adapter module, for example `se_design/llm/agno_adapter.py`. Other program modules call this adapter, not Agno directly. The adapter owns:

- Agent construction and model configuration.
- Conversion between internal message structures and Agno run input.
- Capture of system, user, assistant, and tool messages.
- Capture of tool specs, tool calls, tool results, token usage, and finish reason.
- Redaction of configured secret patterns before content is saved.
- Creation of provenance records around each call.

The adapter exposes two main operations:

| Operation | Agno call | Use |
| --- | --- | --- |
| `generate_text` | `Agent(...).run(messages, ...)` with no `output_schema=` argument | Markdown plans, prose design analysis, requirement interpretation, and repair text |
| `extract_structured` | `Agent(...).run(messages, output_schema=PydanticModel, ...)`, or the same `output_schema=` at Agent construction | RDF instance extraction and other typed data extraction |

The rule is strict:

- Do not pass `output_schema=` to any text or Markdown generation call.
- Do pass `output_schema=` to every Agno call that returns a structured extraction DTO for RDF instances.
- Do not ask the model to return raw Turtle, raw JSON-LD, or RDF patches unless a text explanation explicitly asks for them. The structured extraction call returns a validated Pydantic object. The converter writes RDF. The separate search association mode in Section 10 reads plain text output and does not use `output_schema=`.

Model selection can use an Agno model name or configured model object. Store the provider, model identifier, model version when known, sampling parameters, and token usage in the run record. Keep API keys in environment variables or the host credential store. Never store keys in project RDF, generated Markdown, or prompt logs.

### 5.2 Agno tools

When a call supplies tools, the adapter passes the tool definitions through Agno's tool interface and records their canonical `llm:ToolSpec` resources in the prompt input. When Agno reports tool calls and results, the adapter records `llm:ToolCall`, `llm:ToolResult`, and tool-role messages. The tool execution itself stays in the host process. The RDF records the specification, arguments, result content, errors, and links to the run.

### 5.3 Failure behavior

- If Agno or the selected model is unavailable, the command returns exit code 2 with a clear error. The project data stays unchanged.
- If a structured response fails Pydantic validation, record a failed `llm:GenerationRun` with the validation error summary and return exit code 2. Do not write partial candidate RDF.
- A retry is a new generation run with its own run ID and provenance. The failed run remains in the trace.
- Generation writes happen outside `build`. A failed generation must not change existing design documents.

## 6. Internal provenance schema on PROV-O

### 6.1 PROV-O backbone

Use PROV-O for the general provenance graph. The internal `llm:` vocabulary adds only LLM-specific terms.

| Concept | RDF class or property | Role |
| --- | --- | --- |
| Generation run | `llm:GenerationRun`, subclass of `prov:Activity` | One LLM call or one DSPy model step. |
| Requirement intake | Activity typed `provenance:EngineeringActivity` | Capture of raw requirement text. |
| Prompt input | `llm:PromptInput`, subclass of `prov:Entity` | Message array, tools, and output schema sent to the call. |
| Text output | `llm:TextOutput`, subclass of `prov:Entity` | Raw text or Markdown returned by a text call. |
| Structured output | `llm:StructuredOutputResult`, subclass of `prov:Entity` | Validated structured data returned by an extraction call. |
| Analysis packet | `llm:DesignAnalysisPacket`, subclass of `prov:Entity` | Markdown snapshot of the schema or design scope used as input. |
| Agent | Existing `agent:Agent` or `prov:Agent` | Executing agent or host process. Model provider is linked through the model resource. |
| Run input | `prov:used` | Links a run to its prompt input and context snapshots. |
| Run output | `prov:wasGeneratedBy` on output, `prov:generated` on run | Links output to run. |
| Direct derivation | `prov:wasDerivedFrom` | Links output or extracted entity to prompt input, analysis output, or source snapshot. |
| Attribution | `prov:wasAttributedTo` | Links output to the responsible agent. |
| Timing | `prov:startedAtTime`, `prov:endedAtTime` | Stored on the run. These values are not rendered unless a template explicitly selects them. |
| Model and parameters | `llm:usedModel`, `llm:modelVersion`, `ai:usesSamplingParameters` | Model identity and settings. |
| Usage | `ai:hasTokenUsage`, `llm:finishReason`, `llm:providerRequestId` | Call metadata. |

The existing `provenance:ProvenanceRecord`, `core:generatedBy`, and `core:derivedFrom` terms stay valid. New `llm:` properties refine them where needed. Section 10.3 adds the search-index and schema-association terms.

### 6.2 Internal `llm:` terms for provenance

The internal namespace is `llm: <https://schema.example.org/se/llm#>`.

| Term | Kind | Domain → Range | Meaning |
| --- | --- | --- | --- |
| `llm:GenerationRun` | Class, `prov:Activity` | — | One model call or model-backed step. |
| `llm:PromptInput` | Class, `prov:Entity` | — | Canonical prompt input. |
| `llm:TextOutput` | Class, `prov:Entity` | — | Raw text or Markdown output. |
| `llm:StructuredOutputResult` | Class, `prov:Entity` | — | Validated structured output. |
| `llm:DesignAnalysisPacket` | Class, `prov:Entity` | — | Markdown input for design analysis. |
| `llm:RequirementInput` | Class, `prov:Entity` | — | One verbatim natural-language requirement statement. |
| `llm:inputText` | Datatype | `llm:RequirementInput` → `rdf:langString` | Verbatim requirement statement. |
| `llm:inputLanguage` | Datatype | `llm:RequirementInput` → `xsd:string` | BCP 47 language tag. |
| `llm:scopePath` | Datatype | `llm:RequirementInput`/`plan:Plan` → `xsd:string` | Canonical project path for an audited scope. |
| `llm:appliesToProject` | Object | `llm:RequirementInput`/`plan:Plan` → `delivery:Project` | Whole-program scope. |
| `llm:appliesToPart` | Object | `llm:RequirementInput`/`plan:Plan` → `core:KnowledgeObject` | Part scope target. |
| `llm:proposalStatus` | Datatype | `llm:RequirementInput`, generated design resources → `xsd:string` | `received`, `proposed`, `accepted`, or `rejected`. |
| `llm:confidence` | Datatype | Generated design resources → `xsd:decimal` | Model confidence from 0 to 1. |
| `llm:rationale` | Datatype | Generated design resources → `rdf:langString` | Why the candidate was proposed. |
| `llm:evidence` | Datatype | Generated design resources → `rdf:langString` | Quoted support or packet path. |
| `llm:usedPrompt` | Object | `llm:GenerationRun` → `llm:PromptInput` | Exact prompt input; subproperty of `prov:used`. |
| `llm:usedMessageArray` | Object | `llm:PromptInput`/`llm:GenerationRun` → `llm:MessageArray` | Ordered message sequence. |
| `llm:usedToolSpec` | Object | `llm:PromptInput` → `llm:ToolSpec` | Available tool. |
| `llm:usedOutputSchema` | Object | `llm:PromptInput`/`llm:GenerationRun`/`llm:StructuredOutputResult` → `llm:StructuredOutputSchema` | Requested output schema. |
| `llm:producedOutput` | Object | `llm:GenerationRun` → `llm:TextOutput`/`llm:StructuredOutputResult` | Output of the run; subproperty of `prov:generated`. |
| `llm:generatedOutputFor` | Object | `llm:TextOutput`/`llm:StructuredOutputResult` → `core:KnowledgeObject` | Design object or artifact that uses this output. |
| `llm:extractedFrom` | Object | Candidate RDF resource → `llm:StructuredOutputResult` | Structured result that produced the instance. |
| `llm:derivedFromAnalysis` | Object | Candidate RDF resource → `llm:TextOutput` | Analysis text that described the candidate. |
| `llm:derivedFromRequirementInput` | Object | `requirement:Requirement` → `llm:RequirementInput` | Structured requirement derived from raw statement. |
| `llm:hasDerivedRequirement` | Object | `llm:RequirementInput` → `requirement:Requirement` | Reverse link. |
| `llm:contentDigest` | Datatype | Entities and content nodes → `xsd:string` | Canonical SHA-256 digest. |
| `llm:mediaType` | Datatype | Outputs → `xsd:string` | `text/markdown`, `text/plain`, or `application/json`. |
| `llm:modelVersion` | Datatype | `llm:GenerationRun` → `xsd:string` | Recorded model version identifier. |
| `llm:finishReason` | Datatype | `llm:GenerationRun` → `xsd:string` | Stop reason. |
| `llm:providerRequestId` | Datatype | `llm:GenerationRun` → `xsd:string` | Provider correlation ID when available. |
| `llm:redacted` | Datatype | Message or output → `xsd:boolean` | True when secret redaction changed stored text. |

### 6.3 Generation and extraction chain

A text generation call creates this chain:

```text
PromptInput --prov:used by--> GenerationRun --prov:generated--> TextOutput
TextOutput --prov:wasDerivedFrom--> PromptInput
GenerationRun --prov:wasAssociatedWith--> Agent
GenerationRun --llm:usedModel--> Model / ModelVersion
Design resource --prov:wasDerivedFrom--> TextOutput
Design resource --prov:wasGeneratedBy--> GenerationRun
```

An extraction call creates this chain:

```text
AnalysisPacket --prov:used by--> AnalysisRun --prov:generated--> AnalysisTextOutput
AnalysisTextOutput --prov:wasDerivedFrom--> AnalysisPacket
PromptInput (contains AnalysisTextOutput) --prov:used by--> ExtractionRun
ExtractionRun --prov:generated--> StructuredOutputResult
StructuredOutputResult --prov:wasDerivedFrom--> PromptInput, AnalysisTextOutput
Candidate RDF instance --prov:wasGeneratedBy--> ExtractionRun
Candidate RDF instance --prov:wasDerivedFrom--> StructuredOutputResult, AnalysisTextOutput
Candidate RDF instance --llm:extractedFrom--> StructuredOutputResult
```

The prompt input includes the exact ordered message array, the tool specs, and the output schema when present. The generated text or extracted instance therefore links back to the full prompt structure, not only to a model name or a free-text prompt label.

### 6.4 Provenance storage and rendering

Store LLM provenance in a companion RDF file, `<project>/provenance.ttl`, with named graphs for prompt structures, runs, outputs, and extracted candidates. Link from project data instances to provenance resources by IRI. The project RDF remains the source for design content. The provenance file is the source for the full trace.

The default template can render a compact "Generated by" block on generated resources:

```markdown
- **Origin:** LLM proposal
- **Generation run:** 01mb9a55zqg6qdqw5evcamx79e
- **Prompt input digest:** sha256:...
- **Output digest:** sha256:...
- **Model:** provider/model-version
```

These values come from stored RDF. The build does not read current time or regenerate hashes for new content. A full provenance appendix or separate provenance export is optional. Rendered Markdown must not expose API keys, hidden reasoning, or unredacted sensitive values.

## 7. RDF model for prompts, messages, tools, and structured output

### 7.1 Resource identity and reuse

The internal `llm:` namespace represents immutable exchange content. Follow these identity rules:

- Mutable or project-owned records use lowercase ULIDs. This includes requirement inputs, plans, candidate design instances, generation runs, optimization runs, and compiled flows.
- Immutable content-addressed resources use a global URN: `urn:se-design:llm:<kind>:<sha256>`. Kinds include `message`, `array`, `tool`, `toolcall`, `toolresult`, `schema`, `output`, and `prompt`.
- The fingerprint is SHA-256 over canonical JSON in UTF-8: sorted object keys, no extra whitespace, one normalized line ending (`\n`), and stable arrays. The digest excludes provider request IDs, wall-clock time, transient token limits, and other fields that do not change the content.
- Two equal immutable resources have the same IRI. Turtle serialization writes the resource once even when many conversations, prompts, or runs reference it.
- A change to any semantic field creates a new resource and a new digest. Old resources are never overwritten.

This applies to messages, message arrays, tool specs, tool calls, tool results, schemas, text outputs, and structured output results. Project data instances keep their ULID rule.

### 7.2 Message roles and content

Classes and properties:

| Term | Kind | Meaning |
| --- | --- | --- |
| `llm:Message` | Class, `prov:Entity` | One immutable message entry. |
| `llm:MessageArray` | Class, `prov:Entity` | Ordered conversation or prompt sequence. |
| `llm:SystemRole`, `llm:UserRole`, `llm:AssistantRole`, `llm:ToolRole` | Individuals | Message roles. |
| `llm:role` | Object | Message → role individual. |
| `llm:text` | Datatype | Text content. |
| `llm:contentPart` | Object | Message → ordered content part list for non-text content. |
| `llm:contentPartType` | Datatype | Part type such as `text`, `image`, or `json`. |
| `llm:contentDigest` | Datatype | Digest for binary or large content parts. |
| `llm:toolCall` | Object | Assistant message → `llm:ToolCall`. |
| `llm:toolResult` | Object | Tool message → `llm:ToolResult`. |
| `llm:toolName` | Datatype | Name of the tool used by a tool message. |
| `llm:messageDigest` | Datatype | Digest used in the message identity. |

A message fingerprint includes the role, normalized text, ordered content part digests, and tool-call or tool-result references. Provider-specific message IDs and provider call IDs are non-identity metadata stored on the run or invocation, so the same logical system prompt or user message can be reused across runs.

### 7.3 Message arrays and prefix reuse

A prompt message array is an immutable `llm:MessageArray` state. It uses structural sharing so a growing conversation does not copy all earlier entries into a new list.

| Term | Kind | Domain → Range | Meaning |
| --- | --- | --- | --- |
| `llm:parentArray` | Object | `llm:MessageArray` → `llm:MessageArray` | Prior prefix state, when one exists. |
| `llm:appendedMessages` | Object | `llm:MessageArray` → ordered RDF list of `llm:Message` | Messages appended after the parent state. |
| `llm:messageCount` | Datatype | `llm:MessageArray` → `xsd:integer` | Number of messages in the full flattened array. |
| `llm:baseMessages` | Object | root `llm:MessageArray` → ordered RDF list of `llm:Message` | Initial messages for a root state. |

Rules:

- A root state has `llm:baseMessages` and no `llm:parentArray`.
- A later state has `llm:parentArray` and `llm:appendedMessages`.
- The full array is the flattened parent chain followed by the final appended list. The order is deterministic.
- The array IRI digest covers the parent array IRI and ordered appended message IRIs. Equal arrays reuse the same node.
- A new turn appends only new messages, such as one assistant tool call and one tool result. The prior state is reused. A fork with a different new message gets a new state that still reuses the shared prefix.
- A single repeated message, such as the same system prompt in many runs, always resolves to one `llm:Message` IRI.
- The store validates cycles, parent digests, appended-list order, and `messageCount`.

This gives two reuse levels: equal message entries share nodes, and equal conversation prefixes share array states.

### 7.4 Tool specifications, calls, invocations, and results

| Term | Kind | Domain → Range | Meaning |
| --- | --- | --- | --- |
| `llm:ToolSpec` | Class, `prov:Entity` | — | Immutable tool definition supplied to the model. |
| `llm:toolName` | Datatype | `llm:ToolSpec`, `llm:ToolCall` → `xsd:string` | Tool name. |
| `llm:toolDescription` | Datatype | `llm:ToolSpec` → `rdf:langString` | Tool description. |
| `llm:inputSchema` | Object | `llm:ToolSpec` → `llm:JSONSchema` | Tool argument schema. |
| `llm:outputSchema` | Object | `llm:ToolSpec` → `llm:JSONSchema` | Optional tool result schema. |
| `llm:ToolCall` | Class, `prov:Entity` | — | Immutable model request to call a tool. |
| `llm:callsTool` | Object | `llm:ToolCall` → `llm:ToolSpec` | Target tool. |
| `llm:argumentsJson` | Datatype | `llm:ToolCall` → `xsd:string` | Canonical JSON arguments. |
| `llm:ToolResult` | Class, `prov:Entity` | — | Immutable result content. |
| `llm:resultOfCall` | Object | `llm:ToolResult` → `llm:ToolCall` | Correlated call. |
| `llm:resultJson` | Datatype | `llm:ToolResult` → `xsd:string` | Canonical JSON result when structured. |
| `llm:isError` | Datatype | `llm:ToolResult` → `xsd:boolean` | Tool error flag. |
| `llm:ToolInvocation` | Class, `prov:Activity` | — | Run-specific execution of a tool call. |
| `llm:invokesCall` | Object | `llm:ToolInvocation` → `llm:ToolCall` | Executed call. |
| `llm:producedToolResult` | Object | `llm:ToolInvocation` → `llm:ToolResult` | Result produced. |
| `llm:providerCallId` | Datatype | `llm:ToolInvocation` → `xsd:string` | Provider correlation ID, excluded from content identity. |

The immutable call and result nodes can be shared by repeated prompt patterns. The run occurrence is separate when provider IDs, timing, or execution environment matter.

### 7.5 Structured output schema and result

| Term | Kind | Domain → Range | Meaning |
| --- | --- | --- | --- |
| `llm:JSONSchema` | Class, `prov:Entity` | — | Canonical JSON Schema document. |
| `llm:schemaJson` | Datatype | `llm:JSONSchema` → `xsd:string` | Canonical JSON schema text. |
| `llm:StructuredOutputSchema` | Class, `prov:Entity` | — | Agno output schema identified by name, version, and JSON Schema. |
| `llm:schemaName` | Datatype | `llm:StructuredOutputSchema` → `xsd:string` | Pydantic model name. |
| `llm:schemaVersion` | Datatype | `llm:StructuredOutputSchema` → `xsd:string` | Schema version. |
| `llm:jsonSchema` | Object | `llm:StructuredOutputSchema` → `llm:JSONSchema` | Structural schema. |
| `llm:StructuredOutputResult` | Class, `prov:Entity` | — | Validated result returned by `output_schema=`. |
| `llm:resultJson` | Datatype | `llm:StructuredOutputResult` → `xsd:string` | Canonical JSON form of the validated DTO. |
| `llm:validationStatus` | Datatype | `llm:StructuredOutputResult` → `xsd:string` | `valid` or `invalid`. |
| `llm:usedSchema` | Object | `llm:StructuredOutputResult` → `llm:StructuredOutputSchema` | Result schema. |
| `llm:representsRdfGraph` | Object | `llm:StructuredOutputResult` → named graph IRI | Project or candidate graph produced by the converter. |

The structured result is the DTO in JSON form. The project converter maps it to RDF using the selected `ps:` schema and ontology classes. The converter creates ULIDs for new project instances at ingress and records mapping metadata so extracted instances link to the exact structured result. If validation or RDF conversion fails, no candidate graph is saved.

### 7.6 DSPy flows and optimization systems

DSPy is represented in RDF as a flow model, not as executable Python. The representation supports DSPy concepts and links to existing evolution and AI terms.

#### Flow classes and properties

| Term | Kind | Domain → Range | Meaning |
| --- | --- | --- | --- |
| `llm:Flow` | Class, `core:Specification` | — | Reusable flow definition. |
| `llm:DSPyFlow` | Class, `llm:Flow` | — | DSPy program or flow. |
| `llm:FlowStep` | Class, `core:KnowledgeObject` | — | Step in a flow. |
| `llm:DSPyModule` | Class, `llm:FlowStep` | — | DSPy module invocation, such as Predict, ChainOfThought, ReAct, or ProgramOfThought. |
| `llm:Signature` | Class, `core:Specification` | — | Typed input/output contract with instructions. |
| `llm:SignatureField` | Class, `core:KnowledgeObject` | — | One typed input or output field. |
| `llm:fieldName` | Datatype | `llm:SignatureField` → `xsd:string` | Field name. |
| `llm:fieldType` | Datatype | `llm:SignatureField` → `xsd:string` | Declared type. |
| `llm:fieldDescription` | Datatype | `llm:SignatureField` → `rdf:langString` | Field description. |
| `llm:fieldDirection` | Datatype | `llm:SignatureField` → `xsd:string` | `input` or `output`. |
| `llm:fieldOrder` | Datatype | `llm:SignatureField` → `xsd:integer` | Field order. |
| `llm:hasSignature` | Object | `llm:DSPyModule`/`llm:Flow` → `llm:Signature` | Module signature. |
| `llm:hasInputField` | Object | `llm:Signature` → `llm:SignatureField` | Input field. |
| `llm:hasOutputField` | Object | `llm:Signature` → `llm:SignatureField` | Output field. |
| `llm:instructions` | Datatype | `llm:Signature`/`llm:DSPyModule` → `rdf:langString` | Natural-language instruction text. |
| `llm:moduleType` | Datatype | `llm:DSPyModule` → `xsd:string` | DSPy module class or custom module kind. |
| `llm:hasStep` | Object | `llm:Flow` → ordered RDF list of `llm:FlowStep` | Ordered steps. |
| `llm:hasBinding` | Object | `llm:FlowStep` → `llm:Binding` | Input/output binding. |
| `llm:sourceField` / `llm:targetField` | Datatype | `llm:Binding` → `xsd:string` | Field mapping names. |
| `llm:fromStep` / `llm:toStep` | Object | `llm:Binding` → `llm:FlowStep` | Step dataflow link. |
| `llm:subFlow` | Object | `llm:DSPyModule` → `llm:Flow` | Nested flow. |
| `llm:usesTool` | Object | `llm:DSPyModule` → `llm:ToolSpec` | Tool available to the module. |
| `llm:implementationRef` | Datatype | `llm:DSPyFlow`/`llm:DSPyModule` → `xsd:string` | Optional import path or artifact reference for execution. |

#### Optimization classes and properties

Reuse existing evolution vocabulary where it fits:

| DSPy concept | Reuse or new term | Meaning |
| --- | --- | --- |
| Optimizer definition | `llm:Optimizer`, `core:Specification` | Strategy, configuration, metric, and search settings. |
| Strategy name | `llm:optimizerStrategy` | Such as BootstrapFewShot, MIPROv2, GEPA, or COPRO. |
| Optimization run | `llm:OptimizationRun`, subclass of `evolution:OptimizationExperiment` | One optimization execution. |
| Training set | `evolution:EvaluationDataset` | Examples used to optimize. |
| Metric | `evolution:FitnessMetric` | Measured objective. |
| Candidate | `evolution:CandidateVersion` linked to `llm:CandidateFlow` | Candidate flow or prompt configuration. |
| Trial evaluation | `evolution:EvaluationRun` | Evaluation of one candidate. |
| Trial record | `llm:OptimizationTrial` | Link from run to candidate, evaluation, trace, and score. |
| Trajectory | `llm:Trajectory` | Ordered record of model steps and rewards. |
| Compiled artifact | `llm:CompiledFlow`, `core:Artifact` | Optimized flow produced by a run. |
| Demonstration | `llm:Demonstration` | Few-shot example selected into a compiled prompt. |
| Promotion | `evolution:Promotion` | Acceptance of a compiled flow for use. |
| Prompt change | `evolution:PromptMutation` | Change to instructions, demos, or module prompts. |

Key properties:

- `llm:optimizes` links an optimization run to its base `llm:DSPyFlow`.
- `llm:usesOptimizer`, `llm:usesDataset`, and `llm:usesMetric` link a run to its configuration and evaluation inputs.
- `llm:hasCandidate`, `llm:hasTrial`, and `llm:hasTrajectory` link a run to its results.
- `llm:compiledFrom` links `llm:CompiledFlow` to the base flow.
- `llm:optimizedBy` links a compiled flow to its `llm:OptimizationRun`.
- `llm:hasDemonstration` links a compiled prompt or flow version to selected demonstrations.
- `llm:promptInput` links a compiled flow version or trial to the canonical prompt input used at evaluation.

Representing a DSPy flow does not require executing DSPy. Importing or executing a DSPy optimizer requires the optional `dspy` extra. Model calls made by a program-run DSPy optimization route through the Agno adapter so that each model step still creates an `llm:GenerationRun`, prompt input, message array, and output provenance record.

### 7.7 Example prompt graph

This abbreviated Turtle example shows one conversation turn that reuses a system message and appends an assistant tool call and tool result. Digests are shortened for readability.

```ttl
@prefix llm: <https://schema.example.org/se/llm#> .
@prefix prov: <http://www.w3.org/ns/prov#> .
@prefix ex: <https://example.org/projects/task-manager#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

ex:agent01 a prov:Agent .

<urn:se-design:llm:message:0000000000000000000000000000000000000000000000000000000000000001>
    a llm:Message ;
    llm:role llm:SystemRole ;
    llm:text "You propose design requirements."@en .

<urn:se-design:llm:message:0000000000000000000000000000000000000000000000000000000000000002>
    a llm:Message ;
    llm:role llm:UserRole ;
    llm:text "Add requirements for task entry."@en .

<urn:se-design:llm:message:0000000000000000000000000000000000000000000000000000000000000003>
    a llm:Message ;
    llm:role llm:AssistantRole ;
    llm:toolCall <urn:se-design:llm:toolcall:0000000000000000000000000000000000000000000000000000000000000004> .

<urn:se-design:llm:toolcall:0000000000000000000000000000000000000000000000000000000000000004>
    a llm:ToolCall ;
    llm:callsTool <urn:se-design:llm:tool:0000000000000000000000000000000000000000000000000000000000000007> ;
    llm:argumentsJson "{\"path\":\"skos/project-spec-scheme.ttl\"}" .

<urn:se-design:llm:toolresult:0000000000000000000000000000000000000000000000000000000000000005>
    a llm:ToolResult ;
    llm:resultOfCall <urn:se-design:llm:toolcall:0000000000000000000000000000000000000000000000000000000000000004> ;
    llm:isError false ;
    llm:resultJson "{\"path\":\"skos/project-spec-scheme.ttl\"}" .

<urn:se-design:llm:message:0000000000000000000000000000000000000000000000000000000000000006>
    a llm:Message ;
    llm:role llm:ToolRole ;
    llm:toolName "project-reader" ;
    llm:toolResult <urn:se-design:llm:toolresult:0000000000000000000000000000000000000000000000000000000000000005> .

<urn:se-design:llm:array:0000000000000000000000000000000000000000000000000000000000000008>
    a llm:MessageArray ;
    llm:baseMessages (
        <urn:se-design:llm:message:0000000000000000000000000000000000000000000000000000000000000003>
        <urn:se-design:llm:message:0000000000000000000000000000000000000000000000000000000000000006>
    ) ;
    llm:messageCount 2 .

<urn:se-design:llm:prompt:0000000000000000000000000000000000000000000000000000000000000009>
    a llm:PromptInput ;
    llm:usedMessageArray <urn:se-design:llm:array:0000000000000000000000000000000000000000000000000000000000000008> ;
    llm:usedToolSpec <urn:se-design:llm:tool:0000000000000000000000000000000000000000000000000000000000000007> .

ex:run01
    a llm:GenerationRun, prov:Activity ;
    prov:used <urn:se-design:llm:prompt:0000000000000000000000000000000000000000000000000000000000000009> ;
    llm:usedPrompt <urn:se-design:llm:prompt:0000000000000000000000000000000000000000000000000000000000000009> ;
    llm:usedMessageArray <urn:se-design:llm:array:0000000000000000000000000000000000000000000000000000000000000008> ;
    prov:wasAssociatedWith ex:agent01 ;
    prov:startedAtTime "2027-01-01T10:00:00Z"^^xsd:dateTime ;
    prov:endedAtTime "2027-01-01T10:00:02Z"^^xsd:dateTime ;
    llm:finishReason "stop" .

<urn:se-design:llm:output:000000000000000000000000000000000000000000000000000000000000000a>
    a llm:TextOutput, prov:Entity ;
    prov:wasGeneratedBy ex:run01 ;
    prov:wasDerivedFrom <urn:se-design:llm:prompt:0000000000000000000000000000000000000000000000000000000000000009> ;
    prov:wasAttributedTo ex:agent01 ;
    llm:mediaType "text/markdown" ;
    llm:contentDigest "sha256:..." .
```

## 8. Generalized plan and planning model representation

### 8.1 Portable planning model

The planning schema has two layers:

- **Portable planning model.** Domain and problem semantics that can be imported from and exported to PDDL, Web-PDDL, ANML, and HDDL. It is the canonical RDF/OWL source.
- **Delivery plan tree.** Human-readable phases, sections, steps, and milestones that the LLM generates and the design specification renders.

The portable model stores normalized RDF resources, not source-language syntax strings. It keeps source symbols, namespaces, and format digests so that export can restore names and report loss of fidelity.

Add a `plan:` namespace: `plan: <https://schema.example.org/se/plan#>`.

#### Classes

| Term | Kind / superclass | Meaning |
| --- | --- | --- |
| `plan:Domain` | Class, `core:Specification` | Reusable planning domain: types, fluents, actions, tasks, methods, and constraints. |
| `plan:PlanningProblem` | Class, `core:Specification` | Problem instance with a domain, objects, initial state, goals, constraints, and metric. |
| `plan:Type` | Class | Type or class in the planning domain. |
| `plan:Object` | Class | Typed constant or problem object. |
| `plan:Parameter` | Class | Typed action, task, fluent, or query parameter. |
| `plan:Fluent` | Class | State variable or resource. |
| `plan:Predicate` | Class, `plan:Fluent` | Boolean fluent. |
| `plan:Function` | Class, `plan:Fluent` | Numeric, temporal, or resource function. |
| `plan:Expression` | Class | Normalized formula or value tree used by conditions, effects, goals, metrics, and axioms. |
| `plan:Action` | Class | Action schema with parameters, conditions, and effects. |
| `plan:InstantaneousAction` | Class, `plan:Action` | Action with no duration. |
| `plan:DurativeAction` | Class, `plan:Action` | Action with duration, timed conditions, and timed effects. |
| `plan:Condition` | Class | Formula with a timing or interval qualifier. |
| `plan:Effect` | Class | State change with a timing or interval qualifier. |
| `plan:Timing` | Class | Start, end, absolute time, or relative time point. |
| `plan:Interval` | Class | Interval with start and end bounds. |
| `plan:Task` | Class | Compound or primitive task in a hierarchical task network. |
| `plan:Method` | Class | Decomposition of a task into subtasks. |
| `plan:Subtask` | Class | Task or action invocation inside a method or task network. |
| `plan:TaskNetwork` | Class | Root task network or method body. |
| `plan:Constraint` | Class | Trajectory, duration, ordering, or logical axiom constraint. |
| `plan:Query` | Class | Web-PDDL query with query variables and a formula. |
| `plan:Metric` | Class | Optimization objective. |
| `plan:PlanningRun` | Class, `prov:Activity` | One solver, validator, compiler, or simulation run. |
| `plan:PlanResult` | Class | Solver or validator output for one planning problem. |
| `plan:PlanAction` | Class | Grounded action occurrence with parameters, time, duration, and decomposition parent. |

#### Properties

| Term | Kind | Meaning |
| --- | --- | --- |
| `plan:namespaceIri`, `plan:namespacePrefix`, `plan:symbol` | Datatype | Source namespace and local symbol. Preserve names for round-trip. |
| `plan:sourceFormat`, `plan:sourceDigest` | Datatype | Source format (`pddl`, `web-pddl`, `anml`, `hddl`, or `native`) and digest of the imported file. |
| `plan:domain` | Object | Problem → its domain. |
| `plan:imports` | Object | Domain → imported domain or ontology. |
| `plan:hasType`, `plan:hasObject`, `plan:hasFluent`, `plan:hasAction`, `plan:hasTask`, `plan:hasMethod` | Object | Domain membership lists. |
| `plan:superType`, `plan:sameAsType`, `plan:disjointType` | Object | Type hierarchy, Web-PDDL type equality, and disjointness. |
| `plan:parameter`, `plan:parameterType`, `plan:returnType` | Object | Ordered parameters and their types. |
| `plan:fluentKind`, `plan:valueType` | Datatype / Object | Boolean, numeric, resource, or temporal fluent kind and value type. |
| `plan:expressionKind`, `plan:operator`, `plan:operands`, `plan:literal`, `plan:variable`, `plan:fluent` | Datatype / Object | Normalized expression node. `plan:operands` is an ordered RDF list. |
| `plan:expression`, `plan:precondition`, `plan:condition`, `plan:effect` | Object | Formula or value tree and the conditions or effects that use it. |
| `plan:interval`, `plan:conditionKind`, `plan:effectKind`, `plan:timePoint` | Object / Datatype | Timing qualifier: start, end, over interval, at start, at end, or continuous. |
| `plan:duration` | Object | Duration expression or duration constraint on a durative action. |
| `plan:subtask`, `plan:task`, `plan:method`, `plan:ordering`, `plan:decomposition` | Object / Datatype | HTN structure, root task network, method body, and ordering constraints. |
| `plan:taskNetwork` | Object | Problem → root task network for hierarchical problems. |
| `plan:initialValue`, `plan:goal`, `plan:constraint`, `plan:query`, `plan:metric` | Object | Problem state, goals, constraints, queries, and metric. |
| `plan:queryVariable` | Object | Ordered query variables for a Web-PDDL query. |
| `plan:usesFeature` | Object | Problem or domain → feature flag such as classical, numeric, temporal, or hierarchical. |
| `plan:optimizationDirection`, `plan:metricKind` | Datatype | Minimize or maximize and the metric expression kind. |
| `plan:engine`, `plan:engineVersion`, `plan:upVersion`, `plan:problemDigest` | Datatype | Run metadata and the canonical digest of the planning problem. |
| `plan:resultKind`, `plan:status` | Datatype | Result kind (`sequential`, `time-triggered`, `hierarchical`) and run or result status (`solved`, `unsolvable`, `timeout`, `invalid`, `failed`). |
| `plan:result` | Object | Problem or delivery plan → `plan:PlanResult`. |
| `plan:planAction` | Object | Result → ordered `plan:PlanAction` list. |
| `plan:action`, `plan:parameters`, `plan:startTime`, `plan:parentSubtask` | Object | Grounded action, ordered arguments, occurrence time, and hierarchy link. |
| `plan:metricValue` | Datatype | Achieved metric value when reported by the engine. |

OWL and SHACL rules for the portable model:

- A `plan:PlanningProblem` has exactly one `plan:domain`. A domain defines its types, fluents, actions, tasks, and methods. Imported domain extensions use `plan:imports`.
- The type graph is acyclic. Multiple supertypes and Web-PDDL type equality are allowed. Every object, parameter, fluent argument, and result parameter resolves to a defined type.
- Expressions use a fixed vocabulary of `plan:expressionKind` values. They store operands as ordered RDF lists, not free-form strings. Type checking covers boolean, numeric, temporal, and object expressions.
- Durative actions and timed conditions use `plan:Interval` and `plan:Timing`. A condition or effect that names a time point must resolve in its action scope.
- A hierarchical problem has one `plan:taskNetwork`. Every `plan:Subtask` references a defined `plan:Task` or `plan:Action`. Method parameters bind to subtask parameters explicitly. Ordering constraints reference subtasks in the same method.
- A `plan:PlanResult` links to its `plan:PlanningProblem` and `plan:PlanningRun`, lists `plan:PlanAction` entries in order, and keeps parameter types consistent with the referenced action or task.
- `plan:usesFeature` is computed from the constructs used. The canonical digest includes the domain, problem, objects, initial state, goals, constraints, metric, and feature flags.
- The model preserves source symbols and namespaces. Two symbols with the same local name in one namespace are invalid.
- A delivery `plan:Plan` can link to a formal problem with `plan:realizes` and to a result with `plan:result`. A `plan:PlanNode` can link to an action or task with `plan:mapsTo`. These links are optional.

#### Format compatibility

| Construct | Portable model | PDDL | Web-PDDL | ANML | HDDL |
| --- | --- | --- | --- | --- | --- |
| Types and objects | `plan:Type`, `plan:Object`, `plan:superType`, `plan:sameAsType` | `:types`, typed parameters, `:objects` | `:types`, multiple inheritance, namespaces, `(T-> A B)`, `:extends` | Type and object declarations | `:types`, typed parameters, `:objects` |
| State variables | `plan:Fluent`, `plan:Predicate`, `plan:Function` | `:predicates`, `:functions` | `:predicates`, `:functions`, `:facts` | Fluent and resource declarations | `:predicates`, `:functions` |
| Actions and timing | `plan:Action`, `plan:InstantaneousAction`, `plan:DurativeAction`, `plan:Timing` | `:action`, `:durative-action`, duration and timing fields | The core syntax in the cited paper defines ontology, dataset, and query forms, not action operators. Preserve action data in the portable model. | Actions with duration and time points | `:action` and durative actions where the PDDL base supports them |
| Conditions and effects | `plan:Condition`, `plan:Effect`, `plan:Expression` | Preconditions, effects, conditional and universal effects, timed conditions and effects | Formulas with `not`, `and`, `or`, `forall`, `exists`, `if`, `iff`, and axioms | Interval conditions and effects | PDDL-style preconditions and effects |
| Initial state and goals | `plan:initialValue`, `plan:goal` | `:init`, `:goal` | Dataset `:facts`; no planning goal in the core paper. Store a query as `plan:Query`. | Initial state and goal declarations | `:init`, `:goal` |
| Hierarchy | `plan:Task`, `plan:Method`, `plan:Subtask`, `plan:TaskNetwork` | No standard HDDL method layer. Export fails if HTN data is present. | No HTN in the core paper. | Current Unified Planning ANML support is temporal only. Hierarchical ANML export fails. | `:task`, `:method`, `:subtask`, `:htn`, ordered or unordered tasks |
| Axioms and constraints | `plan:Constraint`, `plan:Query` | `:constraints`, derived predicates | `:axioms`, `T->`, `:query` | Temporal and resource constraints | PDDL constraints plus HTN ordering |
| Metrics and plans | `plan:Metric`, `plan:PlanResult`, `plan:PlanAction` | `:metric`, plan sequence | Query answer, not a planning plan | Timed plan output | Hierarchical plan with decomposition |

Format rules:

- **PDDL.** Import and export use the Unified Planning `PDDLReader` and `PDDLWriter`. The supported PDDL reader covers PDDL 2.1 level 3, that is, temporal planning without continuous change. Features outside the Unified Planning `ProblemKind` or writer support fail with a diagnostic. Do not drop constraints, numeric effects, or temporal fields.
- **Web-PDDL.** No Unified Planning reader or writer exists for Web-PDDL. Use a deterministic RDF bridge for the ontology, dataset, and query syntax in the Web-PDDL paper: namespaces, prefixes, `:extends`, multiple inheritance, `(T-> ...)` type equality, predicates, functions, constants, axioms, facts, and queries. Actions, effects, goals, metrics, and HTN data use the portable model. A Web-PDDL export fails if those constructs are present, unless `--ontology-only` is explicit; that option records the omitted features.
- **ANML.** Import and export use `ANMLReader` and `ANMLWriter`. Unified Planning supports temporal ANML, not hierarchical ANML. Unsupported features fail before output.
- **HDDL.** Import and export use `PDDLReader` and `PDDLWriter` with a `HierarchicalProblem`, including `:task`, `:method`, `:subtask`, and `:htn` task networks. HDDL export requires a hierarchical task model. A non-hierarchical problem must be converted explicitly.
- **Lossless core.** The portable model covers the shared planning core and keeps format-specific features as typed constructs. Export checks every used construct against the target format. It fails and lists unsupported terms instead of writing a partial or lossy file.

### 8.2 Unified Planning abstraction

Add an optional `planning` extra for `unified-planning`. The program uses Unified Planning as the solver-independent Python abstraction for planning problems, transformations, validation, simulation, and solving. The portable RDF/OWL model remains the source of truth; Unified Planning objects exist only during a planning operation.

The planning adapter maps the portable model to Unified Planning objects:

| Portable model | Unified Planning object or operation |
| --- | --- |
| `plan:Domain`, `plan:PlanningProblem` | `unified_planning.model.Problem`, or `unified_planning.model.htn.HierarchicalProblem` when HTN data is present. |
| `plan:Type`, `plan:Object` | `UserType` and `Object`. |
| `plan:Fluent`, `plan:Predicate`, `plan:Function` | `Fluent` with `BoolType`, `IntType`, or `RealType`; boolean predicates and numeric or resource functions. |
| `plan:Expression` | Expression-manager nodes such as `And`, `Or`, `Not`, `Equals`, `LT`, `Plus`, and quantified or conditional forms. |
| `plan:InstantaneousAction`, `plan:DurativeAction` | `InstantaneousAction` and `DurativeAction`. |
| `plan:Condition`, `plan:Effect`, `plan:Interval`, `plan:Timing` | Preconditions, effects, timed conditions, timed effects, and intervals on actions. |
| `plan:Task`, `plan:Method`, `plan:Subtask`, `plan:TaskNetwork` | `unified_planning.model.htn.HierarchicalProblem`, `Task`, `Method`, and `Subtask`. |
| `plan:initialValue`, `plan:goal`, `plan:Metric` | `set_initial_value`, `add_goal`, timed goal methods, and `add_quality_metric`. |
| `plan:PlanResult`, `plan:PlanAction` | `SequentialPlan`, `TimeTriggeredPlan`, `HierarchicalPlan`, or another Unified Planning plan class; convert back to RDF. |

Planning operation rules:

- **Problem kind and engine selection.** The adapter computes `problem.kind` and stores its feature flags through `plan:usesFeature`. The Unified Planning factory selects an engine that supports the problem kind. `--engine` can force a named engine. If no engine supports the kind, report the missing features and do not start a partial solve.
- **Operation modes.** Use `OneshotPlanner` for one-shot solve and `AnytimePlanner` for progressive solve. Use `PlanValidator` to check a plan, `Compiler` to transform a problem, `SequentialSimulator` to explore states, and `Replanner` or `PlanRepairer` when a supported engine needs them. Keep every operation behind the planning adapter. Do not expose engine-specific APIs to other modules.
- **Run recording.** Each call creates a `plan:PlanningRun` with `prov:used` to the problem, `prov:startedAtTime`, `prov:endedAtTime`, `plan:engine`, `plan:engineVersion`, `plan:upVersion`, and `plan:problemDigest`. A result links to its run and problem. Store run metadata in the `urn:se-design:graph:planning` named graph in `provenance.ttl`.
- **Validation before solve.** Convert and validate the portable RDF first. Reject undefined references, invalid types, malformed intervals, and invalid HTN links before any engine runs. The adapter also runs a Unified Planning validation or a `PlanValidator` check where available.
- **No silent downgrade.** If the selected engine or writer cannot support a used feature, stop with a diagnostic. Do not simplify temporal, numeric, conditional, or hierarchical semantics to fit an engine.
- **Deterministic build.** `build` never imports Unified Planning and never starts an engine. It renders stored `plan:Domain`, `plan:PlanningProblem`, `plan:PlanningRun`, and `plan:PlanResult` resources only.
- **Import and export.** PDDL, ANML, and HDDL conversion goes through Unified Planning readers and writers. Web-PDDL conversion uses the RDF bridge in Section 8.1. Imported files are kept under `<project>/planning/sources/` with their digest; exported files are kept under `<project>/planning/plans/` when the command asks for a file.
- **Status and failures.** Solved, unsolvable, timeout, invalid, and failed are distinct states for runs and results. Store a failed run when a run was started, but never store a partial `plan:PlanResult` as a valid plan.

### 8.3 Plan ontology

The delivery plan tree uses the same `plan:` namespace. `plan:Plan` is a readable project plan, not a PDDL, ANML, or HDDL file. It can link to a formal planning problem and result through `plan:realizes` and `plan:result`.

| Term | Kind / superclass | Meaning |
| --- | --- | --- |
| `plan:Plan` | Class, `core:Specification` | A delivery plan for the project or a scoped part. |
| `plan:PlanNode` | Class, `core:KnowledgeObject` | Common superclass for plan entries. |
| `plan:Phase` | Class, `plan:PlanNode` | Major stage of work. |
| `plan:Section` | Class, `plan:PlanNode` | Grouping inside a phase, section, or step. |
| `plan:Step` | Class, `plan:PlanNode` | Actionable step. |
| `plan:Milestone` | Class, `plan:PlanNode` | Checkpoint or decision point. |
| `plan:hasPhase` | Object | Plan → ordered phase list. Subproperty of `plan:children`. |
| `plan:children` | Object | Plan or PlanNode → ordered RDF list of child PlanNodes. |
| `plan:parent` | Object | PlanNode → parent Plan or PlanNode. Inverse of child containment. |
| `plan:dependsOn` | Object | PlanNode → PlanNode or Plan. External dependency. |
| `plan:addresses` | Object | PlanNode → requirement/design resource. |
| `plan:produces` | Object | PlanNode → `core:Artifact` or deliverable. |
| `plan:assignedTo` | Object | PlanNode → `prov:Agent` or role. |
| `plan:realizes` | Object | Plan → `plan:PlanningProblem` that the plan addresses. |
| `plan:result` | Object | Plan or problem → `plan:PlanResult`. |
| `plan:mapsTo` | Object | PlanNode → `plan:Action` or `plan:Task` represented by the node. |
| `plan:entryCondition`, `plan:exitCondition` | Object | PlanNode → formal `plan:Condition` for entry or exit. |
| `plan:purpose` | Datatype | Why the plan or node exists. |
| `plan:entryCriteria` | Datatype | Condition required before starting. |
| `plan:exitCriteria` | Datatype | Condition required before completion. |
| `plan:nodeKind` | Datatype | `phase`, `section`, `step`, or `milestone` for JSON compatibility. |
| `plan:status` | Datatype or `governance:LifecycleState` | Draft, proposed, accepted, active, done, or blocked. |
| `plan:note` | Datatype | Additional plan note. |

OWL restrictions:

- A `plan:Plan` has `plan:children` pointing to an ordered list of `plan:Phase` or other `plan:PlanNode` resources.
- `plan:Phase`, `plan:Section`, `plan:Step`, and `plan:Milestone` are disjoint classes.
- Allowed nesting is: Plan → Phase or PlanNode; Phase → Section, Step, Milestone, or Phase; Section → Step, Section, or Milestone; Step → Step or Milestone. A node can appear only once in a plan tree.
- Order is the RDF list order. Do not depend on graph order or node timestamps.
- `plan:parent` must match the list that contains the node. Cycles are invalid.
- `plan:dependsOn` must name a node in the same plan or an explicit external resource. Self-dependency and dependency cycles are invalid.
- Plans can target the whole project or a part through the same scope fields as requirement inputs.
- `plan:realizes`, `plan:result`, and `plan:mapsTo` targets must exist in the project store. `plan:entryCondition` and `plan:exitCondition` must be valid condition expressions.
- A solved `plan:PlanResult` can be converted to a read-only delivery plan tree by a deterministic converter. `plan:PlanAction` entries become steps, and decomposition parents become nested steps. The source result stays stored.

### 8.4 Project JSON and templates

Add a top-level `plans` section to the project-spec scheme. A plan item contains:

```json
{
  "id": "01mb9a55zqg6qdqw5evcamx79e",
  "title": "Delivery Plan",
  "summary": "Phased delivery for the task manager.",
  "goal": "Deliver a usable task manager.",
  "status": "proposed",
  "scope": {"kind": "project"},
  "items": [
    {
      "id": "01mb9a55zqg6qdqw5evcamx7a1",
      "kind": "phase",
      "title": "Discovery",
      "purpose": "Confirm the requirement baseline.",
      "exitCriteria": ["Requirements are accepted."],
      "children": [
        {
          "id": "01mb9a55zqg6qdqw5evcamx7a2",
          "kind": "step",
          "title": "Collect requirement inputs",
          "description": "Capture natural-language statements from stakeholders."
        }
      ]
    }
  ]
}
```

The plan codec maps `kind` to the typed OWL class and maps `items`, `children`, `acceptance`, and criteria to ordered RDF lists. It uses the same ULID rule as other project data.

Add a second top-level `planning` section for formal planning models:

```json
{
  "domains": [
    {
      "id": "01mb9a55zqg6qdqw5evcamx80a",
      "name": "task-delivery",
      "sourceFormat": "pddl",
      "source": "planning/sources/domain.pddl",
      "sourceDigest": "sha256:...",
      "types": [],
      "fluents": [],
      "actions": [],
      "tasks": [],
      "methods": []
    }
  ],
  "problems": [
    {
      "id": "01mb9a55zqg6qdqw5evcamx80b",
      "name": "task-delivery-instance",
      "domain": "01mb9a55zqg6qdqw5evcamx80a",
      "objects": [],
      "initial": [],
      "goals": [],
      "constraints": [],
      "metric": null,
      "taskNetwork": null
    }
  ],
  "runs": [],
  "results": []
}
```

The planning codec uses ordered arrays and typed `kind` fields. Each item in `types`, `fluents`, `actions`, `tasks`, `methods`, `objects`, `initial`, `goals`, `constraints`, and expressions maps to the classes and properties in Section 8.1. Source files are read during import and kept as digests; the JSON store keeps the normalized portable model. The codec uses the same ULID rule as other project data.

The default template gets a "Plans" section and a "Planning" section. Add these template families:

- `tmpl:ObjectTemplate` for `plan:Plan`: title, summary, goal, scope, status, and nested items.
- `tmpl:ObjectTemplate` for `plan:Phase`, `plan:Section`, `plan:Step`, and `plan:Milestone`.
- `tmpl:ObjectTemplate` for `plan:Domain`, `plan:PlanningProblem`, `plan:PlanningRun`, `plan:PlanResult`, and `plan:PlanAction`.
- Plan templates render child lists in order, map `purpose`, `description`, criteria, dependencies, and addresses to labeled bullets, and omit empty fields using the existing omission rules.
- Planning templates render domain types, fluents, actions, tasks, methods, problem initial values and goals, feature flags, solver status, engine name, and plan actions. Use stable order from the RDF lists. Do not show raw solver logs.
- Heading levels follow the existing six-level cap. A plan can be rendered in the single document, in a split section, or in a custom template that includes one selected plan.

### 8.5 Canonical plan Markdown

Plan Markdown uses a strict, readable grammar. The LLM receives this grammar in its prompt. This Markdown format represents a delivery plan tree. It is not a PDDL, ANML, or HDDL planning file. Formal planning models and plan results are stored as portable `plan:` RDF and can be exported with `plan export`.

```markdown
# Task Manager Delivery Plan

- **Summary:** Phased delivery for the task manager.
- **Goal:** Deliver a usable task manager.
- **Status:** proposed

## Phase: Discovery

- **Purpose:** Confirm the requirement baseline.
- **Exit criteria:** Requirements are accepted.
- **Addresses:** requirements

### Section: Requirements

#### Step: Collect requirement inputs

- **Description:** Capture natural-language statements from stakeholders.
- **Owner:** Product lead
- **Depends on:** none
- **Acceptance:** Input statements are stored.
```

Grammar rules:

- One H1 is the plan title.
- H2 with `Phase:` starts a phase. H3 with `Section:` starts a section. H4 through H6 with `Step:` or `Milestone:` start nested steps or milestones.
- A `Section:` can appear under a phase or another section. A `Step:` can appear under a phase, section, or step. A malformed heading or an invalid parent fails decode with a line number.
- A recognized field bullet uses `- **Field:** value`. Recognized labels map to `plan:` fields, `core:label`, `core:description`, `plan:status`, `plan:assignedTo`, `plan:dependsOn`, `plan:addresses`, `plan:entryCriteria`, `plan:exitCriteria`, and `plan:produces`.
- Other bullet text or paragraphs become `plan:note`. Do not silently discard text.
- Code fences are preserved as note text.
- Rendered plan Markdown from stored RDF includes an HTML comment after each heading with the node ULID, for example `<!-- plan-node: 01mb9a55zqg6qdqw5evcamx7a1 -->`. The comment is invisible in normal Markdown and supports lossless decode and update.
- LLM prompts ask for Markdown without node ID comments. IDs are assigned at decode when missing.

### 8.6 Generate a plan with an LLM

The plan generation operation builds a prompt from a plan request and optional project context, then calls `generate_text` through Agno with no `output_schema=`.

Inputs can include:

- Plan title, goal, scope, constraints, and requested depth.
- Selected project requirements, architecture, elements, or design spec excerpts.
- Optional prior plan Markdown to revise.
- The canonical Markdown grammar.

The call returns Markdown text. The program stores it as an `llm:TextOutput`, writes the raw file under `<project>/llm/plans/`, and records the prompt input, message array, model, and digests in `provenance.ttl`. The command does not write plan RDF until a decode step succeeds.

```bash
se-design plan generate --project . \
  --scope project \
  --goal "Deliver a usable task manager." \
  --output llm/plans/delivery-plan.md
```

A revision creates a new text output derived from the prior plan output and a new prompt. It does not overwrite provenance for the earlier output.

### 8.7 Decode plan Markdown into RDF

`se-design plan decode` reads plan Markdown and produces a validated `plan:Plan` RDF tree.

Decode rules:

1. Require exactly one H1 and at least one valid phase or plan node.
2. Parse headings against the grammar and build the parent chain. Reject an empty node title or a child under an invalid parent.
3. Map bullets to `plan:` properties, ordered criteria, address references, and note literals. Resolve project paths or ULIDs in `Addresses`, `Depends on`, and `Owner` when they can be resolved; preserve unresolved external labels as strings with a warning.
4. Read optional `plan-node` ULID comments. If present, validate the ULID and use it. If absent, generate a new lowercase ULID at ingress.
5. Validate tree rules, disjoint kinds, dependency targets, and cycles before saving.
6. Store the plan in the `plans` section. A decode of Markdown with node comments updates the matching plan after explicit `--replace` or matching plan ID; it never silently overwrites a different plan.
7. Link the decoded plan to the raw Markdown input with `prov:wasDerivedFrom`. When the input is LLM output, also link the plan to the generation run and text output.
8. With `--associate`, run the ontology-search association from Section 10.3 and add `plan:mapsTo` links or other association metadata. Search association does not change the plan tree parse rules.

```bash
se-design plan decode --project . \
  --input llm/plans/delivery-plan.md \
  --replace
```

If parsing fails, report line and column diagnostics, leave existing plans unchanged, and keep the raw Markdown file. An optional text call can ask the LLM to repair the Markdown format. That repair is another generation run without `output_schema=`; it does not bypass decode validation.

### 8.8 Round-trip guarantee

For a valid `plan:Plan` RDF tree:

- Render to canonical Markdown with node comments.
- Decode the rendered Markdown with no data changes.
- The decoded plan preserves titles, kinds, order, nesting, fields, criteria, dependencies, and node ULIDs.

This round trip is deterministic and does not require an LLM.

For a portable planning model:

- Import a source format into validated portable RDF, export it to the same format, and import the result again.
- The re-imported model has the same types, objects, fluents, actions, conditions, effects, goals, constraints, metric, and HTN structure.
- Source symbols and namespaces are preserved where the target format supports them.
- Format normalization can change whitespace or declaration order. Semantic equality is checked on the normalized RDF model, not on raw file bytes.
- If a target format cannot express a used construct, export fails before writing a file.

## 9. LLM design analysis and RDF extraction

### 9.1 Scope and Markdown packet

Analysis can cover the whole project or one part. The selected scope is resolved before any LLM call.

The analysis input is a Markdown packet built deterministically from the project and the project-spec scheme. It can include:

- The allowed schema tree for the selected scope, with field names, kinds, descriptions, and ontology classes.
- The current project values for that scope, rendered as Markdown with readable paths and ULIDs.
- Existing requirement inputs, open questions, and known gaps.
- A stable packet header with scope, project ID, schema version, and packet digest.

The packet is saved as an `llm:DesignAnalysisPacket` snapshot with `prov:Entity`, `source:SourceSnapshot` when the source is a stored artifact, `llm:contentDigest`, and a link to the selected scope resource. The analysis run links to the packet with `prov:used`. Later edits to the project do not change the saved packet.

### 9.2 Two-step analysis and extraction

This section describes the structured extraction mode: Agno returns a typed `DesignAnalysisExtraction` object with `output_schema=`, and a deterministic converter writes RDF. Section 10 adds the ontology-search mode for free-form LLM output.

**Step 1 — Markdown analysis, no output schema.**

Call `generate_text` through Agno with no `output_schema=`. The system prompt defines the analyst role. The user message contains the Markdown packet and asks the model to enumerate:

- Potential requirements.
- Potential design elements.
- Potential layout and theme information.
- Potential software platform elements.
- Potential hardware platform elements.

For each item, ask for a short name, description, rationale, affected scope or path, confidence, assumptions, and open questions. The response is Markdown prose grouped by those categories. Store it as `llm:TextOutput` with `llm:mediaType "text/markdown"` under `<project>/llm/analysis/`. The output links to the prompt input and run.

**Step 2 — RDF instance extraction, with `output_schema=`.**

Call `extract_structured` through Agno with `output_schema=DesignAnalysisExtraction`. The extraction prompt includes the Step 1 Markdown output, the allowed target classes and fields for the selected scope, and the DTO and project validation rules. Do not ask the model for Turtle. The Pydantic model defines the candidate records directly.

```python
class DesignAnalysisExtraction(BaseModel):
    requirements: list[RequirementCandidate] = []
    designElements: list[DesignElementCandidate] = []
    layouts: list[LayoutCandidate] = []
    themes: list[ThemeCandidate] = []
    softwarePlatforms: list[SoftwarePlatformCandidate] = []
    hardwarePlatforms: list[HardwarePlatformCandidate] = []
```

Each candidate model has common fields:

- `ref`: local reference string, unique inside the result, for cross-candidate links.
- `name`: short readable name.
- `description`: proposed content.
- `rationale`: why the analyst proposed it.
- `scopePath`: optional target path inside the selected scope.
- `confidence`: optional decimal from 0 to 1.
- `assumptions`: optional list of strings.
- `openQuestions`: optional list of strings.
- `evidence`: optional list of quoted statements or packet path references.
- `references`: optional list of candidate `ref` values or known project ULIDs/paths.

Category-specific fields add structure:

- **RequirementCandidate:** `priority`, `mandatory`, `acceptanceCriteria[]`, `rationale`, `derivedFromInputId` when the source statement is a known requirement input.
- **DesignElementCandidate:** `kind` (component, interface, rule, data concept, or other), `owner`, and optional child references.
- **LayoutCandidate:** `layoutType` (grid, flex, stack, split, sidebar, master-detail, responsive), `regions[]`, `breakpoints[]`, and constraints.
- **ThemeCandidate:** `palette`, `typography`, `spacing`, `density`, `motion`, and token values. Colors and sizes are proposed values, not secrets.
- **SoftwarePlatformCandidate:** `technologyType` (runtime, framework, library, operating system, database, protocol, platform, or toolchain), `version`, `role`, and constraints.
- **HardwarePlatformCandidate:** `hardwareType` (system, CPU, memory, storage, GPU, network, or other), `quantity`, `specifications`, and constraints.

Agno returns a validated `DesignAnalysisExtraction` object. The adapter creates an `llm:StructuredOutputResult` with the schema resource and canonical JSON, linked to the extraction run and analysis output.

### 9.3 Mapping candidates to project RDF

The converter uses a fixed mapping table. It does not accept arbitrary classes or properties from the model.

| Candidate group | Target project section | RDF class | Main properties |
| --- | --- | --- | --- |
| Requirements | `requirements` | `requirement:Requirement` | Existing requirement fields, state, scope, acceptance criteria |
| Design elements | `elements` | `delivery:DesignElement` | Name, kind, summary, description, details, child links |
| Layouts | `design.layouts` (new section) | `ui:Layout` or a named layout subclass | Layout type, description, regions, breakpoints, constraints |
| Themes | `design.themes` (new section) | `design:Theme` and `design:DesignToken` | Name, description, palette, typography, spacing, density, motion |
| Software platforms | `platform.software` (new section) | `technology:Platform` or a named technology subclass | Name, type, version, role, constraints |
| Hardware platforms | `platform.hardware` (new section) | `hardware:SystemSpecification` or component spec subclass | Name, type, quantity, specifications, constraints |

Project schema additions:

- `requirementInputs`: raw natural-language inputs from Section 4.
- `design`: object with `summary`, `layouts[]`, `themes[]`, and design constraints.
- `platform`: object with `software[]`, `hardware[]`, and platform constraints.
- `requirements[]`: add an optional `status` and `origin` field when no equivalent exists. Proposed requirements use the same values as other candidates.
- `elements[]`: reuse the existing recursive shape with optional `status` and provenance fields.

Every extracted candidate gets:

- A lowercase ULID.
- `llm:proposalStatus "proposed"`.
- `prov:wasGeneratedBy` to the extraction run.
- `prov:wasDerivedFrom` to the structured result, analysis text output, and analysis packet.
- `llm:extractedFrom` to the structured result.
- `llm:confidence`, `llm:rationale`, and `llm:evidence` values when present.
- A target link to the selected scope resource.

`ref` values are turned into real ULIDs or project paths by the converter. References inside the result must point to a defined `ref`, known project ULID, or known project path. Duplicate candidates in the same extraction are rejected. Duplicate candidates against existing project data produce warnings with a stable match key; the converter does not merge them silently.

### 9.4 Validation and candidate lifecycle

Before saving, validate:

- Pydantic schema validity from Agno.
- Allowed class and property mapping for the selected scope.
- Required text fields and ULID validity.
- Scope target existence and containment. A part-scoped analysis cannot add nodes outside that part.
- Cross-candidate references and project references.
- Hardware quantities and specification value types.
- No automatic change from `proposed` to `accepted`.

A candidate is promoted when a user changes its status to `accepted` or edits it through normal commands. Rejected candidates stay in the project with `status: rejected` until explicitly removed. This keeps the LLM suggestion and its provenance auditable.

### 9.5 Templating extracted instances

The generated RDF instances use the same project store as manually entered data, so the existing template engine renders them without a new renderer. The default template set gets:

- A "Requirement Inputs" section for raw statements.
- Status and origin bullets for generated requirements and elements.
- "Design" and "Platform" sections for layouts, themes, software, and hardware candidates.
- A compact provenance block for generated instances.
- Template conditions and filters that can show all candidates, only accepted items, or only proposed items.

A custom template can include only accepted items or can render a full "LLM Proposals" appendix. The single-document and split modes keep the same omission and deterministic ordering rules.

## 10. Ontology search and schema association

### 10.1 Laurus index of the full ontology

Use Laurus as an optional search engine through its Python bindings. Add a `search` extra for the PyPI package `laurus` (`laurus-python`). The index is derived data. It never replaces the RDF store, and the rest of the tool works without Laurus.

The index covers the full ontology built from the ontology specification and generated RDF artifacts: classes, object and datatype properties, individuals, labels, alternative labels, definitions, comments, domain and range terms, SHACL shape metadata, `skos/ontology-scheme.ttl` concepts, `skos/project-spec-scheme.ttl` sections and fields, and the internal `llm:` and `plan:` terms. Each RDF term or schema section gets one Laurus document. The document ID is the term IRI for ontology terms and `section:<path>` for schema sections.

The Laurus schema uses these fields:

| Field | Laurus field type | Content |
| --- | --- | --- |
| `iri` | Text with `keyword` analyzer, stored | Term or section IRI. |
| `term` | Text with `keyword` analyzer | Local term name. |
| `termKind` | Text with `keyword` analyzer, multi-valued | `class`, `objectProperty`, `datatypeProperty`, `individual`, `shape`, or `section`. |
| `label` | Text with standard or `english` analyzer, multi-valued | Preferred label, title, or section name. |
| `altLabels` | Text with standard or `english` analyzer, multi-valued | Alternative labels and synonyms. |
| `description` | Text with standard or `english` analyzer | Definition, comment, or description. |
| `sectionKey` | Text with `keyword` analyzer, multi-valued | Top-level section key, such as `plan`, `plans`, `planning`, `requirements`, `design`, or `layout`. |
| `sectionPath` | Text with `keyword` analyzer, multi-valued | Dotted schema path, such as `plan.delivery`, `plan.planning`, `plans.items`, or `design.layouts`. |
| `sectionLabel` | Text with `keyword` analyzer, multi-valued | Readable section label. |
| `module` | Text with `keyword` analyzer, multi-valued | Ontology module identifier or project schema section. |
| `schemaScope` | Text with `keyword` analyzer, multi-valued | `ontology`, `project`, `llm`, or `plan`. |
| `domain`, `range` | Text with `keyword` analyzer, multi-valued | Property domain and range IRIs or labels. |
| `ontologyDigest` | Text with `keyword` analyzer, stored | Digest of the source ontology graph. |
| `description_vec` | HNSW vector, 384 dimensions, cosine | Vector built from the `description` text. |

Section attributes are the `sectionKey`, `sectionPath`, `sectionLabel`, `module`, and `schemaScope` fields. They are indexed with the exact-match `keyword` analyzer and may be multi-valued because one term can appear in several sections. A query filter uses these attributes only. The filter is optional. When it is absent, the query searches all sections. Filters combine with AND, and a term matches when any value of a multi-valued section field matches. Section documents make schema sections searchable too.

Use the standard `sentence-transformers/all-MiniLM-L6-v2` model to embed descriptions. The default Laurus embedder uses the local `candle_bert` type. It produces 384-dimensional vectors, needs no API key, and uses cosine distance:

```python
schema = laurus.Schema()
schema.add_text_field("label", multi_valued=True)
schema.add_text_field("altLabels", multi_valued=True)
schema.add_text_field("description")
schema.add_text_field("sectionKey", analyzer="keyword", multi_valued=True)
schema.add_text_field("sectionPath", analyzer="keyword", multi_valued=True)
schema.add_text_field("sectionLabel", analyzer="keyword", multi_valued=True)
schema.add_text_field("module", analyzer="keyword", multi_valued=True)
schema.add_text_field("schemaScope", analyzer="keyword", multi_valued=True)
schema.add_text_field("termKind", analyzer="keyword", multi_valued=True)
schema.add_embedder(
    "description_embedder",
    {"type": "candle_bert", "model": "sentence-transformers/all-MiniLM-L6-v2"},
)
schema.add_hnsw_field(
    "description_vec",
    dimension=384,
    distance="cosine",
    embedder="description_embedder",
)
```

Index and query rules:

- The adapter passes description text to `description_vec`. Laurus embeds it with the registered model at index time and embeds query text with the same model for `VectorTextQuery`. If a term has no description, use a deterministic fallback made from its label and alternative labels. Do not store an empty vector.
- Record the model name, model revision when pinned, dimension, and ontology digest in the index manifest. A model or dimension change requires a full rebuild. Never compare vectors from different models.
- The default index path is `<project>/.se-design/search/ontology-index/`. Laurus stores `schema.toml` and `store/` there. `manifest.json` beside the index stores the ontology digest, model identity, field names, filter fields, schema version, and document counts.
- Build the index in a temporary sibling directory, write all documents, call `commit()`, validate the manifest and counts, then replace the old index. A failed build leaves the previous index usable.
- Rebuild the index when the ontology digest or embedding model changes. `--rebuild` forces a full rebuild. Indexing uses a single writer and explicit `commit()` calls. `ontology search`, `llm associate`, and `plan decode --associate` load the existing index when its manifest is valid and current, and rebuild it atomically when it is missing or stale.
- The local embedding model can download on first use. If the model or the required Laurus embedder is unavailable, the command returns exit code 2 with a clear error. It does not switch to a different model silently.
- Store index metadata as a `search:SearchIndex` resource in the `urn:se-design:graph:search` named graph in `provenance.ttl`. Reuse existing `search:` terms where they fit. Add these internal `llm:` terms: `llm:ontologyDigest`, `llm:embeddingModel`, `llm:embeddingModelRevision`, `llm:embeddingDimension`, `llm:fusionMethod`, `llm:filterField`, and `llm:indexedTermCount`.

### 10.2 Hybrid search

`ontology search` runs hybrid search by default. Build a lexical query and a vector query, fuse them with Reciprocal Rank Fusion, and apply optional section filters.

Query construction:

1. Build a lexical query over `label`, `altLabels`, `term`, `description`, and `sectionLabel`. Give exact `label` and `term` matches higher weight than description matches. Use Laurus boolean query objects or the Laurus query DSL.
2. Build a vector query with `laurus.VectorTextQuery("description_vec", query_text)`. The configured description embedder embeds the query text.
3. If filters are present, build a `filter_query` with `laurus.BooleanQuery` and `laurus.TermQuery` over `sectionKey`, `sectionPath`, `sectionLabel`, `module`, `schemaScope`, and `termKind`. For example, `--section plan` adds `TermQuery("sectionKey", "plan")`; repeated `--section-path` filters combine with AND. Reject any filter field that is not an indexed section attribute or `termKind`.
4. Pass both queries to `laurus.SearchRequest(lexical_query=..., vector_query=..., filter_query=..., fusion=laurus.RRF(k=60.0), limit=...)`. `RRF(k=60)` is the default. `WeightedSum` is optional only when the caller sets explicit weights; record the fusion method and weights in the run.
5. Snap ties by IRI in ascending lexical order. This keeps result order stable for equal scores.

Results include `iri`, `term`, `termKind`, `label`, `description`, `sectionPath`, and `score`. `limit` defaults to 10 and has a configurable upper bound. `--json` returns the stable result object. Search alone is read-only and does not write project RDF. Search-mode association records its queries and results in provenance as described in Section 10.3.

Do not apply an absolute score threshold to RRF scores. RRF scores depend on rank and list size. Association uses exact IRI or label matches, allowed kind checks, section filters, and a relative top-1 versus top-2 margin. An absolute `--min-score` applies only to normalized `WeightedSum` results.

### 10.3 Schema association modes for LLM output

The program supports explicit schema association modes. Pre-structured outputs remain the first mode:

| Mode | Input | Decoding method | RDF result |
| --- | --- | --- | --- |
| `structured-output` | Agno `output_schema=` result | Pydantic validation and deterministic converter | Typed candidate RDF, as in Section 9. |
| `ontology-search` | Free-form Markdown or text from an LLM, such as plan Markdown or analysis prose | Laurus hybrid search for each decoded unit, then deterministic validation | Proposed RDF with matched term, query, score, rank, and review status. |
| `direct-reference` | Explicit IRI, ULID, or project path | Exact lookup in the project store | Normal RDF links. |

`ontology-search` is an additional mode, not a replacement for `structured-output`. Use `structured-output` when Agno returns a DTO with known fields. Use `ontology-search` when the LLM returns free-form planning data or design text that names concepts without exact schema identifiers or with synonyms.

The `ontology-search` mode works as follows:

1. **Resolve the target schema.** The command scope selects the allowed project sections and RDF classes or properties. Convert that scope into `sectionKey`, `sectionPath`, and `termKind` filters. A planning-data association defaults to planning sections such as `plan.delivery` and `plan.planning`. A design association uses the selected `design`, `requirements`, `platform`, or `layout` sections. Never match outside the allowed target sections.
2. **Split input into association units.** Parse Markdown headings, labeled bullets `- **Field:** value`, list items, table rows, and paragraphs into units. Each unit keeps its source path, line range, label, text, and surrounding section context. For plan Markdown, the parser reuses the plan grammar from Section 8.5.
3. **Search for classes and properties.** For a node title or item name, query class terms in the allowed sections. For a field label such as `Owner`, `Depends on`, or `Entry criteria`, query property terms in the allowed sections. Validate candidate domain, range, and value type against the mapped parent class or project section. Use hybrid search from Section 10.2, with a default of five candidates.
4. **Decide the match.** Accept a candidate when the IRI, local name, or preferred label matches exactly, or when one candidate passes the kind, section, domain, and range checks and exceeds the second candidate by the configured relative margin. Mark a close group as `ambiguous`. Mark no acceptable candidate as `unmatched`. Record the top candidates for review in both cases.
5. **Write proposed RDF.** A matched class or property becomes a proposed RDF resource or property value. For delivery plan nodes, a matched action or task can add `plan:mapsTo`. A matched property can fill a proposal field when its value type fits. Preserve the original label, text, and source line in the candidate record.
6. **Preserve unmatched text.** Unmatched or ambiguous units stay as `plan:note`, a proposal candidate with `llm:matchStatus "unmatched"` or `"ambiguous"`, or a review item. Never discard the LLM text silently.
7. **Record provenance.** Create one `llm:SchemaAssociationRun` per command. Link it with `prov:used` to the LLM text output or input file, `llm:ontologyIndex` to the `search:SearchIndex`, `llm:associationMode "ontology-search"`, `llm:sectionFilter`, `llm:fusionMethod`, and `llm:embeddingModel`. Store queries as `search:SearchQuery` and hits as `search:QueryResult`. Each proposed candidate links with `llm:matchedTerm`, `llm:associationScore`, `llm:associationRank`, `llm:matchStatus`, `prov:wasDerivedFrom`, and `llm:proposalStatus "proposed"`.

Association rules:

- Modes are explicit. Do not fall back from `ontology-search` to `structured-output` or the reverse. If Laurus or the embedding model is unavailable, the search mode fails with exit code 2 while the structured mode still works.
- Search association never promotes a proposal to `accepted` and never overwrites accepted RDF. A user promotes or edits candidates through the normal review path.
- Search association makes no LLM call. It parses existing LLM output and calls Laurus and the fixed embedding model only.
- `plan decode --associate` keeps the deterministic plan tree parse from Section 8.7 and adds search-mode links and provenance. It does not change titles, order, nesting, or node ULIDs.
- If a structured DTO is available from Agno, use `structured-output`. Search mode is for free-form output. Do not ask the LLM for Turtle or force free-form planning text into a synthetic DTO just to use Laurus.

Reuse the existing `search:` terms where they fit: `search:SearchIndex`, `search:IndexedField`, `search:SearchQuery`, `search:QueryResult`, and `search:relevanceScore`. Add these internal `llm:` terms:

| Term | Kind | Meaning |
| --- | --- | --- |
| `llm:SchemaAssociationRun` | Class, `prov:Activity` | One search-mode decoding and association run. |
| `llm:ontologyIndex` | Object | Run → `search:SearchIndex`. |
| `llm:associationMode` | Datatype | `structured-output`, `ontology-search`, or `direct-reference`. |
| `llm:sectionFilter` | Datatype | One `field=value` section filter used by a query. |
| `llm:matchedTerm` | Object | Proposed candidate → matched ontology or schema term IRI. |
| `llm:associationScore` | Datatype | Fused search score for the matched term. |
| `llm:associationRank` | Datatype | Rank of the matched term in the query result. |
| `llm:matchStatus` | Datatype | `matched`, `ambiguous`, or `unmatched`. |
| `llm:ontologyDigest` | Datatype | Digest of the ontology graph used to build the index. |
| `llm:embeddingModel`, `llm:embeddingModelRevision`, `llm:embeddingDimension` | Datatype | Embedding model identity, pinned revision, and vector size. |
| `llm:fusionMethod` | Datatype | `rrf` or `weighted-sum`, with parameters. |
| `llm:filterField` | Datatype | Indexed section attribute that accepts optional query filtering. |
| `llm:indexedTermCount` | Datatype | Number of indexed RDF terms and sections. |

## 11. Schema, template, storage, and CLI extensions

### 11.1 Project schema additions

Add these top-level sections to `skos/project-spec-scheme.ttl` and update its version:

| Section | Shape | Purpose |
| --- | --- | --- |
| `requirementInputs` | Array | Verbatim natural-language requirement statements with scope and status. |
| `plans` | Array with recursive items | Delivery plan trees with phases, sections, steps, and milestones. Items can link to a formal planning problem and result. |
| `planning` | Dictionary with `domains[]`, `problems[]`, `runs[]`, and `results[]` | Portable planning model compatible with PDDL, Web-PDDL, ANML, and HDDL, plus Unified Planning runs and results. |
| `design` | Dictionary with `layouts[]` and `themes[]` | Proposed or accepted design system, layout, and theme data. |
| `platform` | Dictionary with `software[]` and `hardware[]` | Proposed or accepted software and hardware platform elements. |

Add optional candidate metadata fields to requirement and element item shapes where they do not already exist: `status`, `origin`, `confidence`, `rationale`, and `evidence`. Map each field to an existing ontology term or an `llm:` term.

The Laurus index is derived data. Do not add a project JSON section for it. Store index metadata and schema-association runs in the `urn:se-design:graph:search` named graph in `provenance.ttl`. Proposed associated instances live in the normal project store.

### 11.2 CLI additions

| Command | Purpose |
| --- | --- |
| `require (--text TEXT or --file FILE) [--scope PATH] [--title TITLE] [--language LANG] [--split paragraphs]` | Store one or more natural-language requirement inputs. |
| `plan generate --scope PATH --goal TEXT --output FILE` | Generate delivery plan Markdown with Agno `generate_text` and no `output_schema=`. |
| `plan decode --input FILE [--replace] [--associate]` | Parse delivery plan Markdown into validated `plan:Plan` RDF. With `--associate`, add search-mode ontology associations. |
| `plan render --plan ID [--output FILE]` | Render stored delivery plan RDF as canonical Markdown with node markers. |
| `plan import --format pddl, web-pddl, anml, or hddl [--domain FILE] [--problem FILE] [--input FILE...] [--name NAME]` | Import a source planning model into validated portable `plan:` RDF and keep source digests. |
| `plan export --problem ID --format pddl, web-pddl, anml, or hddl --output PATH [--ontology-only]` | Export a portable planning model through Unified Planning or the Web-PDDL bridge. Fail on unsupported constructs. |
| `plan solve --problem ID [--engine NAME] [--anytime] [--output FILE]` | Solve with Unified Planning `OneshotPlanner` or `AnytimePlanner`. Store a `plan:PlanningRun` and `plan:PlanResult`. |
| `plan validate --problem ID --result ID [--engine NAME]` | Validate a stored plan with Unified Planning `PlanValidator` and store the validation result. |
| `ontology index [--rebuild] [--index PATH]` | Build or refresh the Laurus hybrid index of the full ontology and project schema. |
| `ontology search QUERY [--section KEY] [--section-path PATH] [--module NAME] [--kind KIND] [--limit N] [--json]` | Run hybrid ontology search with optional section attributes. |
| `llm analyze --scope PATH --output FILE` | Build the Markdown packet and generate analysis Markdown with no `output_schema=`. |
| `llm extract --analysis FILE --scope PATH [--replace-proposals]` | Call Agno with `output_schema=` and save validated candidate RDF. |
| `llm associate --input FILE --scope PATH [--section KEY] [--section-path PATH] [--json]` | Decode free-form LLM output with the `ontology-search` association mode and save proposed RDF links with provenance. |
| `llm trace [--resource IRI] [--json]` | Inspect prompt, run, output, tool, extraction, and schema-association provenance. |

All commands accept `--project`. Data errors return exit code 2 and leave existing design files intact. `llm analyze` and `llm extract` call Agno. `llm associate` does not call an LLM; it reads existing output and calls Laurus and the fixed embedding model only. PDDL, ANML, and HDDL import or export, solve, and validation need the `planning` extra. `ontology index`, `ontology search`, `llm associate`, and `plan decode --associate` need the `search` extra. The portable schema, Web-PDDL ontology bridge, structured extraction, delivery plan Markdown, normal plan decode, and deterministic build do not need Laurus. `build` gains no new LLM, planning-engine, or search dependency.

### 11.3 Files and named graphs

A project with LLM or planning features adds:

```text
<project>/
  project.json
  instances.ttl
  provenance.ttl          PROV-O, prompt arrays, messages, tools, runs, outputs, planning runs
  llm/
    analysis/             Markdown analysis packets and analysis outputs
    plans/                Raw generated plan Markdown
  planning/
    sources/              Imported PDDL, Web-PDDL, ANML, or HDDL files
    plans/                Exported or solved plan files
  .se-design/
    search/
      ontology-index/
        schema.toml       Laurus schema
        store/            Laurus index data
        manifest.json     Ontology digest, model identity, counts, and filter fields
  design/                 Generated design specification, unchanged output contract
```

`provenance.ttl` uses named graphs for `urn:se-design:graph:prompts`, `urn:se-design:graph:runs`, `urn:se-design:graph:outputs`, `urn:se-design:graph:candidates`, `urn:se-design:graph:planning`, and `urn:se-design:graph:search`. Portable domains, problems, and results live in the project store. Planning runs, source digests, engine versions, and links to imported files live in the `urn:se-design:graph:planning` graph. Search index metadata, association runs, search queries, and search results live in the `urn:se-design:graph:search` graph. Associated proposals live in the normal project store. The provenance file links to project instance IRIs.

### 11.4 Determinism and integrity

- `build` reads only stored project RDF, templates, and stored provenance values. It never calls Agno or a model. It never imports Unified Planning or starts a planning engine. It never imports Laurus, opens a search index, or runs an embedding model.
- Two builds from the same files produce equal Markdown and manifest bytes.
- Generation and planning timestamps, provider IDs, engine names, and engine versions live in provenance and do not appear in Markdown unless a template selects them.
- Message arrays, schemas, prompts, and outputs keep stable content-addressed IRIs.
- LLM and planning commands use the same validation, atomic save, and cleanup rules as other data commands. A failed call, failed import, failed export, or failed solve cannot corrupt `instances.ttl` or previous design output.
- Planning conversion uses ordered RDF lists, stable source symbols, and canonical problem digests. Feature gaps fail with a list of unsupported constructs. Do not write lossy PDDL, Web-PDDL, ANML, or HDDL files.
- Unified Planning conversion checks types, references, intervals, task networks, and `ProblemKind`. A writer or engine that cannot support a used feature stops the operation before output.
- Search index builds use fixed document IDs, field values, section attributes, and manifest content. Laurus segment bytes are implementation details of the engine and are not part of the deterministic build contract. The manifest records the ontology digest and model identity.
- The embedding model name, revision, and dimension are fixed per index. A model change requires a full rebuild. Do not mix vectors from different models. If the model cannot load, the operation fails with a clear error.
- Search-mode association is atomic. A failed query, failed validation, or Laurus error leaves `instances.ttl` and accepted RDF unchanged. Association writes only proposed candidates and provenance. For free-form text, proposed candidates attach to the project resource with `llm:hasCandidate`; for plan decode, plan nodes receive `plan:mapsTo` and association metadata while existing accepted RDF stays unchanged.
- Ontology additions for `llm:` and `plan:` need labels, comments, domains, ranges, and SHACL shapes. Include the search metadata and association terms. Rebuild RDF, SKOS, and examples with `python3 tools/build_ontology.py`. `python3 -m se_ontology_lib verify` must pass.
- Packaged copies of the project-spec scheme and template graph must match their source files, as in the existing template system.
- Logs, secrets, and full hidden reasoning must not enter rendered specifications. Store only the messages needed for the recorded call, with configured redaction.

## 12. End-to-end example

A complete flow for a new project is:

1. `se-design require --scope project --text "Users must create tasks with a title."`  
   Stores `llm:RequirementInput` with ULID and intake provenance.
2. `se-design llm analyze --scope project --output llm/analysis/overview.md`  
   Builds the Markdown design packet, records it as `llm:DesignAnalysisPacket`, calls Agno `generate_text` with no `output_schema=`, and saves analysis Markdown with a `GenerationRun` and `TextOutput`.
3. `se-design llm extract --analysis llm/analysis/overview.md --scope project`  
   Calls Agno `extract_structured` with `output_schema=DesignAnalysisExtraction`, validates the Pydantic result, and converts requirements, design elements, layouts, themes, and platform candidates into RDF with proposal status and provenance links.
4. `se-design plan generate --scope project --goal "Deliver the task manager." --output llm/plans/delivery-plan.md`  
   Generates plan Markdown through Agno without `output_schema=`.
5. `se-design plan decode --input llm/plans/delivery-plan.md`  
   Parses the Markdown, assigns ULIDs, validates the plan tree, and stores it under `plans`.
6. `se-design plan import --format pddl --domain planning/sources/domain.pddl --problem planning/sources/problem.pddl`  
   Imports a formal planning model into portable `plan:` RDF. Then `se-design plan solve --problem <id>` calls Unified Planning through the adapter and stores a `plan:PlanningRun` and `plan:PlanResult`. `se-design plan export --problem <id> --format hddl --output planning/plans/task-manager.hddl` writes a format file only when all used features are supported. None of these steps calls an LLM.
7. `se-design build --project .`  
   Renders project data, requirement inputs, proposed design and platform entries, delivery plans, and stored planning results from RDF. The build is deterministic and makes no LLM or planning-engine call.

Search-mode association uses the same generated plan without a new LLM call:

```bash
se-design ontology index --project .
se-design ontology search --project . "shared task step" --section plan --section-path plan.delivery --json
se-design llm associate --project . --input llm/plans/delivery-plan.md --scope plans
```

The search returns ontology candidates from the allowed section. The association run records the matched terms, queries, scores, ranks, and proposed links. Unmatched or ambiguous text stays in the review output. Structured `llm extract` still uses `output_schema=` and does not need the Laurus index.

The stored prompt arrays for the analysis and extraction steps share duplicate system prompt messages. When an extraction retries with an added correction message, the new message array appends one message to the prior array state and reuses the shared prefix and unchanged messages.

## 13. References

- PDDL: McDermott, D. et al. *PDDL — The Planning Domain Definition Language, Version 1.2*, 1998; Fox, M. and Long, D. *PDDL2.1: An Extension to PDDL for Expressing Temporal Planning Domains*, 2003.
- Web-PDDL: Dou, D. *The Formal Syntax and Semantics of Web-PDDL*, University of Oregon. https://ix.cs.uoregon.edu/~dou/research/papers/web-pddl.pdf
- ANML: Smith, D. E., Frank, J., and Cushing, W. *The ANML Language*, KEPS 2008.
- HDDL: Höller, D. et al. *HDDL: An Extension to PDDL for Expressing Hierarchical Planning Problems*, AAAI 2020. https://doi.org/10.1609/aaai.v34i06.6542
- Unified Planning: Micheli, A. et al. *Unified Planning: Modeling, manipulating and solving AI planning problems in Python*, SoftwareX 29 (2025) 102012. https://doi.org/10.1016/j.softx.2024.102012
- Unified Planning library and I/O support: https://github.com/aiplan4eu/unified-planning and https://unified-planning.readthedocs.io/en/latest/interoperability.html
- Laurus search engine: documentation https://mosuka.github.io/laurus/ and repository https://github.com/mosuka/laurus
- Laurus Python bindings: https://mosuka.github.io/laurus/laurus-python.html and https://github.com/mosuka/laurus/tree/main/laurus-python
- Embedding model: `sentence-transformers/all-MiniLM-L6-v2`, https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2
