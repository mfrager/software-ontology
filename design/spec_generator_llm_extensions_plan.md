# Implementation Plan — LLM, Provenance, and Plan Extensions

This plan implements `design/spec_generator_llm_extensions.md` in five sequential phases. Each phase ends with a gate. Do not start the next phase until the gate passes. Start each phase with a short audit of the existing `se_design` package against that phase's scope.

## Cross-cutting rules

These rules apply to every phase.

- `rdflib` stays the only core runtime dependency. Agno is an optional `llm` extra, DSPy execution is an optional `dspy` extra, Unified Planning is an optional `planning` extra, and Laurus is an optional `search` extra.
- Agno is the only Python LLM interface. Every model call goes through the internal adapter module.
- `output_schema=` is passed only for structured RDF extraction DTOs. Text and Markdown calls never pass `output_schema=`.
- The LLM never writes Turtle or mutates RDF. A deterministic converter validates data and writes RDF through the normal validation and atomic save path.
- Project instances keep lowercase ULIDs. Immutable exchange content uses `urn:se-design:llm:<kind>:<sha256>` with canonical JSON digests.
- Every mutation validates before write and uses a temporary file and atomic replace. A failed operation leaves prior project files and design output unchanged. Data errors return exit code 2 with `error: ...` on standard error.
- `build` stays deterministic. It never calls an LLM, imports Unified Planning or Laurus, opens a search index, or runs an embedding model.
- All commands accept `--project`. Readable and `--json` output follow the existing CLI conventions.
- Ontology RDF, SHACL shapes, SKOS schemes, and examples must pass `python3 -m se_ontology_lib verify` after any ontology change. Run `python3 tools/build_ontology.py` to regenerate artifacts.
- Do not commit, push, tag, or release unless the user asks.

## Phase summary

| Phase | Focus | Main result |
| --- | --- | --- |
| 1 | Namespaces, ontology terms, and project schema | Validated `llm:` and `plan:` vocabulary and new project sections |
| 2 | Requirement input, provenance, and Agno adapter | Controlled LLM calls with full PROV-O provenance and content reuse |
| 3 | Design analysis and structured extraction | Proposed design, platform, and requirement RDF from Markdown analysis |
| 4 | Portable planning model, Unified Planning, and plan Markdown | Format-compatible planning RDF, solver runs, and plan round-trip |
| 5 | Laurus ontology search, schema association, and release | Hybrid ontology search, search-mode association, tests, packaging, and docs |

---

## Phase 1 — Namespaces, ontology terms, and project schema

**Goal:** Add the vocabulary and schema contract that all later phases use, without LLM, planning-engine, or search dependencies.

### Scope and tasks

1. **Vocabulary foundation**
   - Define the `llm:` (`https://schema.example.org/se/llm#`) and `plan:` (`https://schema.example.org/se/plan#`) namespaces in the ontology source specification.
   - Add every class, object property, and datatype property listed in design Sections 6.2, 7.2–7.6, 8.1, 8.3, 10.1, and 10.3 with labels, comments, domains, and ranges.
   - Reuse `prov:`, `search:`, `ai:`, `evolution:`, `core:`, and `provenance:` terms where the design names them. Do not duplicate an existing term.
   - Add SHACL shapes for the portable planning model restrictions in Section 8.1 and the delivery plan restrictions in Section 8.3.
   - Confirm that added terms resolve through the ontology and SKOS schemes.

2. **Project schema additions**
   - Add top-level sections to `skos/project-spec-scheme.ttl` and raise its version: `requirementInputs`, `plans` (array with recursive items), `planning` (`domains[]`, `problems[]`, `runs[]`, `results[]`), `design` (`layouts[]`, `themes[]`), and `platform` (`software[]`, `hardware[]`).
   - Add optional candidate metadata fields to requirement and element item shapes where they are missing: `status`, `origin`, `confidence`, `rationale`, and `evidence`.
   - Map each field to an existing ontology term or an `llm:` term.
   - Confirm that the schema loader handles the recursive `plans.items` and `plans.items.children` shapes and the nested `planning` arrays.

3. **Shared helpers**
   - Add a canonical JSON and SHA-256 digest helper for content-addressed IRIs.
   - Add deterministic RDF list helpers that reuse existing ordered list handling.
   - Keep the ULID helper as the only source of project instance IDs.

4. **Optional dependency declarations**
   - Declare the `llm`, `dspy`, `planning`, and `search` extras in `pyproject.toml`.
   - Keep imports of optional packages inside the modules that need them, so the core CLI loads without those extras.

