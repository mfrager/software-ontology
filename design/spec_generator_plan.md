# Implementation Plan — Project Design Specification Generator

This plan implements the design in `design/spec_generator_overview.md` in five sequential phases. Each phase ends with a gate. Do not start the next phase until the gate passes. Some foundation files already exist in the repository. Each phase starts with a short audit of the existing code against that phase's scope.

## Cross-cutting rules

These rules apply to every phase.

### Instance identifiers: lowercase ULIDs

- Every project data instance that has an `id` field must use a **lowercase ULID** value.
- A valid ID matches `^[0-7][0-9a-hjkmnp-tv-z]{25}$`. It has 26 characters. The first character is `0`–`7`. The alphabet is Crockford Base32 without `i`, `l`, `o`, and `u`.
- Generate the first 10 characters from a 48-bit Unix millisecond timestamp. Generate the last 16 characters from 80 random bits. Encode both parts in Crockford Base32 and lowercase the result.
- Assign an ID once at creation. Never derive an ID from a name, title, path, or sequence number. Never reuse an ID.
- Readable values stay in `name`, `title`, `label`, and similar fields. `id` is an opaque identifier.
- Cross-references store target instance IDs. This covers `dependsOn`, `ownedData`, `references`, and any future reference field.
- The CLI generates a new lowercase ULID when an ingress payload omits an `id` for a resource that needs identity. Explicit IDs are validated. Uppercase ULIDs, old readable IDs such as `FR-01`, and wrong-length values fail validation.
- `build` never generates new instance IDs. It only reads stored IDs.
- Use a small internal ID module with tests. Do not add a random-ID dependency for this small function.
- Existing examples, fixtures, and documents that use readable IDs must move to lowercase ULIDs during Phase 5 migration work.

### Other standing rules

- RDF is the source of truth. JSON is the CLI input and output format.
- Output must be deterministic. No timestamps, random IDs, or unordered graph iteration in generated Markdown.
- The CLI reads the SKOS project-spec scheme at runtime. Do not hard-code its field list.
- Every mutation validates before write. Writes use a temporary file and atomic replace.
- Ontology RDF, SHACL shapes, examples, and SKOS schemes must pass `python3 -m se_ontology_lib verify` after any ontology change.
- Keep the package Python 3.10 or newer with `rdflib` as the only runtime dependency for the core tool.

## Phase summary

| Phase | Focus | Main result |
| --- | --- | --- |
| 1 | Foundations, ULID rules, and SKOS schema | A validated tree model and a stable ID contract |
| 2 | RDF store, JSON exchange, and project lifecycle | Reliable project create, edit, list, import, export, and convert commands |
| 3 | Modularity, hierarchy, and scale | First-class modules, recursive elements, large-project data handling |
| 4 | Deterministic Markdown and coding-agent documents | Single and split Markdown output with stable content |
| 5 | Verification, migration, packaging, and release | Tested, documented, installable release with all examples on lowercase ULIDs |

---

## Phase 1 — Foundations, instance IDs, and SKOS schema

**Goal:** Establish the package structure, the ID contract, and the tree schema loader that all later phases use.

### Scope and tasks

1. **Package and entry points**
   - Keep the `se_design` package and the `se-design` console entry point.
   - Define the module split: IDs, schema, project store, JSON/RDF converter, renderer, and CLI.
   - Keep import direction simple. Schema and IDs must not depend on the CLI or renderer.

2. **Lowercase ULID helper**
   - Add `se_design/ids.py` with functions to generate a ULID, validate a ULID, and normalize or reject input.
   - Enforce the lowercase Crockford alphabet and the 26-character length.
   - Add tests with valid values, uppercase values, values with `i`, `l`, `o`, or `u`, short values, long values, and timestamp overflow in the first character.
   - Define one shared error type and message shape for invalid IDs.

3. **SKOS tree loader**
   - Load `skos/project-spec-scheme.ttl` version 1.1.0 or later.
   - Support dictionary, array, and value nodes with `ps:key`, `ps:order`, `ps:required`, `ps:rdfClass`, `ps:rdfProperty`, `ps:datatype`, and `ps:item`.
   - Support recursive shapes where an array item concept points back to itself. The loader must return the same node object without a cycle error.
   - Add tree output in text and JSON. Mark recursive references so a tree view always terminates.
   - Validate the scheme at load time: top concept, valid node kinds, required keys, array item shape, and datatypes.

4. **Tree contract for modular and hierarchical data**
   - Keep the `modules` section with nested `submodules`.
   - Keep the `elements` section with nested `children`, key-value `details`, tags, and references.
   - Confirm that every identified resource shape has an `id` field mapped to `core:id`.

