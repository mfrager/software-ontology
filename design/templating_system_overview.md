# RDF-Driven Templating System — Overview Design

**Status:** Overview design for extending `se-design` Markdown generation  
**Scope:** RDF template sets, optional external Jinja2 template files, composition and inheritance, omission of empty content, deterministic output, and compatibility with the current project scheme

## 1. Purpose

The current renderer uses the SKOS project scheme for tree shape and labels, and a fixed Markdown layout in `se_design/render.py`. That design is predictable, but it limits presentation changes to code edits. It also shows every top-level section and prints `_Not specified._` for missing values.

This design extends rendering into a template system. The template structure is specified as RDF. Templates select project data, control section and field layout, and compose reusable blocks. External Jinja2 template files are optional references for presentation that needs more than declarative RDF properties. The default behavior omits missing fields and omits sections that have no data.

This document describes the design and its contracts. It is not a step-by-step implementation plan.

## 2. Design principles

- **Template structure is RDF.** A template set is an RDF graph. It defines documents, sections, field presentation, item presentation, ordering, composition, conditions, and omission rules.
- **Data schema and presentation stay separate.** The project scheme defines valid project fields, keys, and ontology classes. Template sets reference those keys and classes and add presentation rules. A template does not redefine the data schema.
- **Jinja2 is optional.** Declarative RDF templates cover normal Markdown. A template node can refer to an external Jinja2 file when custom layout or formatting is needed.
- **Absent data produces no output by default.** Missing fields are omitted. Empty blocks, empty arrays, and sections with no renderable data are omitted with their headings and descriptions.
- **Output remains deterministic.** The same project RDF, template graph, template files, and options produce the same bytes. Output order comes from RDF order values and sorted keys, not from hash order, file timestamps, or random values.
- **Template files are data, not code.** Jinja2 templates run in a restricted environment. They cannot import Python modules, read arbitrary files, use the network, or change project data.
- **Template identity is reproducible.** The build manifest records template set identity, version, template graph digest, referenced template file digests, output metadata, and warnings.
- **Large projects keep current output guarantees.** Single, split, chunked, and manifest behavior remain supported. Templates can change names and section presentation, but they do not bypass validation, stale-file cleanup, or safe path rules.
- **Existing projects keep working.** A project without template settings uses the built-in default template set. The only intended visible change is the new omission default: no empty sections and no `_Not specified._` placeholders unless a template asks for them.

## 3. Three layers for rendering

| Layer | Content | Source of truth | Purpose |
| --- | --- | --- | --- |
| Data schema | Sections, keys, node kinds, labels, definitions, RDF classes and properties | Existing SKOS project scheme in `skos/project-spec-scheme.ttl` | Defines valid project data and its meaning |
| Template graph | Template set, document layout, section and field templates, bindings, composition, ordering, omission rules | RDF template file, built-in package default or project local | Defines what is rendered, in what order, and with which layout |
| External template file | Template body for one template node, such as Markdown fragments or a whole block | File referenced by `tmpl:templateFile` | Provides detailed formatting through Jinja2 |

A render takes project data, the data schema, one template set, and any referenced template files. It produces one or more Markdown documents plus the build manifest.

The template set can reference the SKOS scheme for labels and definitions. It can also override a heading or add static wording. A template does not change validation. A project field that is invalid under the data schema cannot become valid through a template.

## 4. Template set selection

A project uses one active template set for a build. Selection follows this order:

1. A template set selected by the build command or CLI option.
2. A template set named in `project.json`.
3. The built-in default template set packaged with `se-design`.

The active template set records an identifier, version, and description. The manifest records the selected template set ID, template graph digest, and referenced template file digests. This makes a generated document set reproducible and shows which presentation rules produced it.

Template sets can extend another template set. This allows a project to reuse a shared set and override only selected sections or blocks. The chain is resolved before rendering. Missing base sets, duplicate identifiers, and inheritance cycles are errors.

## 5. RDF template vocabulary

The design uses a dedicated template namespace, for example `tmpl: <https://schema.example.org/se/template#>`. The exact namespace belongs to the ontology work and follows the same versioning rules as other ontology terms. The following concepts form the model.

