## 43. Standards alignment and reasoning strategy

### 43.1 Standards and vocabularies

| Standard | Recommended use |
| --- | --- |
| OWL 2 | Classes, properties, axioms, semantic relations. Use an OWL 2 RL-compatible subset. |
| RDF 1.2 | Graph data model. |
| SPARQL | Querying; include property paths for traceability. |
| SHACL | Structural and semantic validation. |
| SHACL 1.2 | Integration target for inference rules and form UI where it fits. |
| SKOS | Taxonomies, controlled vocabularies, alternate labels, broader/narrower. |
| PROV-O | Provenance and derivation. |
| DCAT 3 | Catalogs of datasets and knowledge assets. |
| ODRL 2.2 | Permissions, prohibitions, obligations, constraints. |
| DQV | Data quality measurements and assessments. |
| OpenAPI | HTTP API descriptions; link from `api:`. |
| AsyncAPI | Event-driven interface descriptions; link from `api:`/`event:`. |
| Design Tokens Format | Token interchange; link from `design:`. |
| OpenTelemetry semantic conventions | Observability names and meanings. |
| OWASP ASVS | Security verification requirements. |
| NIST SSDF | Secure development lifecycle requirements. |
| CycloneDX | SBOM and dependency inventories. |
| WCAG / WAI-ARIA | Accessibility criteria and authoring practices. |

### 43.2 Reasoning strategy

| Layer | Approach |
| --- | --- |
| Core ontology | OWL 2 RL-compatible subset. |
| Taxonomies | SKOS. |
| Structural validation | SHACL. |
| Inference | OWL RL plus controlled graph rules. |
| Complex compatibility | Deterministic constraint engine. |
| Planning | Task DAG and composition solver. |
| Runtime policy evaluation | Dedicated authorization engine. |
| Historical provenance | PROV-O and named graphs. |
| Large-scale retrieval | SPARQL plus indexed search and embeddings. |
| Storage and querying | Oxigraph or equivalent RDF store. |

Use deliberate constraints: explicit materialized inferences, SHACL validation, and specialized Rust engines for composition and policy. OWL must not attempt to solve every combinatorial or runtime problem.

---