5. **Payload validation**
   - Validate JSON objects, arrays, and scalar types against tree nodes.
   - Reject unknown fields, wrong types, null scalar values, invalid durations, and missing required fields in full payloads.
   - Check duplicate `id` or `name` values inside one array.
   - Apply the lowercase ULID rule to every populated `id` value. Report the JSON path, field name, and rejected value.

### Deliverables

- `se_design/ids.py` and ID tests.
- Schema loader with recursive shape support and tree views.
- Validation functions for tree payloads and ULIDs.
- Updated scheme documentation if a new field is added.

### Gate criteria

- Scheme loads all root sections and recursive module and element shapes without error.
- Tree views terminate and show recursive references clearly.
- Valid lowercase ULIDs pass. Invalid IDs and wrong types fail with clear messages.
- All existing ontology and SKOS checks still pass.

---

## Phase 2 — RDF store, JSON exchange, and project lifecycle

**Goal:** Make project creation and all data-editing commands reliable through a canonical RDF store and a lossless JSON tree boundary.

### Scope and tasks

1. **Project directory and configuration**
   - Implement `init` to create `project.json`, `instances.ttl`, and `design/`.
   - Store project name, slug, base IRI, project IRI, RDF file name, and design directory in `project.json`.
   - Refuse to initialize a non-empty existing directory.
   - Keep project bootstrapping separate from specification content. The project tree also has a `bootstrap` section for the target application.

2. **JSON to RDF conversion**
   - Convert resource dictionaries to ontology-typed resources.
   - Convert scalar values to literals with the datatype given by `ps:datatype`. Use English language tags for `rdf:langString`.
   - Convert arrays to ordered RDF collections under `ps:rdfProperty`. Use deterministic list node IRIs, not random blank-node labels.
   - Use the lowercase ULID as the resource IRI local name for identified instances. Use readable deterministic names for section resources and RDF list helper nodes.
   - Generate an ID only at ingress when an identified resource lacks one. Save that ID in RDF so later reads and builds see a stable value.

3. **RDF to JSON conversion**
   - Rebuild the JSON tree in schema order and array order.
   - Omit missing optional fields. Keep present empty arrays as empty arrays.
   - Resolve a standalone RDF file to its `delivery:Project` resource when the default project IRI is not present.
   - Round-trip nested arrays, recursive modules, recursive elements, scalar lists, booleans, integers, decimals, language strings, and durations without data loss.

4. **Schema-aware path editing**
   - Implement tree path resolution: slash-separated keys, array identity selectors, and zero-based array indices.
   - Support `add`, `update`, `remove`, `list`, `import`, and `export`.
   - `add` appends to arrays and creates missing dictionary or scalar fields. `add` on an existing field requires `--replace`.
   - `update` deep-merges dictionaries by default and replaces arrays or scalars. `--replace` replaces a dictionary.
   - `remove` deletes an array item or a field. Array removal must keep remaining order.
   - For recursive paths, confirm that `children` and `submodules` edits work at several levels deep.
   - Print JSON results for all mutation, import, export, and init commands.

5. **Large-array listing**
   - Support `--offset` and `--limit` for array paths.
   - Return total count, offset, limit, returned count, item summaries, and item values.
   - Reject negative offsets and non-positive limits.

6. **Safety and error handling**
   - Validate payloads before changing in-memory data. Validate the whole project before saving.
   - Write `instances.ttl` through a temporary file and atomic replace.
   - Return exit code 2 for data errors with `error: ...` on standard error.
   - Never overwrite data on a failed parse, failed validation, or missing parent path.

7. **Bootstrap and build RDF terms**
   - Use `delivery:ProjectBootstrap`, `delivery:BootstrapStep`, `devops:SpecBuild`, and their properties from the ontology additions.
   - Confirm that `bootstrap` and `build` sections convert to those types and back.

### Deliverables

- Working `init`, `tree`, `add`, `update`, `list`, `remove`, `import`, `export`, and `convert` commands.
- JSON/RDF converter with recursive-shape support and stable IRI generation.
- CLI tests for successful commands, validation failures, and round trips.

### Gate criteria

- A full project JSON document converts to RDF and back to equal JSON, including nested modules, nested elements, and scalar arrays.
- All editing commands persist changes to `instances.ttl` and reload correctly.
- Missing or duplicate IDs follow the ULID rule. Generated IDs are lowercase ULIDs.
- Failed operations do not change project files.

---

## Phase 3 — Modularity, recursive hierarchy, and scale

**Goal:** Make modules first-class when used and support very fine-grained, deeply nested, and very large project data.

### Scope and tasks

