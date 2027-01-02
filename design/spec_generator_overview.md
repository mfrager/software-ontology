# Design Specification Generator — Overview Design

**Status:** Overview design for the `se-design` program and CLI  
**Scope:** Project bootstrap, RDF-backed project data, JSON exchange, SKOS-guided tree editing, explicit modularity, recursive fine-grained hierarchies, large-project output, and deterministic Markdown design-spec generation

## 1. Purpose

`se-design` turns project design data into a detailed Markdown design specification that a coding agent can use to build an application. The project data is stored as RDF instances that use the Software Engineering Knowledge Ontology. The CLI creates projects, edits project data elements, converts between JSON and RDF, and renders the specification into `<project>/design/`.

This document is an overview of the design. It describes responsibilities, data flow, contracts, and extension points. It is not a step-by-step implementation plan.

## 2. Design goals

- **Deterministic output.** The same RDF project data and the same SKOS tree produce the same Markdown bytes. Generated text contains no timestamps, random identifiers, or unordered graph iteration.
- **RDF is the source of truth.** Each project keeps its design instances in `instances.ttl`. Project metadata lives in `project.json`.
- **JSON at the CLI boundary.** JSON is the input and output format for data operations. JSON is projected from RDF, and RDF is generated from JSON, with a lossless round trip for supported tree data.
- **Tree-aware editing.** The CLI reads a SKOS concept scheme that defines the project-spec tree. It uses this tree for validation, path resolution, listing, array handling, and rendering order.
- **Dictionary and array nodes.** The tree supports dictionary nodes (JSON objects), array nodes (ordered JSON arrays), and value nodes (scalars). Arrays can hold scalar values or resource dictionaries, including nested arrays.
- **Lowercase ULID instance identifiers.** Every project data instance uses a 26-character lowercase Crockford Base32 ULID as its `id`. Names, titles, slugs, and file names remain readable. Cross-references use target ULIDs.
- **Ontology reuse.** Project elements use ontology classes and properties. Gaps found during review are added to the ontology design instead of being hidden in the tool.
- **Explicit modularity when used.** Modules are optional. When a project defines modules, each module has an identifier, responsibility, public interface, allowed dependencies, owned data, and optional nested submodules. Validation checks module identifiers, dependency targets, and dependency cycles.
- **Fine-grained hierarchy.** The `elements` section is a recursive tree of design elements with any depth. Each element can hold a kind, summary, description, status, priority, owner, tags, references, key-value details, and sub-elements. Modules also nest recursively through `submodules`.
- **Large-project support.** Array listings support offset and limit paging. Hierarchical validation uses iterative traversal. The renderer switches to a multi-document layout for large projects and chunks large top-level arrays into ordered part files.
- **LLM-ready document.** The Markdown document or document set gives a coding agent a stable contract: project metadata, goals, requirements, modules, hierarchical design elements, architecture, domain rules, data model, APIs, events, workflows, UI views, security, quality, tests, deployment, bootstrap, application build, open questions, and glossary.

## 3. Ontology review

### 3.1 Existing entities reused by this design

The current ontology already covers the core objects needed by the tool:

| Need | Existing ontology term |
| --- | --- |
| Project | `delivery:Project` |
| Project work and delivery | `delivery:WorkItem`, `delivery:Milestone`, `delivery:Team` |
| Specification object | `core:Specification`, `core:KnowledgeObject` |
| Generic build | `devops:Build`, `devops:Pipeline`, `devops:QualityGate` |
| Documentation artifact | `documentation:DocumentationArtifact` |
| Requirements and acceptance | `requirement:Requirement`, `requirement:AcceptanceCriterion`, `requirement:Goal` |
| Architecture and decisions | `architecture:Architecture`, `architecture:Subsystem`, `architecture:Module`, `architecture:ArchitecturalDecision` |
| Domain, data, API, UI, security, quality, tests, deployment | `domain:BusinessDomain`, `data:DomainModel`, `api:Endpoint`, `ui:View`, `security:SecurityPolicy`, `quality:QualityProfile`, `test:TestSuite`, `deploy:DeploymentPlan` |
| Classification and descriptions | `skos:Concept`, `skos:ConceptScheme`, `core:label`, `core:description` |

### 3.2 Gaps and additions

The review found no dedicated entity for **project bootstrap** and no build type for **building a design specification**. `devops:Build` describes a general build operation and result, but it does not say that the build turns project ontology instances into a design document. `delivery:Project` has no bootstrap link and no generated design-specification link.

The ontology design now adds these terms:

| Term | Kind | Purpose |
| --- | --- | --- |
| `delivery:ProjectBootstrap` | Class, `core:Specification` | Inputs, steps, and checks that initialize a project workspace. |
| `delivery:BootstrapStep` | Class, `core:KnowledgeObject` | One ordered bootstrap action. |
| `delivery:DesignSpecification` | Class, `core:Specification` | Generated design specification for a project. |
| `delivery:hasBootstrap` | Object property | Links a project to its bootstrap plan. |
| `delivery:hasBootstrapStep` | Object property | Links a bootstrap plan to its steps. |
| `delivery:bootstrapOrder` | Datatype property | Step order. |
| `delivery:bootstrapCommand` | Datatype property | Command or action for a step. |
| `delivery:bootstrapPrerequisite` | Datatype property | Required condition or tool before bootstrap. |
| `delivery:bootstrapVerification` | Datatype property | Check that proves bootstrap succeeded. |
| `delivery:hasDesignSpecification` | Object property | Links a project to its design specification. |
| `delivery:specFormat` | Datatype property | Output format, such as Markdown. |
| `delivery:specOutputPath` | Datatype property | Output path relative to the project. |
| `devops:SpecBuild` | Class, `devops:Build` | Build of a design specification from project ontology instances. |
| `devops:hasSpecBuild` | Object property | Links a project to its specification build configuration. |
| `devops:buildToolchain` | Datatype property | Toolchain used to build the specification. |
| `devops:buildCommand` | Datatype property | Build command; repeatable as an ordered list. |
| `devops:buildOutputPath` | Datatype property | Build output path relative to the project. |
| `delivery:DesignElement` | Class, `core:KnowledgeObject` | Node in a recursive, fine-grained project design hierarchy. |
| `delivery:ElementDetail` | Class, `core:KnowledgeObject` | Key-value detail on a design element. |
| `delivery:elementKind` | Datatype property | Kind of design element. |
| `delivery:elementStatus` | Datatype property | Status of a design element. |
| `delivery:elementPriority` | Datatype property | Priority of a design element. |
| `delivery:elementOwner` | Datatype property | Owner of a design element. |
| `delivery:elementTag` | Datatype property | Repeatable tag on a design element. |
| `delivery:elementReference` | Datatype property | Repeatable reference to a related element or artifact. |
| `delivery:hasElementDetail` | Object property | Links an element to its key-value details. |
| `delivery:hasChildElement` | Object property | Links an element to its child elements; subproperty of `core:composedOf`. |
| `architecture:publicInterface` | Datatype property | Public interface exposed by a module. |
| `architecture:dependsOnModule` | Datatype property | Repeatable module dependency target. |
| `architecture:ownedData` | Datatype property | Repeatable data entity or store owned by a module. |

Supporting field properties were also added where the current ontology had no direct property: `architecture:technology`, `architecture:decisionStatus`, `data:attributeType`, and `api:httpMethod`. `architecture:technology` now applies to both subsystems and modules.

These terms are documented in `design/ontology/66-delivery.md`, `design/ontology/75-devops.md`, `design/ontology/07-architecture.md`, `design/ontology/13-data.md`, and `design/ontology/17-api.md`. The generated RDF, SHACL shapes, examples, and ontology SKOS scheme were rebuilt from that specification.

### 3.3 Bootstrap and build in the tool lifecycle

- **Project bootstrap** is the `se-design init` operation. It creates the project directory, the project config, the RDF instance file, and the `design` output directory. The project specification tree also has a `bootstrap` section typed as `delivery:ProjectBootstrap`. That section tells a coding agent how to prepare the application workspace.
- **Specification build** is the `se-design build` operation. It reads the project RDF instances and writes the Markdown design document. The project tree has a `build` section typed as `devops:SpecBuild`. That section tells a coding agent how to build and test the application that it creates from the design.
- These two concepts are separate: the tool bootstraps a project, builds the specification document, and the document defines how the coding agent bootstraps and builds the target application.

## 4. System overview

`se_design` is a Python package with a CLI entry point and five internal responsibilities.

