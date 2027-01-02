# se-design

RDF-backed project design specification generator and command-line tool. Project data is stored as RDF instances, edited through a JSON tree interface defined by a SKOS schema, and rendered to deterministic Markdown for coding agents.

## Requirements

- Python 3.10 or newer
- `rdflib` 7.x
- Optional: `Jinja2>=3.1` for external Jinja2 templates (`pip install -e .[templates]`)
- Optional: `agno>=2.0` for LLM commands (`pip install -e .[llm]`)
- Optional: `unified-planning>=1.0` for PDDL, ANML, and HDDL import/export and solving (`pip install -e .[planning]`)
- Optional: `laurus` for ontology index, hybrid search, and schema association (`pip install -e .[search]`)

Install from a checkout:

```bash
pip install -e .
se-design --help
```

The project-spec SKOS scheme, template vocabulary/shapes, and built-in default template set are included as package data. A source checkout also uses the copies under `skos/`.

## Project directory layout

`se-design init <dir> --name "My Project"` creates:

```text
<project>/
  project.json          project metadata, base IRI, storage mode, paths
  instances.ttl         RDF source of truth (single-file mode)
  design/               generated Markdown output
```

Optional sharded storage writes:

```text
<project>/
  shards/
    manifest.json       section shard manifest
    project.ttl         project metadata shard
    requirements.ttl    one file per populated top-level section
    ...
```

Projects that use LLM, planning, or search features also keep:

```text
<project>/
  provenance.ttl        PROV-O, prompts, runs, outputs, planning runs, and search provenance
  llm/
    analysis/           analysis packets and LLM analysis Markdown
    plans/              generated delivery plan Markdown
  planning/
    sources/            imported PDDL, Web-PDDL, ANML, or HDDL sources
    plans/              exported or solved plan files
  .se-design/
    search/
      ontology-index/   Laurus schema.toml, store/, and manifest.json
```

`provenance.ttl` uses the named graphs `urn:se-design:graph:prompts`, `urn:se-design:graph:runs`, `urn:se-design:graph:outputs`, `urn:se-design:graph:candidates`, `urn:se-design:graph:planning`, and `urn:se-design:graph:search`. Portable planning models and associated proposals stay in the normal project store. Search index metadata and association runs stay in the `search` graph. `build` reads only stored project RDF, templates, and provenance values; it never calls an LLM, starts a planning engine, opens the search index, or runs an embedding model.

`project.json` keys include `name`, `slug`, `baseIri`, `projectIri`, `rdfFile`, `designDir`, and `storage` (`single` or `sharded`). `shardDir` can override `shards`. Optional template keys are `template` (or `templateSet`), a project-relative path to an RDF template graph, and `strictTemplates` (or `strict`), a boolean that turns template validation warnings into errors.

## Instance identifiers

Every project data instance that has an `id` field uses a **lowercase ULID** value.

- Pattern: `^[0-7][0-9a-hjkmnp-tv-z]{25}$`
- Length: 26 characters
- Alphabet: Crockford Base32 without `i`, `l`, `o`, or `u`
- Layout: 10 timestamp characters from a 48-bit Unix millisecond timestamp, then 16 random characters from 80 bits
- IDs are assigned once, never derived from names or paths, and never reused
- Readable names, titles, and labels stay in `name`, `title`, `label`, and similar fields
- `dependsOn`, `ownedData`, and `references` store target IDs; `references` and `ownedData` also allow documented free-form external references
- The CLI generates a new lowercase ULID when an ingress payload omits an `id` for an identified resource. `build` never generates IDs.

## CLI usage

### Create and inspect

```bash
se-design init projects/task-manager --name "Task Manager"
se-design tree
se-design tree --path modules --json
```

### Add, update, list, and remove data

JSON payloads accept a literal JSON string, `@file.json`, or `-` for standard input.

```bash
se-design add requirements --project projects/task-manager --json @requirement.json
se-design add modules --project projects/task-manager --json '{"name":"Core"}'
se-design add elements --project projects/task-manager --json '{"name":"Root"}'
se-design update requirements/<ulid> --project projects/task-manager --json '{"priority":"high"}'
se-design list requirements --project projects/task-manager --offset 0 --limit 50 --json
se-design list requirements --project projects/task-manager --values --json
se-design remove requirements/<ulid> --project projects/task-manager
```

- Array item paths use the item identity (`id`, `name`, `title`, `term`, or `question`) or a zero-based index.
- Recursive paths use repeated `children` or `submodules` segments, for example `elements/<ulid>/children/<ulid>`.
- `add` on an existing field requires `--replace`.
- `update` deep-merges dictionaries by default; `--replace` replaces a dictionary.
- `list` prints readable text by default. JSON includes `count`, `offset`, `limit`, `returned`, and summary `items`. Full item `value` objects are omitted by default; use `--values` to include them.
- Removing the last array item leaves an empty array.