### 5.1 Template resource classes

| Class | Role |
| --- | --- |
| `tmpl:TemplateSet` | A complete presentation model for one or more documents. It links document templates, shared filters, defaults, and referenced files. |
| `tmpl:DocumentTemplate` | Defines a single-document or index output, its title, header, footer, metadata, and ordered sections or slots. |
| `tmpl:SectionTemplate` | Binds to one top-level section or to a reusable block. Defines its heading, description, data binding, children, and omission rule. |
| `tmpl:ObjectTemplate` | Renders a dictionary or record item, such as a requirement or module. Defines field templates, nested blocks, and item title fields. |
| `tmpl:FieldTemplate` | Renders one field, group, nested object, or array. Defines its label, order, formatting, and binding. |
| `tmpl:ItemTemplate` | Controls how one item of an array is rendered. It can match by item key, RDF class, or a safe condition. |
| `tmpl:BlockTemplate` | A named reusable fragment with an optional slot, include target, or inherited override target. |
| `tmpl:Slot` | A named insertion point in a document, section, or block. A child template can fill a slot without copying the surrounding template. |
| `tmpl:PartialTemplate` | A named fragment that can be included by other templates. |
| `tmpl:MacroTemplate` | A named macro exported for reuse by other templates or Jinja2 template files. |
| `tmpl:Filter` | A named, bounded value formatter used in templates, such as joining a list or formatting a date. |
| `tmpl:Expression` | A declarative expression object used for binding paths, conditions, loops, sorting, and grouping without embedding code in property values. |

### 5.2 Template properties

The core properties describe selection, data access, order, composition, and presentation:

| Property | Meaning |
| --- | --- |
| `tmpl:appliesTo` | Connects a template to a schema key, SKOS concept, or ontology class. This is the main selection hook. |
| `tmpl:order` | Non-negative ordering value among siblings. Ties use a stable key. |
| `tmpl:binding` | Selects the data value for a template, such as a top-level section or a field of the current item. |
| `tmpl:iterate` | Marks an array binding as repeated for each item. |
| `tmpl:condition` | A safe condition that enables or disables a template. Conditions do not modify data. |
| `tmpl:label` | Overrides a schema label when present. Otherwise the SKOS label is used. |
| `tmpl:description` | Overrides or adds the italic description for a heading. |
| `tmpl:headingLevel` | Sets a starting heading level. The renderer still caps headings at level six. |
| `tmpl:field` | Lists ordered child field templates for an object template. |
| `tmpl:section` | Lists ordered child section templates for a document template. |
| `tmpl:block` | Adds an ordered block template. |
| `tmpl:slot` | Names a slot or binds a template to a named slot. |
| `tmpl:extends` | Names a base template for inheritance. |
| `tmpl:include` | Includes a partial template at the current point. |
| `tmpl:usesMacro` | Imports a named macro template. |
| `tmpl:templateFile` | Refers to an external template file relative to an allowed template root. |
| `tmpl:engine` | Selects the template engine for a template body, such as `markdown`, `jinja2`, or a declarative renderer. |
| `tmpl:requiresData` | When true, the node renders only when its binding has data. The default is true. |
| `tmpl:missingPolicy` | Controls absent values: `omit` by default, or opt-in `placeholder` or `error`. |
| `tmpl:emptyPolicy` | Controls empty collections and empty rendered bodies. The default is `omit`. |
| `tmpl:separator` | Text placed between repeated rendered items. |
| `tmpl:prefix` and `tmpl:suffix` | Static text around a field value or block. |
| `tmpl:outputName` | Stable output path or path pattern for a document. |
| `tmpl:splitMode`, `tmpl:splitThreshold`, `tmpl:chunkSize` | Output partitioning settings for large projects. |
| `tmpl:filter` | References a named filter for a value or block. |
| `tmpl:sortBy` and `tmpl:groupBy` | Safe ordering and grouping directives for arrays. |

The vocabulary is deliberately declarative. Conditions, paths, and expressions use a small data language defined by `tmpl:Expression`. Complex presentation logic belongs in an external Jinja2 file, where it stays isolated from the RDF graph and can be validated and sandboxed.

## 6. Data binding and template matching