| Component | Responsibility |
| --- | --- |
| CLI | Parse commands, accept JSON payloads, print JSON results, and report errors with exit code 2. |
| SKOS schema loader (`se_design/schema.py`) | Load `skos/project-spec-scheme.ttl` into a tree of dictionary, array, and value nodes. Validate payloads against node kinds, keys, datatypes, required fields, and duplicate identities. |
| Project store (`se_design/project.py`) | Manage `project.json`, load and save `instances.ttl`, resolve tree paths, apply add, update, list, and remove operations, page array listings, and validate module and element hierarchies. |
| JSON/RDF converter (`se_design/rdfjson.py`) | Convert tree-shaped project JSON to an RDF graph using ontology classes and mapped properties, and project the graph back to JSON in schema order. |
| Renderer (`se_design/render.py`) | Load the active RDF template set, resolve composition, validate expressions and external files, and render deterministic Markdown. Document and section templates control title, header, footer, metadata placement, section order, output names, split mode, chunking, and index content. |
| Template loader (`se_design/templates.py`) | Load, validate, compose, and digest RDF template graphs and optional sandboxed Jinja2 files. Declarative templates need no optional dependency. |

The program does not depend on a database or a running service. It needs Python and `rdflib`. The existing `se_ontology_lib` integrity checks remain available for ontology and example validation.

## 5. Project directory contract

Each project has its own directory:

```text
<project>/
  project.json          project config: name, slug, base IRI, project IRI, file paths
  instances.ttl         canonical RDF instance graph for the design specification
  design/
    design-spec.md      default single-document output for small projects
    index.md            default entry point for split output; links every section and part
    sections/           default ordered section documents and large-array part documents
    manifest.json       generated document map, build mode, schema version, scale stats,
                        output ranges, template identity/version, graph/file digests,
                        and template warnings
```

The renderer chooses split mode for large projects. `design/manifest.json` records every generated document. The next build removes stale files listed in the old manifest before it writes the new document set.

`project.json` example:

```json
{
  "formatVersion": 1,
  "name": "Task Manager",
  "slug": "task-manager",
  "baseIri": "https://schema.example.org/projects/task-manager#",
  "projectIri": "https://schema.example.org/projects/task-manager#project",
  "rdfFile": "instances.ttl",
  "designDir": "design",
  "template": "templates/custom.ttl",
  "strictTemplates": false
}
```

`template` (or `templateSet`) selects a project-relative RDF template graph. `strictTemplates` (or `strict`) turns unused-template warnings into build errors. Without a template setting the packaged default template set is used.

The project IRI identifies the `delivery:Project` resource. A top-level section resource may use a readable path local name such as `architecture`, and RDF collection helper nodes use deterministic `list-...` names. Every project data instance with an `id` field uses a lowercase ULID as its RDF local name.

## 6. Project data model

### 6.1 RDF instances

`instances.ttl` contains one main project resource plus linked section resources. Each resource is typed with an ontology class. Scalar fields use ontology datatype properties; object links use ontology object properties or project-spec section links. Examples:

- Project metadata uses `delivery:Project` with `core:name`, `core:label`, `core:summary`, `core:description`, and `core:version`.
- Requirements use `requirement:Requirement` with `core:id`, `core:label`, `core:description`, `requirement:priority`, `requirement:mandatory`, `requirement:rationale`, `requirement:scope`, `requirement:acceptanceMethod`, and linked `requirement:AcceptanceCriterion` resources.
- Architecture uses `architecture:Architecture`, `architecture:Subsystem`, and `architecture:ArchitecturalDecision`.
- Modules use `architecture:Module` with `architecture:containsModule`, `architecture:publicInterface`, `architecture:dependsOnModule`, `architecture:ownedData`, and `architecture:technology`. A module can contain submodules at any depth.
- Fine-grained design elements use `delivery:DesignElement` and `delivery:ElementDetail` with `delivery:hasChildElement`, `delivery:hasElementDetail`, and the element datatype properties. Child elements form a recursive tree at any depth.
- Data uses `data:DomainModel`, `data:Entity`, `data:Attribute`, and `data:DataStore`.
- Bootstrap uses `delivery:ProjectBootstrap` and `delivery:BootstrapStep`; build uses `devops:SpecBuild`.
- Arrays are encoded as RDF collections under their mapped property, so array order survives a JSON to RDF to JSON round trip. Resource arrays contain resource IRIs; scalar arrays contain typed literals. The list nodes use deterministic project IRIs, not random blank-node labels.

The section-link properties `ps:hasGoals`, `ps:hasRequirements`, `ps:hasArchitecture`, `ps:hasData`, and the other `ps:has...` properties are declared in the project-spec scheme. They link the project resource to top-level sections without overloading one shared predicate. Inside sections, the design uses specific ontology properties where they exist, such as `requirement:hasAcceptanceCriterion`, `architecture:containsSubsystem`, `data:containsEntity`, and `deploy:hasEnvironment`.

