# Implementation Plan — RDF-Driven Templating System

This plan implements the design in `design/templating_system_overview.md` in three sequential phases. Each phase ends with a gate. Do not start the next phase until the gate passes. Each phase starts with a short audit of the existing renderer, template files, and tests against that phase's scope.

## Cross-cutting rules

These rules apply to every phase.

- **RDF defines presentation.** Template sets, document templates, sections, fields, items, blocks, bindings, order, omission rules, and composition are RDF. Do not move the project schema into the template layer.
- **Data stays separate.** Templates cannot change project data, generate identifiers, resolve references, or bypass validation. The existing project scheme remains the authority for keys, node kinds, labels, definitions, and RDF mappings.
- **Omission is the default.** Missing fields produce no output. Empty blocks, empty arrays, empty objects, and sections without data are omitted with their headings, descriptions, index entries, and split files. Placeholders and missing-value errors need explicit template settings.
- **Deterministic output.** The same project RDF, template graph, template files, and options produce the same bytes. No timestamps, random values, unordered graph iteration, or unordered mapping iteration in rendered output.
- **Safe file access.** Template graph files and external template files must stay inside allowed roots. Reject absolute paths, `..` traversal, and symlinks that leave a root. Generated files must stay inside `designDir`.
- **Validate before writing.** Template, expression, and external file validation runs before rendering and before any output write. Errors use the existing `error:` message format and exit code 2. A failed build leaves previous generated files unchanged.
- **Keep the core dependency small.** Declarative Markdown templates must work with Python 3.10 or newer and `rdflib` only. Add Jinja2 as an optional package extra. A template that selects the Jinja2 engine must fail with a clear error when Jinja2 is not installed.
- **Keep existing contracts.** Existing project data, data commands, JSON shapes, IDs, storage modes, migration, and atomic write rules stay compatible. Existing projects without template settings use the built-in default template set.
- **Ontology checks still apply.** If template vocabulary terms are added to the ontology or shapes, `python3 -m se_ontology_lib verify` must pass after the change. Packaged RDF copies must match their repository source.

## Phase summary

| Phase | Focus | Main result |
| --- | --- | --- |
| 1 | RDF template model, bindings, and omission | Template sets load and validate; declarative templates render the default Markdown without empty sections or placeholders |
| 2 | Composition and external Jinja2 templates | Inheritance, slots, partials, macros, expressions, filters, and sandboxed Jinja2 files work with safe validation |
| 3 | Output assembly, compatibility, and delivery | Template-driven single and split output, manifests, packaging, docs, performance checks, and full verification |

---

## Phase 1 — RDF template model, bindings, and omission

**Goal:** Establish the template vocabulary, loader, binding model, and omission engine. Replace the fixed default Markdown layout with a built-in RDF template set that uses the new omission rules.

### Scope and tasks

1. **Template vocabulary**
   - Define the `tmpl:` terms needed for this phase: `TemplateSet`, `DocumentTemplate`, `SectionTemplate`, `ObjectTemplate`, `FieldTemplate`, `ItemTemplate`, `BlockTemplate`, `Slot`, `PartialTemplate`, `MacroTemplate`, `Filter`, and `Expression`.
   - Define the properties for template selection, ordering, labels, descriptions, heading levels, bindings, iteration, conditions, child fields and sections, slots, `requiresData`, missing and empty policies, separators, prefix and suffix, and output naming.
   - Add labels, comments, domains, ranges, and shapes where the terms belong to the ontology. Add a runtime copy in `se_design/data/` if the template loader needs it.
   - Keep reserved or future terms documented in the design, but validate only terms supported in this phase.

2. **Template set loading and selection**
   - Add a template module that loads RDF template graphs and returns resolved template nodes with stable ordering.
   - Select one active template set in this order: build CLI option, `project.json` setting, packaged default template set.
   - Validate template set identity, duplicates, supported engines, ordering values, heading levels, references, and required bindings at load time.
   - Allow a template node to reference schema keys, SKOS concepts, and ontology classes through `appliesTo` and `binding`. Resolve labels and definitions from the SKOS scheme unless the template overrides them.