Templates select data in one of three ways:

- **By schema key.** For example, a section template binds to `requirements` or a field template binds to `title`. This is the normal case.
- **By vocabulary term.** For example, a template applies to every resource of class `requirement:Requirement` or every value of property `requirement:priority`. This allows the same presentation to apply across several sections.
- **By explicit path.** A safe path expression selects a nested value, such as a list item field, a nested child array, or a project metadata field. Paths use dictionary keys and array selectors only. They do not call methods or evaluate Python code.

Each template resolves to a data scope. A section scope contains its section value and project metadata. An item scope contains one array item and its parent section. A field scope contains one scalar, dictionary, or array value. Template expressions can read only their scope, documented helpers, and template metadata.

Sections and fields use schema order unless the template gives an explicit order. Reordering changes presentation only. It does not change the stored RDF order or the JSON order returned by data commands.

## 7. Presence and omission rules

Omission is a first-class part of the template model. It applies to fields, blocks, items, sections, and generated documents.

### 7.1 What counts as present

A value is present when it can supply meaningful content:

| Value | Default presence |
| --- | --- |
| Text | Present when it has at least one non-whitespace character. Empty or whitespace-only text is absent. |
| Boolean | Present. Both `true` and `false` are values. `false` is not missing. |
| Number | Present. Zero is a value. |
| Array | Present when at least one item has present content after item templates run. |
| Dictionary | Present when at least one selected field or nested block has present content. |
| Missing field or null | Absent. |
| Rendered Jinja2 body | Present when the result has non-whitespace content. A body that renders only whitespace is treated as empty. |

Presence is evaluated recursively from the leaves upward. A requirement with only a title is present. A requirement with an identifier and no other content is not present as a content item. Empty arrays and empty dictionaries do not produce headings or bullets.

### 7.2 Section omission

A section template has a data binding. By default, `tmpl:requiresData` is true. The section renders only when at least one selected value in its scope is present.

When no selected value is present:

- The section heading is not written.
- The section description is not written.
- Child blocks and child sections are not written.
- The section does not appear in an index document.
- The section does not create a split output file.

A section can contain only static content by setting `tmpl:requiresData false`. This is an explicit opt-in. A section template with text in its own body but no bound data does not render under the default rule, because the requirement says that a section with no data is omitted.

A parent section that has only empty child sections is also omitted. Its children are evaluated first. If no child or direct field has content, the parent has no renderable content.

### 7.3 Field and item omission

A field template renders its label only when its value is present. An absent field emits nothing: no label, no empty value, and no placeholder. Nested objects follow the same rule. An object heading appears only when at least one of its selected fields or blocks survives.

An array item is omitted when its template produces no present fields or static body content. An array with no surviving items is omitted. This prevents headings for empty records and empty sub-lists.

### 7.4 Missing-value policies

`tmpl:missingPolicy` allows explicit behavior changes per template node or template set:

- **`omit`** (default): produce no output for the absent value.
- **`placeholder`**: emit a fixed placeholder, such as `_Not specified._`, for missing required presentation fields.
- **`error`**: fail the build with a data error when a selected value is missing.

A placeholder policy never overrides section omission unless the section explicitly sets `requiresData false` or binds to a placeholder-eligible value. The default template set uses `omit` everywhere.

### 7.5 Project document shell

The document title and header remain when the project exists. The metadata section is treated like any other section: it appears only when at least one metadata field has content. A project with no populated sections still produces a valid title-only or title-and-metadata document. Split output contains only sections that render.

## 8. Document composition and inheritance

Template sets support composition without code duplication.

### 8.1 Ordered sections and slots

A document template lists section templates in explicit order. A section template can also contain named slots. A later template, an extending template set, or a project override can fill a slot. Slot content inherits the surrounding scope unless the slot defines a new binding.

Unfilled slots produce no output. Duplicate fill attempts for one slot are a validation error unless the template explicitly marks the slot as repeatable.

### 8.2 Inheritance

`tmpl:extends` creates a child template that inherits structure from a base template. The child can:

- replace a named block,
- fill a named slot,
- set a new label or description,
- change order or omission policy,
- add fields or sections,
- remove inherited content with an explicit suppression rule.