### 6.2 JSON tree

JSON mirrors the SKOS tree:

```json
{
  "project": {
    "name": "Task Manager",
    "label": "Task Manager",
    "version": "1.0.0"
  },
  "requirements": [
    {
      "id": "01mb4pay0000014d2pf28aqkff",
      "title": "Create tasks",
      "description": "Users can create a task.",
      "priority": "high",
      "mandatory": true,
      "acceptanceCriteria": [
        {"description": "A valid task is saved."}
      ]
    }
  ],
  "modules": [
    {
      "id": "01mb4payz800026hb7h6gvsqr0",
      "name": "Billing",
      "responsibility": "Owns invoices and payments.",
      "publicInterface": "billing API and BillingEvents",
      "dependsOn": ["01mb4pb0xr0004asw9nf1xy092"],
      "ownedData": ["01mb4pb1x00005cy4tqkaf04hk", "01mb4pb2w80006f2dbsqk028t4"],
      "submodules": [
        {"id": "01mb4pazyg00038nkrkascvw0h", "name": "Invoicing", "dependsOn": ["01mb4pb0xr0004asw9nf1xy092"]}
      ]
    }
  ],
  "elements": [
    {
      "id": "01mb4pb3vg0007h6nwvvvh4d2n",
      "name": "Billing",
      "kind": "module",
      "details": [{"key": "owner", "value": "Payments team"}],
      "children": [
        {"id": "01mb4pb4tr0008kaydy0426hb6", "name": "Invoice", "kind": "entity", "children": []}
      ]
    }
  ],
  "build": {
    "toolchain": "Python 3.12, pytest",
    "commands": ["pip install -e .", "pytest"],
    "output": "build/"
  }
}
```

Dictionaries become JSON objects, arrays become JSON arrays, and values become strings, numbers, booleans, or strings with datatype semantics. Unknown fields and wrong types are rejected before the RDF graph is saved.

### 6.3 JSON/RDF conversion rules

- Dictionary nodes with `ps:rdfClass` become resources of that ontology class.
- Value nodes become literals with the datatype given by `ps:datatype`. Language-string values use English (`@en`).
- Array nodes become RDF collections under the property given by `ps:rdfProperty`. The collection order is the JSON array order.
- Identified resources use their lowercase ULID as the resource IRI local name. Non-identified resources and RDF list helper nodes use stable readable local names derived from the tree path, item name/title, and index.
- RDF to JSON follows schema order for fields and list order for arrays. Missing optional fields are omitted; present empty arrays remain empty arrays.
- Duplicate `id` or `name` values inside one array are rejected. Array items can be selected by identity or by numeric index.
- Resource IRIs for instances with an `id` use the lowercase ULID directly. Validation rejects uppercase ULIDs, wrong lengths, and characters outside Crockford Base32 (I, L, O, and U are excluded). The CLI generates a new lowercase ULID when an ingress payload omits an `id` for an identified resource. `build` never generates new IDs.
- Recursive shapes, such as `ElementItem.children` pointing back to `ElementItem` and `ModuleItem.submodules` pointing back to `ModuleItem`, convert to finite RDF trees because the JSON data is finite. The converter and path resolver handle any practical depth.

## 7. SKOS project-spec tree

`skos/project-spec-scheme.ttl` defines the tree for project data. It contains the concept scheme `ps:ProjectSpecScheme` and the root concept `ps:ProjectSpec`. The tree is independent of the ontology SKOS scheme, which classifies ontology terms.

Each concept describes one JSON node shape:

| Property | Meaning |
| --- | --- |
| `skos:prefLabel` | Human-readable field or section label used by listings and Markdown headings. |
| `skos:definition` | Short explanation used by the CLI tree view and by the generated document. |
| `skos:narrower` / `skos:broader` | Parent-child structure for dictionary nodes. |
| `ps:nodeKind` | `dictionary`, `array`, or `value`. |
| `ps:key` | JSON object key for a field. |
| `ps:order` | Stable order among sibling fields and sections. |
| `ps:required` | Field must be present in a full payload. |
| `ps:rdfClass` | Ontology class for a resource dictionary or array item. |
| `ps:rdfProperty` | Predicate that links the parent resource to this field or array. |
| `ps:datatype` | RDF datatype for a value node. |
| `ps:item` | Item shape of an array node. |

### 7.1 Node kinds