### Import, export, and convert

```bash
se-design export --project projects/task-manager --output project-data.json
se-design import --project projects/task-manager --json @project-data.json
se-design convert --from json --to rdf --project projects/task-manager --input project-data.json --output instances.ttl
se-design convert --from rdf --to json --project projects/task-manager --input instances.ttl --output project-data.json
```

`export` always prints JSON unless `--output` is given. `import` replaces all project data after validation.

### Build Markdown

```bash
se-design build --project projects/task-manager
se-design build --project projects/task-manager --json
se-design build --project projects/task-manager --split
se-design build --project projects/task-manager --single
se-design build --project projects/task-manager --chunk-size 100
se-design build --project projects/task-manager --template templates/custom.ttl
se-design build --project projects/task-manager --strict-templates
```

- Small projects use single mode: `design/design-spec.md` by default. A document template can set another safe output name or pattern.
- Split mode writes `design/index.md` by default, one document per populated section under `design/sections/`, and `design/manifest.json`. A document template can set split mode and output naming.
- Split mode is selected automatically when a top-level array has more than the template `splitThreshold` (default 200) or the single document exceeds 400,000 bytes. Template `splitMode` can be `auto`, `single`, or `split`; CLI `--split` and `--single` override it.
- Top-level arrays larger than the template `chunkSize` (default 100, or `--chunk-size`) become ordered part files. A section template can set `tmpl:outputName` to a literal path or a safe pattern.
- `design/manifest.json` records schema version, mode, document paths, output metadata and part ranges, scale statistics, template set identity/version, template graph digest, referenced template file digests, and warnings. The next build removes only stale generated files listed in the previous manifest and never removes project or template input files.
- Build validates data, hierarchy, templates, expressions, and external template files before writing any file. A failed build leaves previous output unchanged.

### Requirements, LLM, planning, and ontology search (optional)

```bash
se-design require --project projects/task-manager --scope project --text "Users must create tasks with a title."
se-design llm analyze --project projects/task-manager --scope project --output llm/analysis/overview.md
se-design llm extract --project projects/task-manager --analysis llm/analysis/overview.md --scope project
se-design llm trace --project projects/task-manager --json

se-design plan generate --project projects/task-manager --scope project --goal "Deliver the task manager." --output llm/plans/delivery-plan.md
se-design plan decode --project projects/task-manager --input llm/plans/delivery-plan.md
se-design plan render --project projects/task-manager --plan <plan-ulid>
se-design plan import --project projects/task-manager --format web-pddl --domain planning/sources/domain.pddl --problem planning/sources/problem.pddl
se-design plan solve --project projects/task-manager --problem <problem-ulid>
se-design plan validate --project projects/task-manager --problem <problem-ulid> --result <result-ulid>
se-design plan export --project projects/task-manager --problem <problem-ulid> --format pddl --output planning/plans/task-manager.pddl

se-design ontology index --project projects/task-manager
se-design ontology search --project projects/task-manager "shared task step" --section plan --section-path plan.delivery --json
se-design llm associate --project projects/task-manager --input llm/plans/delivery-plan.md --scope plans --json
se-design plan decode --project projects/task-manager --input llm/plans/delivery-plan.md --associate
```

- `llm analyze` and `plan generate` generate text without `output_schema=`. `llm extract` uses Agno `output_schema=` and converts the validated DTO to proposed RDF.
- `llm associate` and `plan decode --associate` use the `ontology-search` association mode. They read existing text and call Laurus and the fixed `sentence-transformers/all-MiniLM-L6-v2` embedding model; they do not call an LLM and do not promote proposals to `accepted`.
- `ontology search`, `llm associate`, and `plan decode --associate` require the `search` extra. If Laurus or the embedding model is unavailable they fail with exit code 2 and leave the previous index and project data intact.
- `plan import`, `plan export`, `plan solve`, and `plan validate` for PDDL, ANML, and HDDL require the `planning` extra. Web-PDDL import/export and normal plan Markdown decode work without it.
- Data errors for all commands print `error: ...` to standard error and return exit code 2. The normal `build` command has no new LLM, planning, or search dependency.

### Templates

Templates are RDF graphs that select and present project data. A project with no template setting uses the packaged default template set. Selection order is:

1. `build --template FILE` (alias `--template-set`)
2. `project.json` key `template` or `templateSet`
3. Packaged default template set

Template files must stay inside the project directory; external template files must stay inside the configured template roots. Template graph and file errors print `error:` to standard error and return exit code 2.

#### Default behavior and policies