1. **Module model**
   - Use `architecture:Module` and the `modules` section.
   - Support `id`, `name`, `responsibility`, `publicInterface`, `technology`, `dependsOn[]`, `ownedData[]`, and `submodules[]`.
   - Validate that all module IDs are lowercase ULIDs and unique across the whole module tree.
   - Validate that every `dependsOn` target names an existing module ULID.
   - Detect dependency cycles with a graph check.
   - Validate that every `ownedData` value is either a known data entity ULID or a documented external reference. Keep this check consistent with the data model.

2. **Recursive design elements**
   - Use `delivery:DesignElement`, `delivery:ElementDetail`, and the `elements` section.
   - Support `id`, `name`, `kind`, `summary`, `description`, `status`, `priority`, `owner`, `tags[]`, `references[]`, `details[]`, and `children[]`.
   - Validate that element IDs are lowercase ULIDs and unique across the whole element tree, not only among siblings.
   - Validate references where the target type is known. Do not reject free-form external references unless the design defines a resolution rule.
   - Support operations at deep paths through repeated `children` segments.

3. **Iterative hierarchy traversal**
   - Validate modules, dependencies, elements, duplicate IDs, counts, and maximum depths with iterative traversal.
   - Do not rely on Python recursion for hierarchy validation, because very deep trees can exceed the call stack.
   - Return scale statistics: module count, maximum module depth, element count, maximum element depth, and module dependency count.

4. **Large-project data handling**
   - Keep array order authoritative. Do not sort by ULID.
   - Use paged listing for large collections.
   - Make `list` summary generation avoid unnecessary full-value duplication where practical.
   - Keep the single `instances.ttl` storage as the default.
   - Define and implement the optional section-sharded storage adapter:
     - keep project metadata in a small file;
     - store each top-level section as its own RDF file with a manifest;
     - load and save only the changed section shard when possible;
     - support conversion to and from the single-file layout.
   - Shard boundaries must follow top-level section properties such as `ps:hasRequirements`, `ps:hasModules`, and `ps:hasElements`. Do not change the JSON or tree contract.

5. **Scale tests**
   - Build a synthetic project with at least 250 top-level requirements and several nested elements.
   - Build a deeper tree with at least 50 levels to prove iterative validation works.
   - Build a large module tree with valid dependencies and a separate invalid cycle case.
   - Test global element ID duplicates across different branches.
   - Measure load, edit, validate, and build time for large fixtures and record the limits of the single-file store.

### Deliverables

- Module validation and dependency graph checks.
- Recursive element validation and operations.
- Scale statistics in build reports.
- Optional sharded RDF storage adapter with tests.
- Large and deep project fixtures.

### Gate criteria

- Valid modular projects pass. Unknown module dependencies, cycles, duplicate module IDs, and duplicate global element IDs fail with clear messages.
- Deep hierarchies validate and edit without hitting Python recursion limits.
- Large projects can be listed with paging and built without dumping huge arrays in one response.
- Single-file and sharded storage produce equal JSON data after conversion.

---

## Phase 4 — Deterministic Markdown and coding-agent documents

**Goal:** Produce a reliable Markdown contract for a coding agent in single-document and large-project layouts.

### Scope and tasks

1. **Render rules**
   - Use root and field `ps:order` for ordering.
   - Render simple fields before nested blocks inside each resource.
   - Preserve array order.
   - Use `skos:prefLabel` for headings and `skos:definition` for short definitions.
   - Render missing sections and fields as `_Not specified._` so structure stays stable.
   - Cap Markdown heading depth at six levels for deep hierarchies.
   - Omit timestamps, random values, machine paths, and graph-iteration artifacts.

2. **Single-document mode**
   - Write `design/design-spec.md` for small projects.
   - Include project metadata, all top-level sections in tree order, requirements with acceptance criteria, modules with interfaces and dependencies, recursive elements, bootstrap, build, open questions, and glossary.

3. **Split-document mode**
   - Write `design/index.md` as the entry point. Include project metadata, scale statistics, and a document map.
   - Write one document per populated section under `design/sections/`. Use stable names from section order and section key.
   - Split large top-level arrays into ordered part files with zero-padded part numbers.
   - Use `chunk_size` of 100 by default. Select split mode automatically when a top-level array exceeds 200 items or the single document exceeds 400,000 bytes.
   - Support `--split`, `--single`, and `--chunk-size`.
   - Write `design/manifest.json` with schema version, mode, document list, and scale statistics. Use it to remove stale files from the previous layout before writing a new set.

4. **Recursive rendering**
   - Render modules and submodules at arbitrary depth.
   - Render elements, details, and child elements at arbitrary depth.
   - Confirm that a very deep but finite JSON tree renders to valid Markdown headings and bullets.
   - Do not use ULIDs as display titles when a readable name or title exists. Show readable identity plus title, with the ULID only as a fallback or metadata value.