- **Dictionary node:** a JSON object with named child fields. A dictionary can represent a resource with an `rdf:class`, such as `architecture` or `bootstrap`, or a pure container.
- **Array node:** an ordered JSON array. Its `ps:item` points to either a value node (scalar list) or a dictionary node (resource list). Nested arrays are allowed, for example `requirements[].acceptanceCriteria[]`.
- **Value node:** a scalar value with a datatype, such as string, boolean, integer, decimal, language string, or duration.
- **Recursive shape:** an array item concept can point to itself through `ps:item`. The loader returns the same node object, tree views show a recursive reference marker, and data traversal stops at the finite JSON leaves.

### 7.2 Tree contents

The root has twenty fields: `project`, `goals`, `requirements`, `architecture`, `modules`, `elements`, `domain`, `data`, `apis`, `events`, `workflows`, `views`, `security`, `quality`, `tests`, `deployment`, `bootstrap`, `build`, `openQuestions`, and `glossary`. Nested dictionaries and arrays cover acceptance criteria, architecture components and decisions, domain rules, entities and attributes, data stores, workflow steps, view components, security controls, quality attributes, deployment environments, bootstrap steps, and build commands. `modules` and `elements` are recursive.

### 7.3 Instance identifiers

Every instance identifier is a lowercase ULID: a 26-character string from Crockford Base32, with pattern `^[0-7][0-9a-hjkmnp-tv-z]{25}$`. The first 10 characters encode a 48-bit Unix millisecond timestamp. The last 16 characters encode 80 random bits. The alphabet excludes `i`, `l`, `o`, and `u`.

- The `id` field of a module, element, requirement, decision, or other identified resource is the instance ID. Readable values stay in `name`, `title`, `label`, and similar fields.
- `dependsOn`, `ownedData`, and `references` store target instance IDs, not target names.
- The CLI generates a new lowercase ULID when an import or add payload omits an `id` for a resource that needs identity. Explicit IDs are validated and must already be lowercase ULIDs.
- Instance IDs are assigned once, never reused, and never derived from names or paths. Array order still controls display and build order; ULID sort order is not a substitute for array order.
- Existing data with readable IDs such as `FR-01`, `E-1`, or `billing` must be migrated with `se-design migrate` before it passes full validation. The migration maps each old ID to a new ULID, rewrites all reference fields, preserves the project base IRI and RDF list helper names, and fails without saving when a reference target has no mapping.

The CLI loads this scheme at runtime. It does not hard-code the field list. A change to the SKOS scheme changes the accepted paths, validation, listing, and Markdown section order together.

### 7.4 Modularity and fine-grained hierarchy

Modularity is optional but first-class when a project uses it. A module item has these fields: `id`, `name`, `responsibility`, `publicInterface`, `technology`, `dependsOn[]`, `ownedData[]`, and `submodules[]`. Submodules use the same shape, so a module tree can be several levels deep. Build validation checks that module identifiers are unique lowercase ULIDs across the project, every dependency names a known module, and the dependency graph has no cycle. Each `ownedData` value is either a known data entity or store ULID, or a non-empty external reference string.

The `elements` section is a general hierarchy for designs that need more detail than the named sections. An element has `id`, `name`, `kind`, `summary`, `description`, `status`, `priority`, `owner`, `tags[]`, `references[]`, `details[]`, and `children[]`. `details[]` holds key-value pairs. `children[]` repeats the element shape without a fixed depth limit. This lets a project model a design breakdown down to interfaces, fields, rules, test cases, tasks, or any other fine-grained unit. Element identifiers must be unique across the whole element tree. Element paths use repeated `children` selectors, for example `elements/01mb4pb3vg0007h6nwvvvh4d2n/children/01mb4pb4tr0008kaydy0426hb6/children/01mb4pb5t00009nf6z04ck8nkq`. A `references` value that is a lowercase ULID must name a known project instance. Other non-empty strings are free-form external references.

### 7.5 Tree-aware path syntax

Paths use slash-separated keys. An array consumes the next segment as either an item identity or a zero-based index:

```text
project/version
requirements
requirements/01mb4pay0000014d2pf28aqkff
requirements/01mb4pay0000014d2pf28aqkff/acceptanceCriteria/1
architecture/components/API
build/commands/0
```

The tree loader checks node kinds and keys. The resolver separates dictionary fields from array items, so the CLI knows how to add, update, list, or remove each target.

## 8. CLI design

The entry point is `se-design` (or `python3 -m se_design`). Commands that operate on a project accept `--project <dir>`; the default is the current directory.