Inheritance is resolved before rendering. Cycles, missing bases, and conflicting overrides fail validation. The effective template graph is what the renderer uses.

### 8.3 Partials and macros

A partial template is included by another template. An include runs in the caller scope unless it declares its own binding. A macro template exports reusable named units, such as a field list, a badge line, or a table row. Macros accept only explicit parameters and cannot access project storage or template file paths.

Include and inheritance cycles are errors. Recursive data, such as nested modules or design elements, is handled by recursive data bindings, not by template recursion. This keeps rendering finite and consistent with the existing recursive data model.

## 9. External Jinja2 template files

Jinja2 is available for layout that is easier to write as a template body than as RDF triples. It is not required for the default renderer.

### 9.1 Reference model

A template node declares an engine and a file reference:

```turtle
@prefix tmpl: <https://schema.example.org/se/template#> .
@prefix ps: <https://schema.example.org/se/project-spec#> .

ex:RequirementSection a tmpl:SectionTemplate ;
    tmpl:appliesTo ps:RequirementItem ;
    tmpl:engine "jinja2" ;
    tmpl:templateFile "sections/requirement.md.j2" ;
    tmpl:requiresData true ;
    tmpl:missingPolicy "omit" .
```

The file path is relative to an allowed template root. Allowed roots are the selected template set directory, the project's template directory, and the packaged built-in template directory. Absolute paths, `..` traversal, and symlinks that leave a root are rejected. A template file can be shared by several template nodes.

The RDF node still controls selection, order, binding, omission, and composition. The Jinja2 file controls the content of that node's body. A file cannot silently add a new top-level section unless an RDF template node selects and places it.

### 9.2 Template context

The renderer gives a Jinja2 template a documented, versioned context. The context contains only plain values and helpers:

- `project`: project metadata and safe configuration values.
- `scope` or `item`: the selected value for the current template node.
- `schema`: the schema node metadata, including key, label, definition, and node kind.
- `template`: the template node metadata, including label, heading level, and options.
- `fields`, `items`, and `children`: pre-resolved child views that follow the presence and omission rules.
- `present(value)`: the presence test used by the renderer.
- Whitelisted filters and helpers, such as Markdown escaping, joining, line wrapping, and scalar formatting.
- `output`: stable output metadata such as document role and part number. It contains no timestamps or random values.

The context does not expose file-system access, environment variables, network clients, Python modules, or arbitrary object methods. Undefined values use strict handling and follow the template's missing policy. A template can read only the data that the renderer places in its context.

### 9.3 Sandbox and determinism rules

Jinja2 templates run in a sandboxed environment with a restricted loader:

- Only allowed template roots are searchable.
- Python imports, arbitrary attribute access, and dangerous built-ins are disabled.
- Time, random, environment, network, and subprocess helpers are not available.
- Iteration over mappings uses sorted keys. Data arrays keep their explicit RDF order.
- Output uses UTF-8, normalized line endings, and stable trailing-whitespace rules.
- Template syntax errors, missing files, forbidden constructs, and runtime errors fail the build before any output file is replaced.
- Template output that contains only whitespace counts as empty for parent omission.

A template can use Markdown-specific filters to escape headings, list text, code blocks, and table cells. The default mode is Markdown text, not HTML, so automatic HTML escaping is not enabled. If another output format is added later, its escaping contract belongs to that output profile.

### 9.4 When to use Jinja2

Use declarative RDF templates for ordinary field lists, headings, arrays, sections, and omission rules. Use a Jinja2 file for:

- custom tables or grouped layouts,
- multiple views of the same item,
- conditional prose inside a populated section,
- repeated layout patterns that are clearer as a template body,
- formatting that combines several present fields into one sentence or line.

A Jinja2 template still receives pruned child views by default. It can choose not to print an optional field, but it cannot force an empty section to appear when the section node requires data.

## 10. Default template set and compatibility

The built-in default template set expresses the current Markdown document structure as RDF templates. It covers the project metadata block, every existing top-level section, nested modules and elements, arrays, fields, single and split output, chunking, and the manifest.

The default changes from the current renderer in these ways:

- Missing fields are omitted instead of printed as `_Not specified._`.
- A section with no present data is omitted, including its heading and description.
- An empty array or empty object does not produce a heading or bullet list.
- Project metadata appears only when at least one metadata field has content.
- Split output and the index include only rendered sections.

Projects can restore the old display style with a template set or node that sets `tmpl:missingPolicy "placeholder"`. The data model, project files, commands, identifiers, validation rules, and exit codes do not change.

The SKOS scheme remains the authority for keys, node kinds, labels, definitions, and RDF mappings. The template set references these values and may override presentation labels or descriptions. If a project uses a custom scheme or template set, both must resolve before rendering.

## 11. Output layout, manifests, and large projects

The template system owns document assembly as well as section bodies.

- A document template defines the document title, header, footer, metadata placement, and ordered sections.
- A section template can select a file or pattern with `tmpl:outputName`. The default follows the current `NN-key.md` naming.
- Split mode uses the document template's split settings. The current automatic thresholds and chunk behavior remain the default.
- A large array can produce ordered part documents through `tmpl:chunkSize` and part patterns. Part titles use the same template options as the parent section.
- The index document lists only documents that exist after omission and assembly.
- The manifest records mode, output paths, section and part ranges, scale statistics, template set identity, graph digest, and referenced template digests.
- Stale file cleanup uses the previous manifest. A failed template validation or render leaves the previous outputs unchanged.

Template output paths use the same safe path rules as the current renderer. No template can write outside `designDir`, overwrite source files, or reference files outside allowed template roots.

## 12. Validation and error behavior

Template validation runs before data rendering and before any file write. Validation checks:

- template set and template identifiers are unique,
- all `appliesTo`, binding, include, extends, slot, and macro references resolve,
- inheritance and include graphs are acyclic,
- required slots are filled once or explicitly repeatable,
- condition and path expressions use allowed syntax and operations,
- ordering and heading levels are valid,
- external template files exist inside an allowed root,
- Jinja2 files compile in the sandbox,
- output paths stay inside the output directory,
- template-set-specific requirements are met, such as a section needing a binding when `requiresData` is true.

Template errors use the same CLI error convention as data errors: a clear `error:` message on standard error and exit code 2. A template error does not modify project data or generated output. Unused templates can produce warnings, but warnings do not fail a build unless the project chooses strict validation.

## 13. Security and reliability boundaries

The templating system keeps the existing trust boundary: project files and template files are inputs, and the renderer produces files in the design directory.

- RDF templates cannot execute code. They select and compose validated data.
- Jinja2 runs in a sandbox with a restricted loader and a whitelist of helpers and filters.
- Template files cannot read outside declared roots, write files, start processes, open sockets, or read environment secrets.
- Rendering is bounded by validation and finite data traversal. Include cycles, inheritance cycles, recursive template calls, and unbounded output expansion are rejected.
- All outputs are built in memory or a temporary location and then committed through the existing write rules. A failed build leaves prior output intact.
- Output order is stable across runs and machines. Digest values prove which template inputs produced a document.

## 14. Key design decisions

- The template graph is RDF, separate from the project data schema.
- The default template set is packaged with `se-design`; project-local template sets are optional overrides.
- Declarative RDF templates are the default presentation language.
- External Jinja2 files are optional references from RDF template nodes and run in a sandbox.
- Missing values are omitted by default; placeholders and missing-value errors are explicit opt-ins.
- Sections require data by default. A section with no data does not render its heading, description, children, index entry, or split file.
- Presence is decided recursively, including the rendered output of external templates.
- Template inheritance, slots, partials, and macros are resolved before writing output.
- Template identity and digests become part of the build manifest to preserve reproducibility.
- Existing project data, commands, identifiers, validation, and large-project output rules stay compatible.

## 15. Scope boundaries

This design covers Markdown output because that is the current product contract. The model leaves room for other output profiles, such as HTML or structured summaries, by making the document template, engine, filters, and output naming explicit. Those profiles need their own escaping and validation rules before they become supported formats.

The design does not make templates a data editing language. Templates cannot change project RDF, generate identifiers, resolve missing references, or bypass schema validation. Data changes stay in the existing CLI and project store.