3. **Data binding and presence evaluation**
   - Implement scoped data lookup by schema key, ontology term, and safe dictionary or array path. Paths must not call methods, evaluate Python, or access files.
   - Implement the presence rules from the design:
     - non-whitespace text is present,
     - booleans and numbers are present, including `false` and zero,
     - missing values and null are absent,
     - arrays and dictionaries are present only when at least one selected child has present content,
     - rendered whitespace-only content is absent.
   - Evaluate children before parents so a parent with no surviving content is omitted.

4. **Omission policies**
   - Omit missing fields without labels or empty bullets.
   - Omit items with no selected content, arrays with no surviving items, and dictionaries with no surviving fields.
   - Omit a section when its selected data has no present content, including its heading, description, children, split file, and index entry.
   - Support `requiresData false` as an explicit opt-in for static content.
   - Support `missingPolicy` values `omit` (default), `placeholder`, and `error`. Support the default `emptyPolicy "omit"`.
   - Treat the project metadata section like other sections. Keep the document title shell when the project exists, but do not print empty metadata fields or headings.

5. **Default template set**
   - Express the current default document structure as an RDF template set packaged with `se-design`.
   - Cover project metadata, all existing top-level sections, requirements, modules and nested submodules, elements and nested children, scalar arrays, object arrays, and field labels in schema order.
   - Use omission by default: no `_Not specified._` placeholders and no empty sections.
   - Preserve current deterministic Markdown conventions: document title, section headings, item headings, field bullets, six-level heading cap, recursive finite traversal, and existing split output until Phase 3 changes assembly.

6. **Build integration and tests**
   - Render from the active template set instead of the fixed section and field loop in `se_design/render.py`. Keep shared Markdown helpers where useful.
   - Report template errors before any file write and return exit code 2.
   - Add tests for template loading, selection order, schema and ontology matching, safe paths, presence rules, recursive omission, whitespace-only content, placeholder and error policies, static sections, metadata-only projects, empty projects, and existing project compatibility.
   - Confirm the default template RDF and packaged copy stay identical.

### Deliverables

- Template vocabulary RDF terms, shapes, and any packaged runtime copy.
- Template graph loader, validator, binding engine, presence evaluator, and omission engine.
- Packaged default RDF template set for Markdown.
- Updated renderer integration and Phase 1 tests.
- Updated design and developer notes only where the implementation needs a concrete example.

### Gate criteria

- A project with no template settings builds with the packaged default template set.
- Missing fields print no `_Not specified._`, and sections with no data do not appear.
- A section with only empty child sections is omitted, and a populated child keeps its parent section.
- `placeholder` and `error` policies work only when a template selects them.
- Invalid template references, bindings, ordering, or output paths fail with exit code 2 and leave prior output unchanged.
- All existing CLI, storage, migration, schema, hierarchy, and rendering tests still pass, with old assertions updated only where the new omission default changes output.
- `python3 -m py_compile`, the full test suite, and ontology verification pass for changed RDF.

---

## Phase 2 — Composition and external Jinja2 templates

**Goal:** Add template composition, safe expressions and filters, and optional external Jinja2 files. All composition and sandbox validation must finish before rendering writes output.

### Scope and tasks

1. **Safe expressions, conditions, sorting, and grouping**
   - Implement the small expression model for bindings, conditions, `sortBy`, and `groupBy`.
   - Support presence checks, equality, comparisons, boolean composition, safe path lookup, and array iteration. Reject arbitrary code, method calls, imports, and mutation.
   - Make map iteration deterministic by sorting keys. Keep explicit array order unless `sortBy` is set. Use a stable tiebreaker for equal sort values.
   - Add clear validation messages with the template IRI and property path.