### Deliverables

- Ontology additions, SHACL shapes, regenerated RDF/SKOS/examples, and updated project-spec scheme.
- Digest helper and its tests.
- Updated `pyproject.toml` extras.

### Gate criteria

- `python3 tools/build_ontology.py` and `python3 -m se_ontology_lib verify` pass with zero errors.
- Every new scheme section loads and validates, including recursive plan items.
- The core CLI still installs and runs with `rdflib` only.

---

## Phase 2 — Requirement input, provenance storage, and Agno adapter

**Goal:** Store natural-language requirements and make every LLM call produce a durable, content-addressed provenance chain.

### Scope and tasks

1. **Requirement input**
   - Implement `se-design require` with `--text` or `--file`, `--scope`, `--title`, `--language`, and `--split paragraphs`.
   - Resolve and validate the scope target before writing. Store the raw text verbatim as `llm:RequirementInput` with `llm:inputText`, `llm:inputLanguage`, scope links, and `llm:proposalStatus "received"`.
   - Record an intake provenance activity with source file name and text digest.
   - Add `llm:RequirementInput` conversion to and from the `requirementInputs` JSON section.

2. **Provenance store**
   - Implement `<project>/provenance.ttl` with the named graphs `prompts`, `runs`, `outputs`, `candidates`, `planning`, and `search`.
   - Implement immutable content-addressed resources with `urn:se-design:llm:<kind>:<sha256>` IRIs for messages, message arrays, tool specs, tool calls, tool results, schemas, outputs, and prompts.
   - Implement message-array prefix sharing with `llm:parentArray`, `llm:appendedMessages`, `llm:baseMessages`, and `llm:messageCount`. Validate cycles, parent digests, list order, and counts.
   - Confirm that Turtle serialization writes equal resources once.

3. **Agno adapter**
   - Add `se_design/llm/agno_adapter.py` with `generate_text` and `extract_structured`.
   - Capture messages, tool specs, tool calls, tool results, token usage, finish reason, model identity, and provider request ID.
   - Redact configured secret patterns before content is saved. Keep API keys out of RDF, Markdown, and logs.
   - Create an `llm:GenerationRun`, `llm:PromptInput`, and output entity around every call.
   - On missing Agno or model, return exit code 2 with no data change. On validation failure, record a failed run and write no candidate RDF.

4. **Trace command**
   - Implement `llm trace` with `--resource` and `--json` to inspect prompt, run, output, tool, and extraction provenance.

5. **Tests**
   - Content-identity tests: equal messages and shared prefixes reuse nodes; changed semantic fields create new nodes.
   - Adapter tests with a stub model for text, tool calls, and structured output.
   - Requirement input tests for text, file, paragraph split, scope errors, and verbatim storage.

### Deliverables

- Working `require` and `llm trace` commands.
- Provenance writer and content-addressing module.
- Agno adapter with redaction and failure handling.
- Provenance and intake tests.

### Gate criteria

- Repeated prompts share message and array nodes in `provenance.ttl`.
- A failed LLM call or failed validation leaves `instances.ttl` and design output unchanged.
- A generated text output links back through the run to the exact prompt input, message array, and model.
- Requirement text is stored and exported without modification.

---

## Phase 3 — Design analysis and structured RDF extraction

**Goal:** Analyze the design schema as Markdown, extract proposed candidates through `output_schema=`, and template them into the design specification.

### Scope and tasks

1. **Analysis packet**
   - Build the Markdown packet deterministically from the project and project-spec scheme for a project or part scope.
   - Include the allowed schema tree, current values, existing requirement inputs, open questions, and a stable packet header with packet digest.
   - Save the packet as `llm:DesignAnalysisPacket` with a link to the scope resource.

2. **Two-step analysis**
   - Implement `llm analyze` to call `generate_text` with no `output_schema=`, save Markdown under `<project>/llm/analysis/`, and record a `GenerationRun` and `TextOutput`.
   - Define the Pydantic DTO `DesignAnalysisExtraction` and category candidate models from Section 9.2.
   - Implement `llm extract` to call `extract_structured` with `output_schema=DesignAnalysisExtraction`, record a `StructuredOutputResult`, and save nothing on validation failure.

3. **Deterministic converter**
   - Map each candidate group to its target section and RDF class using the fixed table in Section 9.3.
   - Assign lowercase ULIDs, set `llm:proposalStatus "proposed"`, and add provenance links and candidate metadata.
   - Resolve `ref` values and detect duplicate candidates and duplicate matches against existing data. Never merge proposals silently.

