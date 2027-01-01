# Scale Limits and Measurements

These measurements come from `tools/benchmark_scale.py` on Linux with Python 3.14.4. Rerun the script to measure another machine or input size.

## Reference run

Input:

- 250 top-level requirements
- one 60-level nested design element chain
- 50 modules with 49 dependency edges

Result:

| Measurement | Value |
| --- | --- |
| Single RDF file size | 446,518 bytes |
| Project import/save | 292.46 ms |
| Project load | 101.57 ms |
| Hierarchy validation | 0.45 ms |
| Paged requirement list (5 items) | 0.09 ms |
| Requirement edit, validate, and save | 268.06 ms |
| JSON export | 0.45 ms |
| Render document set | 29.93 ms |
| Peak process memory | 44,672 KiB |
| Build mode | split |
| Generated documents | 6 |
| Single-document size | 41,385 bytes |

## Template measurements

The same reference input also measures template loading, validation, composition resolution, and Jinja2 rendering:

| Measurement | Value |
| --- | --- |
| Default template set load and validation | 9.08 ms |
| Default-template render (single document) | 9.87 ms |
| Composition resolution (extends, slot, include) | 2.91 ms |
| Composition render | 10.84 ms |
| Jinja2 section render (250 requirements) | 3.24 ms |
| Default template graph digest | `1aee3117f8298cc8bc0b66ac01ef917e2643ec5495b3142e79121aada81e6836` |
| Default template warnings | 0 |

Template validation happens before output writes. Default templates use no external template files, so the default build has no template-file digests. Custom templates record graph and referenced file digests in the manifest.

## Single-file store limits

The default store keeps all project data in one `instances.ttl` file. Each edit reloads the full RDF graph, converts it to JSON, validates it, and serializes the full graph again. The cost therefore grows with total project size. The reference run shows that saving is the dominant edit cost at about 446 KB of RDF. For very large projects, use the optional sharded storage:

- `se-design shard --project DIR` converts a project to one RDF file per populated top-level section plus `shards/manifest.json`.
- `se-design unshard --project DIR` converts it back to one `instances.ttl` file.
- Sharded saves compare section files and replace only the changed section files. The current implementation still builds the full graph in memory before splitting it.

## Deep hierarchies

- Payload validation, missing-ID assignment, module validation, element validation, dependency checks, and scale statistics use iterative traversal.
- The test suite validates and assigns IDs for a 1,500-level element tree.
- The CLI test imports, edits, lists, and builds a 60-level element tree.
- Markdown rendering is iterative and the test suite renders 1,100-level module and element chains without recursion errors.
- JSON/RDF conversion still uses recursion. Very deep trees may need a higher Python recursion limit or an iterative converter in a later phase.

## Paging and output

- `list --offset` and `--limit` limit the returned array page. Array summaries omit full item values by default. Use `--values` when full values are needed.
- Builds switch to split output when a top-level array has more than the template `splitThreshold` (default 200) or the single document exceeds 400,000 bytes. Template `splitMode` can override automatic selection. Template `chunkSize` (default 100) and `--chunk-size` control how many top-level array items go into each part file.

## Template limits

- Jinja2 `range()` is limited to 10,000 items and one rendered template body is limited to 5,000,000 bytes.
- External template files must stay inside allowed template roots; absolute paths, `..`, and escaping symlinks are rejected.
- Template output paths stay inside `designDir` and cannot overwrite project data, template inputs, or `manifest.json`.
- Template expansion is finite: inheritance, include, and block cycles fail validation; Jinja2 template reference cycles fail static validation.