2. **Template composition and inheritance**
   - Implement ordered blocks and named slots for documents, sections, and object templates.
   - Implement `extends` inheritance with block replacement, slot filling, label or description override, order changes, omission policy changes, added content, and explicit inherited content suppression.
   - Implement partial includes and shared macro templates with explicit parameters.
   - Resolve all composition into an effective template graph before binding or rendering.
   - Detect missing targets, conflicting overrides, duplicate fills of one slot, and inheritance or include cycles. Allow recursive data through data bindings only; do not allow recursive template expansion.
   - Define slot and include scoping rules and test them with nested item and section contexts.

3. **Filters and formatting helpers**
   - Provide a bounded filter set: scalar formatting, list joining, Markdown heading or list escaping, code fencing, and line normalization.
   - Allow templates to select filters with arguments through RDF expression data.
   - Reject unknown filters, invalid arguments, and filters that require host access.
   - Use filters in both declarative templates and the Jinja2 context.

4. **Sandboxed Jinja2 engine**
   - Add Jinja2 as an optional dependency extra. The default declarative renderer must not import it unless a template uses `tmpl:engine "jinja2"`.
   - Build a sandboxed environment with a restricted loader. Allowed roots are the selected template set directory, the project template directory, and the packaged built-in template directory.
   - Enforce path checks before loading files. Reject absolute paths, `..` traversal, and symlinks that escape allowed roots.
   - Implement the documented context: `project`, `scope`, `item`, `schema`, `template`, pruned `fields`, `items`, and `children`, `present`, `output`, approved filters, and helpers. Use plain values with no file-system, environment, network, process, or Python module access.
   - Use strict undefined handling and the active missing policy. Validate file syntax and compile errors before rendering. Validate template files even when a section may later be omitted.
   - Disable or omit time, random, environment, network, subprocess, and import helpers. Normalize newlines, whitespace, and sorting for deterministic output.
   - Add finite output limits and recursion or expansion guards. Fail cleanly on limit overflow.
   - Treat whitespace-only rendered bodies as empty so parent sections and labels are omitted. Keep section omission controlled by the section template and its binding.

5. **Template diagnostics and file safety**
   - Validate all include, extends, slot, macro, filter, expression, engine, and file references before rendering.
   - Confirm missing Jinja2 gives a clear error when a template uses that engine. Declarative builds must still succeed without Jinja2.
   - Collect template file paths and digests for later manifest work without changing output yet.
   - Keep all validation failures before output writes, with previous output intact.

6. **Tests**
   - Cover inheritance chains, block replacement, slots, unfilled slots, duplicate slot fills, partials, macros, scopes, cycles, and missing references.
   - Cover conditions, safe paths, sorting, grouping, filters, and expression errors.
   - Cover external Jinja2 context, custom layout, missing fields, whitespace-only output, strict undefined behavior, and missing Jinja2.
   - Add sandbox tests for Python imports, file reads outside roots, environment variables, network, subprocess, time, random, attribute access, and path traversal or escaping symlinks.
   - Add deterministic-output tests across repeated builds and different RDF graph iteration orders.

### Deliverables

- Expression, condition, sorting, grouping, and filter support.
- Composition engine for blocks, slots, inheritance, partials, and macros.
- Sandboxed Jinja2 engine with restricted loader, context contract, validation, and limits.
- Phase 2 tests for composition, sandbox, safety, and determinism.

### Gate criteria

- Effective templates resolve inheritance, slots, partials, and macros before rendering, and cycle or conflict errors return exit code 2.
- External Jinja2 templates render custom Markdown with the documented context and cannot read files outside allowed roots, import modules, use the network, or access environment values.
- A Jinja2 body that renders only whitespace is omitted from parent output.
- A build with a missing or invalid template file fails before changing existing output.
- Declarative builds work when Jinja2 is not installed; Jinja2 builds report a clear error when it is absent.
- Full tests and compile checks pass, including existing data and rendering behavior.

---

## Phase 3 — Output assembly, compatibility, and delivery

**Goal:** Make document assembly template-driven, carry template identity in the manifest, complete compatibility and packaging work, and verify performance and reliability on large projects.

### Scope and tasks