4. **Validation and lifecycle**
   - Validate scope containment, allowed mappings, references, ULIDs, and hardware value types before saving.
   - Keep rejected candidates until explicit removal. Never change `proposed` to `accepted` automatically.

5. **Templates**
   - Add the "Requirement Inputs", "Design", and "Platform" sections and candidate status bullets to the default template set.
   - Add a compact "Generated by" provenance block from stored RDF values.
   - Add template conditions for all, accepted, and proposed items. Keep omission and ordering rules unchanged.

6. **Tests**
   - Packet snapshot and digest stability tests.
   - Extraction tests with a stub structured model for all six candidate groups, invalid DTO, duplicate candidates, and out-of-scope candidates.
   - Deterministic build tests with proposals present and with accepted-only filtering.

### Deliverables

- Working `llm analyze` and `llm extract` commands.
- Pydantic DTOs, converter, and validation.
- Updated default templates and snapshot tests.

### Gate criteria

- Step 1 uses no `output_schema=`; Step 2 uses `output_schema=DesignAnalysisExtraction`.
- Extracted candidates are stored as typed RDF with proposal status and full provenance links.
- Existing accepted data is never overwritten by extraction.
- `build` renders proposal and accepted views deterministically with no LLM call.

---

## Phase 4 — Portable planning model, Unified Planning, and plan Markdown

**Goal:** Represent plans in a portable RDF/OWL model, import and export PDDL, Web-PDDL, ANML, and HDDL, solve through Unified Planning, and round-trip delivery plans through Markdown.

### Scope and tasks

1. **Portable planning codec**
   - Implement the `planning` and `plans` JSON-to-RDF codecs for the classes and properties in Sections 8.1 and 8.3.
   - Validate the portable model rules: domain reference, acyclic types, expression lists, timing scope, task network links, result consistency, and computed `plan:usesFeature`.
   - Preserve source symbols, namespaces, format, and digest.
   - Compute the canonical problem digest.

2. **Unified Planning adapter**
   - Map the portable model to Unified Planning objects as in the Section 8.2 table.
   - Implement problem-kind detection and engine selection, with `--engine` override and a clear error when no engine supports the kind.
   - Implement `plan solve` with `OneshotPlanner` and `AnytimePlanner`, and `plan validate` with `PlanValidator`. Add compiler and simulator modes behind the adapter.
   - Record each run as `plan:PlanningRun` with engine, versions, timing, and problem digest. Store runs in the `urn:se-design:graph:planning` graph.
   - Store runs and results for solved, unsolvable, timeout, invalid, and failed states. Never store a partial result as valid.

3. **Format import and export**
   - Implement PDDL and HDDL import and export through Unified Planning `PDDLReader` and `PDDLWriter`, and ANML through `ANMLReader` and `ANMLWriter`.
   - Implement the deterministic Web-PDDL bridge for namespaces, `:extends`, multiple inheritance, type equality, predicates, functions, constants, axioms, facts, and queries.
   - Check every used construct against the target format before writing. Fail with a list of unsupported constructs. Support the explicit `--ontology-only` Web-PDDL option with recorded omitted features.
   - Keep sources under `<project>/planning/sources/` with digests and exported plans under `<project>/planning/plans/`.
   - Implement `plan import` and `plan export`.

4. **Delivery plan Markdown**
   - Implement the canonical grammar parser and renderer from Section 8.5, including `plan-node` ULID comments and note preservation.
   - Implement `plan generate` with `generate_text` and no `output_schema=`. Write raw Markdown under `<project>/llm/plans/` with provenance.
   - Implement `plan decode` with `--replace` and `plan render`. Assign ULIDs at decode only when comments are absent. Report line and column errors on malformed input.
   - Implement the deterministic converter from a solved `plan:PlanResult` to a read-only delivery plan tree.

5. **Templates**
   - Add "Plans" and "Planning" template families and sections from Section 8.4 with six-level heading cap and stored-order rendering.

6. **Tests**
   - Codec round-trip tests and portable-model validation failures.
   - Format import/export tests for each format, including unsupported-feature failures and the Web-PDDL bridge.
   - Solver adapter tests with a stub engine interface, and optional integration tests when Unified Planning is installed.
   - Plan Markdown round-trip tests for nested, reordered, and malformed inputs.
   - Determinism tests: build never imports Unified Planning.

### Deliverables