| Command | Purpose |
| --- | --- |
| `init <dir> [--name NAME] [--slug SLUG] [--label LABEL]` | Bootstrap a project directory, `project.json`, `instances.ttl`, and `design/`. Prints a JSON report. |
| `tree [--path PATH] [--json]` | Show the SKOS project-spec tree, or a subtree. The CLI reads this tree from the scheme file. |
| `add <path> --json PAYLOAD [--replace]` | Add an array item, a dictionary element, or a scalar value. Prints JSON. |
| `update <path> --json PAYLOAD [--replace]` | Deep-merge a dictionary payload, replace an array, or replace a scalar. Prints JSON. |
| `list [path] [--offset N] [--limit N] [--values] [--json]` | List sections, array items, or fields at a tree path. For arrays, `--offset` and `--limit` page large collections. JSON output includes total count, offset, limit, returned count, identity fields, and summaries. `--values` also returns full item values. |
| `remove <path>` | Remove an array item or a field. Prints JSON with the removed value. |
| `import --json PAYLOAD` | Replace all project data from a JSON document. |
| `export [--output FILE]` | Project RDF data to JSON. |
| `convert --from json|rdf --to rdf|json [--input FILE] [--output FILE]` | Standalone JSON/RDF conversion using the same tree and project config. |
| `shard [--project DIR]` | Convert the project to one RDF file per populated top-level section plus a shard manifest. |
| `unshard [--project DIR]` | Convert sharded RDF storage back to one `instances.ttl` file. |
| `migrate [--project DIR]` | Replace old readable instance IDs with lowercase ULIDs, rewrite references, and report mappings. |
| `build [--split|--single] [--chunk-size N] [--json]` | Validate hierarchies and render Markdown into `<project>/design/`. Small projects get `design-spec.md`; large projects get `index.md`, section files, part files, and `manifest.json`. |
| `require (--text TEXT or --file FILE) [--scope PATH] [--title TITLE] [--language LANG] [--split paragraphs]` | Store one or more verbatim natural-language requirement inputs with scope and provenance. |
| `llm analyze --scope PATH --output FILE` | Build the Markdown analysis packet and generate analysis Markdown without `output_schema=`. |
| `llm extract --analysis FILE --scope PATH [--replace-proposals]` | Call Agno with `output_schema=`, validate the DTO, and save proposed candidate RDF. |
| `llm associate --input FILE --scope PATH [--section KEY] [--section-path PATH] [--json]` | Decode free-form LLM output with the `ontology-search` association mode and save proposed RDF links with provenance. |
| `llm trace [--resource IRI] [--json]` | Inspect prompt, run, output, tool, extraction, and schema-association provenance. |
| `plan import --format FORMAT [--domain FILE] [--problem FILE] [--input FILE...] [--name NAME]` | Import a PDDL, Web-PDDL, ANML, or HDDL model into portable `plan:` RDF and keep source digests. |
| `plan export --problem ID --format FORMAT --output PATH [--ontology-only]` | Export a portable planning model and fail on unsupported constructs. |
| `plan solve --problem ID [--engine NAME] [--anytime] [--output FILE]` | Solve with Unified Planning and store a `plan:PlanningRun` and `plan:PlanResult`. |
| `plan validate --problem ID --result ID [--engine NAME]` | Validate a stored plan with Unified Planning and store the validation result. |
| `plan generate --scope PATH --goal TEXT --output FILE` | Generate delivery plan Markdown with Agno `generate_text` and no `output_schema=`. |
| `plan decode --input FILE [--replace] [--associate]` | Parse delivery plan Markdown into validated `plan:Plan` RDF; `--associate` adds search-mode links and provenance. |
| `plan render --plan ID [--output FILE]` | Render stored delivery plan RDF as canonical Markdown with node markers. |
| `ontology index [--rebuild] [--index PATH]` | Build or refresh the Laurus hybrid index of the full ontology and project schema. |
| `ontology search QUERY [--section KEY] [--section-path PATH] [--module NAME] [--kind KIND] [--limit N] [--json]` | Run hybrid ontology search with optional section filters. |

JSON payload arguments accept a literal JSON string, `@file.json`, or `-` for standard input. `add`, `update`, `remove`, `import`, `export`, and `init` always print JSON. `tree`, `list`, `ontology search`, `llm associate`, and `build` print readable text by default and JSON when `--json` is given. Data errors print `error: ...` to standard error and return exit code 2. All commands accept `--project`; commands that only need a project file still resolve the default project directory.