- Missing fields produce no output and no labels. The default omits empty arrays, empty objects, empty sections, and whitespace-only rendered content.
- Sections render only when their bound data has present content. `tmpl:requiresData false` opts in to static content.
- `tmpl:missingPolicy` and `tmpl:emptyPolicy` accept `omit` (default), `placeholder`, and `error`. `placeholder` emits `_Not specified._` only for templates that select it. Policies can be set on a template set or node.
- The document title shell remains when the project exists, even when the project has no populated sections.

#### Authoring declarative templates

The vocabulary is in `skos/template-vocabulary.ttl`; shapes are in `skos/template-shapes.ttl`; the default set is `skos/default-templates.ttl`. Both repository and packaged copies under `se_design/data/` must stay identical.

A template graph declares one `tmpl:TemplateSet` linked to one `tmpl:DocumentTemplate`. Supported template nodes are `DocumentTemplate`, `SectionTemplate`, `ObjectTemplate`, `FieldTemplate`, `ItemTemplate`, `BlockTemplate`, `Slot`, `PartialTemplate`, `MacroTemplate`, `Filter`, and `Expression`. Templates bind to schema keys or ontology classes with `tmpl:appliesTo` or `tmpl:binding` and can set labels, descriptions, heading levels, order, omission policies, conditions, sorting, filtering, and separators.

`tmpl:extends` inherits from another template of the same kind. Child templates can override label/description/title, policies, order, fields, sections, and blocks. Named slots with `tmpl:slot` are replaced by later fills; an empty fill suppresses inherited content. `tmpl:include` places partial content in the caller scope. `tmpl:usesMacro` exposes a macro template. Missing references, duplicate slot fills, and inheritance/include cycles are validation errors.

Conditions, `sortBy`, and `groupBy` use a small safe expression language: paths, literals, presence checks (`present`, `missing`, `exists`, `empty`), comparisons, boolean operators, and array indexes. Method calls, imports, mutation, and unsafe attribute names are rejected. Sorting is stable; equal keys keep original array order. Mapping iteration is deterministic by sorted keys.

Filters apply in declarative templates and Jinja2. Supported filters include `scalar`, `one_line`, `join_lines`, `md_escape`, `md_heading`, `md_list`, `md_table_cell`, `md_code`, and `normalize_lines`. Arguments use a safe call form, for example `md_code('json')`, or a `tmpl:Filter` resource with `tmpl:argument`. Unknown filters and invalid arguments fail validation.

Document templates can set `tmpl:title`, `tmpl:header`, `tmpl:indexTitle`, `tmpl:indexHeader`, `tmpl:footer`, and `tmpl:outputName`. Text fields support `{project}`, `{title}`, `{slug}`, `{version}`, `{mode}`, and `{role}`. Output names support `{project}`, `{title}`, `{slug}`, `{version}`, `{mode}`, `{role}`, `{order}`, `{index}`, `{key}`, `{label}`, `{part}`, `{start}`, `{end}`, and `{total}` with optional numeric format specs such as `{part:03d}`. Paths are relative to `designDir`; absolute paths, `..`, backslashes, and `manifest.json` are rejected.

#### External Jinja2 templates

Set `tmpl:engine "jinja2"` and `tmpl:templateFile "relative/path.j2"` on a template node. Jinja2 is optional; declarative builds work without it, while a Jinja2 build without Jinja2 fails clearly.

Allowed roots are the selected template set directory, the project `templates/` directory, the packaged built-in template directory, and the repository `skos/` directory in a checkout. Absolute paths, `..` traversal, and symlinks leaving a root are rejected. Jinja2 runs in `SandboxedEnvironment` with a restricted loader, strict undefined handling, no Python imports, file access, environment, network, subprocess, time, or random helpers, a safe `range` limit (10,000 items), and a 5,000,000-byte rendered output limit. Static template references in `{% include %}`, `{% extends %}`, `{% import %}`, and `{% from %}` are validated before rendering.

The Jinja2 context provides `project`, `scope`, `item`, `schema`, `template`, `fields`, `items`, `children`, `present`, `output`, whitelisted filters/helpers, and `macros`. For a document template, `sections` contains rendered section entries (`key`, `label`, `markdown`, `lines`, and for split mode `path`, `link`, `documents`); `documents` lists output metadata. `output` includes `role`, `part`, `parts`, `mode`, and `outputName`. Mapping keys are sorted; arrays keep explicit order. A whitespace-only Jinja2 body counts as empty for omission.

#### Manifest and validation warnings

`design/manifest.json` keeps the existing `schemaVersion`, `mode`, `documents`, and `stats` fields and adds:

- `outputs`: entries with `path`, `kind` (`document`, `index`, `section`, or `part`), and section/part ranges (`section`, `label`, `part`, `parts`, `startIndex`, `endIndex`, `total`).
- `template` and `templateSet`: `iri`, `label`, `version`, `graphDigest`, `files` (`path` and `digest`), and `digests` mapping. `templateSetId`, `templateVersion`, `templateGraphDigest`, and `templateFiles` are also provided.
- `warnings`: unused template warnings.

Build reports include the same template metadata, output entries, and warnings. Warnings print as `warning:` lines to standard error but do not fail a build unless `tmpl:strict true`, `project.json` `strictTemplates: true`, or CLI `--strict-templates` (alias `--strict`) is set.

### Storage modes

The default store is one `instances.ttl` file. Optional sharded storage keeps project metadata in a small shard and one RDF file per populated top-level section.

```bash
se-design shard --project projects/task-manager
se-design unshard --project projects/task-manager
```

- `shard` converts a single-file project to sharded storage and removes `instances.ttl`.
- `unshard` converts it back to one `instances.ttl` file and removes the shard directory.
- Sharded saves compare section files and replace only changed section files.
- The shard manifest is `shards/manifest.json`. It lists section keys, files, and the top-level project-spec property for each section.

### Migrate old readable IDs

Projects created before the ULID rule can use readable IDs such as `FR-01`, `billing`, or `E-1`.

```bash
se-design migrate --project projects/legacy
```

`migrate` replaces old readable IDs with new lowercase ULIDs, rewrites `id` fields and references, and reports a mapping from old ID to new ULID. Resource IRIs are rebuilt with the new ULIDs. The project base IRI and RDF list helper names stay the same. Existing valid ULIDs are kept.

Migration is strict:

- All resource IDs must be unique. Duplicate old IDs fail.
- Every reference target in `dependsOn`, `ownedData`, and `references` must match an ID in the project or a valid existing ULID. Missing targets fail and the project file is not changed.
- Free-form external references are not mapped. Replace or remove them before migration.
- A missing or empty `id` on an identified resource receives a new ULID.
- The migrated data is validated and hierarchy-checked before saving.

## Exit codes and output shapes

- `0`: success.
- `2`: data error, validation error, template error, missing project, bad JSON, invalid ID, or invalid hierarchy. Errors print `error: <message>` to standard error.
- Argument parsing errors also return exit code 2.

All mutation commands print JSON:

- `init`: `action`, `projectDir`, `config`, `rdfFile`, `designDir`, `data`
- `add`, `update`: `action`, `path`, `nodeKind`, `value`, `ok`, `rdfFile`
- `remove`: `action`, `path`, `nodeKind`, `removed`, `ok`, `rdfFile`
- `import`: `action`, `ok`, `projectDir`, `rdfFile`, `sections`
- `shard`: `action`, `ok`, `projectDir`, `storage`, `shardDir`, `manifest`, `files`, `changed`, `sections`
- `unshard`: `action`, `ok`, `projectDir`, `storage`, `rdfFile`
- `migrate`: `action`, `ok`, `projectDir`, `storage`, `rdfFile`, `mappings`, `mapped`, `generatedIds`, `referencesUpdated`
- `ontology index`: `action`, `ok`, `rebuilt`, `reason`, `index`, `relativeIndex`, `documents`, `manifest`
- `ontology search --json`: `action`, `ok`, `query`, `limit`, `filters`, `termKinds`, `fusion`, `index`, `results`
- `llm associate --json`: `action`, `ok`, `mode`, `runIri`, `scope`, `filters`, `fusion`, `model`, `index`, `units`, `matched`, `ambiguous`, `unmatched`, `candidates`, `review`
- `build --json`: `action`, `ok`, `projectDir`, `mode`, `output`, `relativeOutput`, `documents`, `relativeDocuments`, `outputs`, `sections`, `stats`, `template`, `templateSet`, `templateSetId`, `templateVersion`, `templateGraphDigest`, `templateFiles`, `warnings`, `schemaVersion`

`list --json` returns an object with `path`, `nodeKind`, `label`, and either `children`, `fields`, `items`, or `value`. Array results include `count`, `offset`, `limit`, `returned`, and `items`.

`tree --json` returns the SKOS node shape. Recursive shapes include `recursiveRef: true`.

## Development checks

```bash
python3 -m unittest discover -s tests -v
python3 -m py_compile $(find se_design tests tools -name '*.py' -print)
python3 -m se_ontology_lib verify --json
python3 tools/benchmark_scale.py
```

The ontology verification command checks RDF structure, the ontology SKOS scheme, SHACL shapes, and examples. The benchmark reports project operations plus template loading, default-template rendering, composition resolution, and Jinja2 rendering.

To check the installed package outside the repository, install into a temporary environment and run `se-design init`/`se-design build` from that directory.