- Working `plan import`, `plan export`, `plan solve`, `plan validate`, `plan generate`, `plan decode`, and `plan render` commands.
- Portable planning codec, Unified Planning adapter, and Web-PDDL bridge.
- Plan templates and tests.

### Gate criteria

- Portable planning RDF imports and re-exports each format without semantic loss, and fails clearly on unsupported constructs.
- A solved result converts to a delivery plan tree and renders deterministically.
- Canonical plan Markdown decodes to the same plan tree with the same node ULIDs.
- `plan generate` uses no `output_schema=`; `build` starts no solver and imports no Unified Planning.

---

## Phase 5 — Laurus ontology search, schema association, and release

**Goal:** Add Laurus hybrid search over the full ontology, associate free-form LLM output with schema terms, and finish tests, packaging, and documentation.

### Scope and tasks

1. **Ontology index**
   - Add the `se_design/search/` adapter over the `laurus` Python package.
   - Build the schema from Section 10.1 with section attributes (`sectionKey`, `sectionPath`, `sectionLabel`, `module`, `schemaScope`, `termKind`) using the exact-match `keyword` analyzer and multi-valued fields.
   - Register the `candle_bert` embedder for `sentence-transformers/all-MiniLM-L6-v2` and the 384-dimension cosine `description_vec` HNSW field.
   - Index one document per ontology term and schema section with stable IDs. Use the deterministic fallback description when a description is absent.
   - Write to a temporary sibling directory, commit, validate the manifest, and replace the old index. Store the manifest with ontology digest, model identity, fields, and counts.
   - Implement `ontology index` with `--rebuild` and `--index`. Fail with exit code 2 if Laurus or the model is unavailable.

2. **Hybrid search**
   - Implement the weighted lexical query and `VectorTextQuery`, fused with `RRF(k=60)` by default, and apply optional section filters with AND rules.
   - Reject filter fields that are not indexed section attributes or `termKind`.
   - Sort results by score, then IRI. Implement `ontology search` with all flags and `--json`.
   - Record index metadata as `search:SearchIndex` in the `urn:se-design:graph:search` graph.

3. **Schema association**
   - Implement the unit splitter for Markdown headings, labeled bullets, list items, table rows, and paragraphs. Reuse the plan grammar for plan Markdown.
   - Resolve the target schema from scope into filter attributes. Search classes for node titles and properties for field labels.
   - Apply the match decision rules: exact match, or one valid candidate above the relative margin; otherwise `ambiguous` or `unmatched`. Never apply an absolute score threshold to RRF results.
   - Write proposed matches and links, including `plan:mapsTo` for plan nodes, and preserve unmatched text as notes or review items.
   - Record one `llm:SchemaAssociationRun` with queries, results, filters, fusion, and model. Add `llm associate` and the `--associate` option on `plan decode`.
   - Keep association modes explicit and make no LLM call during association.

4. **Verification suite**
   - Tests for index build, rebuild, manifest validation, and failure recovery.
   - Search tests for filters, tie ordering, and fusion; stub the Laurus layer for tests that do not need the native package, and add optional integration tests.
   - Association tests for exact, margin, ambiguous, unmatched, out-of-scope, and `--associate` plan decode.
   - Determinism and atomicity tests across all new commands.

5. **Packaging and documentation**
   - Ensure optional extras import lazily and the core tool works without them.
   - Bundle any packaged copies of the scheme and template graph needed by the new sections.
   - Update `design/spec_generator_overview.md`, `skos/README.md`, and CLI usage for all new commands, exit codes, file layout, and named graphs.
   - Update `design/spec_generator_llm_extensions.md` if behavior changes during implementation.

6. **Release gate**
   - All tests pass, and ontology verification passes with zero errors.
   - Two builds from the same files produce byte-identical output, with no LLM, planning, or search side effects.
   - Run the end-to-end example from Section 12 in a sample project where the optional dependencies are installed, and record what was actually run.
   - Tag or release only after the user asks.

### Deliverables

- Working `ontology index`, `ontology search`, `llm associate`, and `plan decode --associate`.
- Search and association provenance in the `search` named graph.
- Complete test suite, updated documentation, and verified packaging.

### Gate criteria

- Index build, rebuild, and failure leave the previous index usable.
- Hybrid search honors optional section filters and returns stable ordered results.
- Association writes only proposed candidates and provenance, and leaves accepted RDF unchanged.
- `build` never imports Laurus, opens an index, or runs an embedding model.
- The full Section 12 flow and all documented commands work as documented in the sample project.