1. **Template-driven document assembly**
   - Move document title, header, metadata placement, footer, section ordering, output naming, and index content into document and section templates.
   - Support `outputName` patterns with safe path validation.
   - Let templates set split mode, split thresholds, and chunk size while preserving the current defaults: split automatically for more than 200 items in a top-level array or a single document over 400,000 bytes, and default chunk size 100.
   - Generate index links and part titles from templates. Include only rendered sections and parts in the index and output files.
   - Keep split files, part numbering, heading levels, and recursive data traversal deterministic and finite.
   - Ensure stale-file cleanup removes only files listed in the previous manifest and never removes source or template files.

2. **Manifest and reproducibility**
   - Extend the build manifest with template set identity and version, template graph digest, referenced template file digests, and output metadata needed to reproduce the build.
   - Keep existing manifest fields for mode, documents, sections, and scale statistics compatible.
   - Include template data in build reports while keeping output deterministic. Do not add timestamps or machine-specific absolute paths.
   - Test rebuilds with changed templates, removed templates, mode switches, and failed builds.

3. **Compatibility and policy behavior**
   - Confirm the default template set omits missing fields and empty sections, and that project data commands, JSON shapes, IDs, storage modes, and migration need no change.
   - Support opt-in `placeholder` and `error` policies at template set or node level, including the old `_Not specified._` presentation where a project explicitly selects it.
   - Keep custom template set loading from project config and CLI overrides with the Phase 1 selection order.
   - Add warnings for unused templates or blocks. Add an optional strict mode or validation option if warnings need to fail a build.
   - Check that no template can write outside `designDir` or overwrite project data or template inputs.

4. **Packaging and documentation**
   - Package the default template set RDF and any default external template files under `se_design/data/`. Add package data entries in `pyproject.toml`.
   - Add the optional Jinja2 extra to packaging. Confirm the core install still depends only on `rdflib`.
   - Verify package-data discovery by installing the package in a temporary virtual environment and building a project from outside the repository.
   - Update `README.md` with template selection, project config keys, CLI options, default omission behavior, opt-in policies, template authoring, composition, filters, Jinja2 context and limits, template errors, manifest fields, and exit codes.
   - Update `skos/README.md`, the generator overview, and scale notes where they describe rendering or package contents. Keep the template overview and plan linked from the relevant docs.

5. **Performance and reliability review**
   - Extend the scale benchmark to include template loading, validation, default-template rendering, composition resolution, and Jinja2 rendering on a small custom template set.
   - Record timing, peak memory, output size, document count, and template validation overhead. Confirm the default large fixture remains within practical limits and document any new limits.
   - Test repeated builds for byte-identical output, manifest cleanup after failures, missing template files, malformed template RDF, sandbox errors, output-size limits, and deep recursive data.
   - Confirm failed builds leave prior design output and manifest unchanged.

6. **Final verification**
   - Run the full test suite, Python compile check, ontology verification, benchmark, and installed-package check.
   - Confirm examples and project data still use valid lowercase ULIDs and that no data schema or data command behavior regressed.
   - Check that the documented template contracts match the implemented properties, context variables, filters, errors, and manifest fields.

### Deliverables

- Template-driven single, split, chunked, index, and manifest output.
- Template set and file digests in the manifest and build reports.
- Updated packaging for default template resources and optional Jinja2 support.
- Updated README, SKOS note, overview, scale notes, and template plan cross-references as needed.
- Phase 3 tests, benchmark results, and final verification results.

### Gate criteria

- Default and custom template sets build single and split output according to template settings, with no empty sections, no empty split files, and no missing-field placeholders unless opted in.
- The manifest identifies the template set, graph digest, referenced files, and outputs, and stale cleanup remains path-safe.
- Installed-package builds find the packaged template set and work outside the repository. Declarative templates build without Jinja2; Jinja2 templates work with the optional extra and fail clearly without it.
- Existing project data requires no migration. Data commands, JSON shapes, exit codes, IDs, storage, and migration remain compatible.
- Full tests, compile checks, ontology verification, benchmark, and packaging verification pass.
- Documentation matches the implemented template vocabulary, omission default, Jinja2 contract, manifest fields, and error behavior.