5. **Build command**
   - Validate payloads and hierarchy before writing any file.
   - Print a JSON report with output path, mode, relative output, document list, sections, stats, and schema version.
   - Print readable text output when `--json` is not set.
   - Keep text output useful for large projects: show output path, mode, document count, and scale stats.

6. **Documentation for the coding agent**
   - Keep the index and section documents self-contained and linked with relative links.
   - Keep the contract statement short and clear.
   - Test that every linked path in `index.md` exists.

### Deliverables

- Single and split renderers with deterministic output.
- Manifest-based cleanup of old generated files.
- `build --split`, `--single`, and `--chunk-size` support.
- Snapshot and determinism tests for small, modular, deep, and large projects.

### Gate criteria

- Two builds from the same RDF data produce byte-identical files and manifests.
- Switching between single and split modes removes stale generated files and leaves no broken links.
- A project with more than 200 top-level requirements splits into ordered parts with correct item ranges.
- Recursive module and element hierarchies render completely without infinite recursion.
- No timestamps or random values appear in generated output.

---

## Phase 5 — Verification, migration, packaging, and release

**Goal:** Harden the tool, move all examples to the ULID rule, and release a tested package.

### Scope and tasks

1. **Verification suite**
   - Unit tests for ULID generation and validation.
   - Unit tests for schema loading, recursive shapes, tree views, and payload validation.
   - Tests for JSON/RDF round trips, path resolution, all mutation commands, paging, and atomic writes.
   - Tests for module and element validation, dependency cycles, global ID uniqueness, deep hierarchies, and large fixtures.
   - Tests for single and split Markdown determinism, manifest cleanup, chunk boundaries, and index links.
   - CLI tests for exit codes, JSON output, readable output, `@file` payloads, and stdin payloads.
   - Integration test for the complete lifecycle: `init`, add modules, add requirements, add nested elements, list, update, export, convert, import, build, and verify.

2. **Migration of existing data**
   - Scan examples, fixtures, and documents for `id` values that are not lowercase ULIDs.
   - Add a migration command or script that maps each old ID to a new lowercase ULID.
   - Rewrite all references that point to old IDs: module `dependsOn` and `ownedData`, element `references`, and any other ID-bearing reference fields.
   - Rewrite resource IRIs where needed while preserving the project base IRI and list helper names.
   - Report old ID to new ULID mappings. Fail if a reference target has no mapping.
   - Run migration on the repository examples and update documentation examples to lowercase ULIDs.

3. **Ontology and data verification**
   - Confirm new ontology terms for modules, bootstrap, build, and design elements have descriptions, labels, domains, ranges, SHACL shapes, and examples.
   - Run `python3 tools/build_ontology.py` when ontology specification files change.
   - Run `python3 -m se_ontology_lib verify` and require zero errors.
   - Confirm the project-spec scheme references resolve to defined ontology or scheme terms.

4. **Packaging**
   - Include the CLI entry point in `pyproject.toml`.
   - Ensure the project-spec scheme is discoverable after installation, through package data or a documented repository-root lookup.
   - Confirm the tool works with Python 3.10 and `rdflib` 7.x.
   - Keep the package free of unused runtime dependencies.

5. **Documentation**
   - Update `design/spec_generator_overview.md` and this plan when behavior changes.
   - Update `skos/README.md` and add a short CLI usage section for project creation, ULID rules, editing, conversion, paging, and build modes.
   - Document the storage layout, optional sharded storage, manifest behavior, and migration procedure.
   - Document all exit codes and JSON response shapes.

6. **Performance and reliability check**
   - Run large-project fixtures through import, list, update, build, and export.
   - Record memory and time limits for single-file storage.
   - Confirm a failed build or edit leaves the prior project files unchanged.
   - Review path handling, stale manifest cleanup, and directory writes for unsafe path traversal.

7. **Release gate**
   - All tests pass.
   - Ontology verification passes with zero errors.
   - Repository examples use only lowercase ULID instance IDs.
   - Generated documents for a sample project are inspected for structure, links, and readability.
   - Tag the release only after the user asks for a commit or release action.

### Deliverables

- Complete automated test suite.
- Migration tool and migrated examples.
- Updated design, scheme, CLI, and usage documentation.
- Installable package and verified CLI entry point.
- Scale and reliability report for large projects.

### Gate criteria

- Every required check passes with no hidden failures.
- No repository example or fixture uses a non-ULID instance ID.
- A new user can install the CLI, create a project, add modular and hierarchical data, build the Markdown set, and verify the result using only the documented commands.