Optional commands use lazy imports: `llm` commands need the `llm` extra for Agno, PDDL/ANML/HDDL planning operations need the `planning` extra for Unified Planning, and `ontology index`, `ontology search`, `llm associate`, and `plan decode --associate` need the `search` extra for Laurus. A missing optional dependency is a data error with exit code 2. `build` adds no LLM, planning-engine, or search dependency.

A project with these features adds `provenance.ttl`, `llm/analysis/`, `llm/plans/`, `planning/sources/`, `planning/plans/`, and `.se-design/search/ontology-index/` (Laurus `schema.toml`, `store/`, and `manifest.json`). `provenance.ttl` stores prompts, runs, outputs, candidates, planning runs, and search metadata in the named graphs `urn:se-design:graph:prompts`, `urn:se-design:graph:runs`, `urn:se-design:graph:outputs`, `urn:se-design:graph:candidates`, `urn:se-design:graph:planning`, and `urn:se-design:graph:search`. Portable planning models and associated proposals live in the normal project store. See `design/spec_generator_llm_extensions.md` for the full contracts.

Examples:

```bash
se-design init projects/task-manager --name "Task Manager"
se-design add requirements --project projects/task-manager --json @requirement.json
se-design update requirements/01mb4pay0000014d2pf28aqkff --project projects/task-manager --json '{"priority":"critical"}'
se-design list requirements --project projects/task-manager --json
se-design remove requirements/01mb4pay0000014d2pf28aqkff --project projects/task-manager
se-design add modules --project projects/task-manager --json @module.json
se-design add elements --project projects/task-manager --json @element.json
se-design update elements/01mb4pb3vg0007h6nwvvvh4d2n/children/01mb4pb4tr0008kaydy0426hb6 --project projects/task-manager --json '{"status":"accepted"}'
se-design list elements/01mb4pb3vg0007h6nwvvvh4d2n/children --project projects/task-manager --offset 0 --limit 50 --json
se-design list requirements --project projects/task-manager --offset 200 --limit 50 --json
se-design export --project projects/task-manager --output project-data.json
se-design convert --from json --to rdf --project projects/task-manager --input project-data.json --output instances.ttl
se-design build --project projects/large-app --chunk-size 100
```

### 8.1 Operation semantics

- `add` on an array path appends one validated item. `add` on a dictionary or value path creates the element if it does not exist, unless `--replace` is used.
- `update` requires an existing element. Dictionary updates deep-merge by default; arrays and scalars are replaced. `--replace` replaces a dictionary instead of merging.
- `remove` deletes an array item by identity or index, or removes a field from its parent. Removing the last item leaves an empty array, which is valid.
- Every mutation validates the changed payload against the tree, writes `instances.ttl` through the JSON/RDF converter, and prints a JSON result.
- Array item identity is taken from `id`, `name`, `title`, `term`, or `question`, in that order. A numeric selector that is a valid index selects by position. An identity selector selects by field value.
- `import` requires a valid full payload with project metadata and `name`. `add` and `update` validate partial payloads without requiring every optional field.
- Recursive paths, such as module submodules and nested element children, use the same add, update, list, and remove commands. Every child array works like any other array. A successful mutation rewrites the project RDF graph and prints JSON.
- Build validates module identifiers, dependency targets, dependency cycles, and global element identifiers before any output file is written. Build also reports module count, element count, maximum depths, and dependency count.
- A list over an array returns `count` as the total item count. `--offset` and `--limit` select a page without dumping a huge collection into JSON or text.

## 9. Deterministic Markdown generation

`se-design build` renders Markdown from `instances.ttl` and the SKOS tree. It uses one of two deterministic layouts:

- **Single mode:** writes `<project>/design/design-spec.md`. This is the default for small projects.
- **Split mode:** writes `<project>/design/index.md` by default, one document per populated section under `design/sections/`, and `design/manifest.json`. Document template `tmpl:outputName` can set the index and section output paths or safe patterns; top-level array sections over the template chunk size are split into ordered part files such as `03-requirements-part-001.md`. The index lists only documents that exist after omission and assembly. A document template may use Jinja2 to control index content.

Split mode is selected automatically when any top-level array has more than the template `splitThreshold` (default 200) or the single document would exceed 400,000 bytes. Template `splitMode` can be `auto`, `single`, or `split`. `--split` forces split mode. `--single` forces single mode. `--chunk-size` overrides the template `chunkSize` (default 100). The manifest records generated files and output metadata so the next build removes stale files from an earlier layout without touching project or template inputs.

Determinism rules:

- Section order is the root `ps:order` order from the SKOS scheme, with the project section handled as the document header.
- Field order inside each resource is the child `ps:order` order. Simple fields appear before nested blocks so that later fields are not visually trapped under a nested section.
- Array order is the RDF collection order, which is the JSON array order.
- No generation time, random identifier, machine-specific path, or graph-order artifact appears in the Markdown.
- Missing sections and fields render as `_Not specified._` with stable headings, so the document structure is the same across builds.
- Definitions come from `skos:definition`; headings use `skos:prefLabel`; array item headings use readable name, title, term, or question values. A ULID is metadata, not a display title, and becomes a heading only when no readable field exists.
- Two builds from the same RDF file produce byte-identical Markdown and byte-identical manifests.
- Part and section file names derive from section order and section key. Part numbers are zero-padded and stable.

The single document starts with the project title and a short contract statement for the coding agent. It includes project metadata, then every top-level section in tree order. The split index gives project metadata, scale statistics, and a document map. Section documents preserve the same section order and content rules. Requirements include their acceptance criteria. Modules include public interfaces, dependencies, owned data, and nested submodules. The `elements` section renders the recursive hierarchy. Bootstrap and build sections give the coding agent the setup and application-build instructions.

### 9.1 Scale model for large projects

The design separates three scale dimensions:

- **Many elements:** arrays support paging for listings, RDF collections keep order without relying on graph order, and split mode partitions large top-level arrays into ordered part files.
- **Deep hierarchies:** modules and elements use recursive SKOS shapes. Path resolution is iterative. Hierarchy validation and statistics use iterative traversal, so deep trees do not depend on the Python call stack. Rendering follows the finite JSON data and caps Markdown heading depth at six levels.
- **Independence of sections:** top-level sections link to the project resource through separate properties and form separate subgraphs. This keeps sections independent for rendering, validation, and future storage sharding.

The reference CLI stores the project graph in one `instances.ttl` file. The logical model is shard-ready: a storage layer can split `instances.ttl` into one file per top-level section plus a small project file, and load or save only the affected shard. The JSON/RDF converter, SKOS tree, path resolver, and renderer do not depend on one physical file. A sharded store is an optional storage implementation, not a change to the project data contract.

## 10. Integrity and failure behavior

- The SKOS scheme is checked at load time: top concept, valid node kinds, required keys, array item shapes, recursive references, and datatypes.
- Payloads are checked for unknown fields, wrong JSON types, invalid durations, required fields on full payloads, and duplicate array identities.
- Build checks module identifiers across the whole module tree, checks that every dependency target exists, rejects dependency cycles, and checks design element identifiers across the whole element tree.
- Hierarchical validation traverses modules and elements iteratively. This makes deep, fine-grained trees safe against Python recursion limits.
- RDF parse errors, missing project files, missing parent nodes, and missing array selectors produce clear errors and do not overwrite project data.
- A build validates and renders before it changes files. It then writes the new document set and manifest. Writes to `instances.ttl` go through a temporary file and atomic replace, so a failed write does not corrupt the project data.
- The existing ontology verification command (`python3 -m se_ontology_lib verify`) continues to verify the ontology RDF, SHACL shapes, examples, and the ontology SKOS scheme. The project-spec scheme is a separate SKOS tree for project data.

## 11. Extension points

- Add or change a project data field by editing `skos/project-spec-scheme.ttl`: add a concept with `ps:nodeKind`, `ps:key`, `ps:order`, `ps:rdfProperty`, and the required class or datatype. The CLI validates and renders the new field without code changes if the mapped ontology terms exist.
- Add ontology terms through the ontology specification and rebuild RDF with `python3 tools/build_ontology.py`. Then update the project-spec scheme to map new fields.
- Add a new output format by adding a renderer beside `render.py` that consumes the same JSON tree and schema order. The RDF store and CLI tree operations stay unchanged.
- Tune split output with `--chunk-size`, `--split`, and `--single`. The split renderer already treats top-level sections as independent documents.
- Add an optional sharded RDF storage layer behind `load_project` and `save_project_data`. The section subgraphs and per-section link properties already give each top-level section a clean boundary.

## 12. Delivered components

- `design/spec_generator_overview.md` — this overview design.
- `se_design/` — Python package: schema loader, project store, JSON/RDF converter, renderer, CLI.
- `se-design` and `pyproject.toml` — CLI launcher and package metadata.
- `skos/project-spec-scheme.ttl` — SKOS tree for project specification data.
- Ontology additions in `design/ontology/` and regenerated `rdf/`, `examples/`, and `skos/ontology-scheme.ttl`.
