## 1. Scope

The ontology describes an **engineering knowledge operating system**. It connects four kinds of reusable knowledge:

1. **Declarative knowledge** — what things mean, how they relate, and what constraints apply.
2. **Procedural knowledge** — how to construct, configure, and connect things.
3. **Executable knowledge** — code, templates, queries, policies, and workflows.
4. **Empirical knowledge** — what worked, what failed, and what evidence supports a claim.

The graph spans five logical layers:

| Layer | Contents |
| --- | --- |
| L1 Knowledge | Concepts, principles, facts, sources, patterns, documentation, research findings |
| L2 Specification | Requirements, domain models, contracts, policies, invariants, design rules, acceptance criteria |
| L3 Artifact and composition | Templates, implementations, components, modules, dependencies, connections, configurations |
| L4 Execution and verification | Tasks, role instances, builds, deployments, test runs, metrics, evidence, runtime events |
| L5 Evolution | Versions, mutations, evaluations, feedback, decisions, promotions, rollbacks, lineage |

A resource can cross layers. Its identity and authoritative description must stay unambiguous.

The ontology must support these system operations:

| Operation | Graph operation |
| --- | --- |
| Discover relevant knowledge | Search concepts, patterns, sources, artifacts |
| Find suitable templates | Match capabilities and contracts |
| Refine an architecture | Traverse `decomposesInto` and `refines` |
| Reuse a module | Find compatible implementations |
| Compose modules | Build composition and connection objects |
| Resolve dependencies | Traverse `requires`, `dependsOn`, and `providesCapability` |
| Generate database schema | Compile data entities and relationships |
| Generate authorization | Compile roles, permissions, and policies |
| Generate reporting | Compile metric, query, and visualization definitions |
| Generate UI | Compile view, component, layout, and interaction templates |
| Generate real-time behavior | Compile events, subscriptions, projections, workflows |
| Verify the result | Traverse contracts, invariants, test specs, and evidence |
| Analyze change impact | Follow requirement, dependency, and derivation edges |
| Evolve the library | Create versions, proposals, evaluations, and lineage |

---

## 2. Modeling principles

1. **Graph, not folder hierarchy.** Abstraction level, artifact type, and engineering domain are independent dimensions. An object can have several.
2. **Separate knowledge, specification, template, implementation, and evidence.** A principle, a requirement, a reusable template, a concrete implementation, and a test run are different kinds of thing.
3. **Composition is explicit.** Connections, ports, adapters, bindings, dependencies, and configuration are first-class objects.
4. **Capabilities are first-class.** Do not use loose labels such as `"email"`. Multiple implementations can provide one capability under different constraints.
5. **Modules are independent but connected.** Each module can be imported alone and shares the core vocabulary.
6. **Reuse standards where they fit.** OWL 2 RL subset, SHACL, SKOS, PROV-O, DCAT 3, ODRL 2.2, DQV, OpenAPI, AsyncAPI, OpenTelemetry, CycloneDX, WCAG/WAI-ARIA, OWASP ASVS, NIST SSDF.
7. **OWL defines meaning; SHACL validates structure; deterministic engines do the engineering decisions.** Do not encode policy evaluation, constraint solving, or planning in OWL.
8. **Version every artifact independently from its logical identity.** A composition pins exact versions.
9. **Verification is scoped evidence, not a label.** A claim applies to an exact artifact version and configuration.
10. **Provenance and confidence are first-class**, at resource level and where needed at statement level.
11. **Recipes are reusable construction strategies**, not just templates.

### Naming conventions

| Item | Convention | Example |
| --- | --- | --- |
| Class | PascalCase, singular | `ui:CollectionView` |
| Object property | camelCase, verb phrase | `ui:representsEntity` |
| Datatype property | camelCase | `core:confidence` |
| Named individual / SKOS concept | PascalCase | `core:ArchitectureLevel` |
| Datatype | XSD where possible | `xsd:decimal`, `xsd:dateTime` |
| Inverse pairs | Declare one `owl:inverseOf` | `core:composedOf` / `core:partOf` |
| Symmetric | Declare `owl:SymmetricProperty` | `core:alternativeTo`, `core:compatibleWith` |

### Source-term reconciliation

The two source design documents use some synonymous names. This spec uses the canonical term in the tables and keeps the source name here for migration.

| Canonical term | Source synonym or variant |
| --- | --- |
| `core:confidence` | `se:hasConfidence`, `se:confidence` |
| `core:qualityScore` | `se:qualityScore` |
| `core:hasMaturityLevel` | `se:maturity`, `se:maturityLevel` |
| `core:hasLifecycleState` | `se:status`, `se:lifecycleState` |
| `prov:hasSource` (as `prov:hasSource`) | `se:source`, `prov:source` |
| `test:VerificationEvidence` | `verify:EvidenceRecord`, `se:Evidence` |
| `test:TestCoverage` | `verify:Coverage`, `test:coverage` |
| `composition:Connection` | connection record in a `Composition` |
| `core:derivedFrom` | `se:derivation`, `prov:wasDerivedFrom` (subproperty) |

All terms in this spec use module-local names. When the same concept appears in more than one module, the canonical owner module is named and other modules reference it.

---

## 3. Namespace registry

Base pattern: `https://schema.example.org/se/<module>#`

| # | Prefix | Module | Responsibility | Primary source |
| --- | --- | --- | --- | --- |
| 01 | `core:` | Core semantics | Identity, classification, metadata, foundational relations | Ontology 1 §1–2; Ontology 2 §3, §39 |
| 02 | `knowledge:` | Knowledge management | Concepts, principles, facts, documentation | Ontology 1 §1; Ontology 2 §3 |
| 03 | `source:` | Source management | Documents, repositories, citations, extraction | Ontology 2 §4 |
| 04 | `taxonomy:` | Classification | SKOS schemes, categories, abstraction levels | Ontology 1 §2, §14; Ontology 2 §2 |
| 05 | `requirement:` | Requirements | Functional and nonfunctional requirements | Ontology 2 §5 |
| 06 | `domain:` | Domain modeling | Business domains, concepts, rules | Ontology 2 §6 |
| 07 | `architecture:` | Architecture | Systems, subsystems, boundaries, topology | Ontology 2 §7 |
| 08 | `artifact:` | Artifacts | Templates, modules, components, implementations | Ontology 1 §3; Ontology 2 §8 |
| 09 | `composition:` | Composition | Assembly, connections, adapters, alternatives, recipes | Ontology 1 §3, §17; Ontology 2 §9 |
| 10 | `contract:` | Contracts | Interfaces, schemas, pre/postconditions, invariants | Ontology 1 §3; Ontology 2 §8–9 |
| 11 | `technology:` | Technology | Languages, frameworks, libraries, platforms | Ontology 2 §10 |
| 12 | `code:` | Source code | Packages, files, symbols, functions | Ontology 2 §11 |
| 13 | `data:` | Data architecture | Entities, attributes, relationships, databases | Ontology 1 §4; Ontology 2 §12 |
| 14 | `auth:` | Authorization | RBAC, ABAC, relationship policies | Ontology 1 §5; Ontology 2 §13 |
| 15 | `bi:` | Business intelligence | Metrics, queries, reports, dashboards | Ontology 1 §6; Ontology 2 §14 |
| 16 | `api:` | APIs | Endpoints, operations, protocols, schemas | Ontology 2 §15 |
| 17 | `event:` | Events and workflow | Event types, subscriptions, projections, workflows | Ontology 1 §9; Ontology 2 §16 |
| 18 | `ui:` | User interfaces | Views, components, layouts, navigation | Ontology 1 §7; Ontology 2 §17–19 |
| 19 | `interaction:` | Interactions | State machines, gestures, feedback, actions | Ontology 1 §8; Ontology 2 §20 |
| 20 | `design:` | Design systems | Tokens, typography, color, motion, style rules | Ontology 1 §10; Ontology 2 §21 |
| 21 | `accessibility:` | Accessibility | WCAG criteria, keyboard behavior, semantics | Ontology 2 §22 |
| 22 | `security:` | Security engineering | Threats, controls, vulnerabilities, supply chain | Ontology 2 §13, §25 |
| 23 | `quality:` | Quality engineering | Quality attributes and engineering metrics | Ontology 2 §23 |
| 24 | `test:` | Testing and verification | Test cases, suites, coverage, results, evidence | Ontology 1 §11; Ontology 2 §24 |
| 25 | `deploy:` | Delivery and deployment | Builds, environments, infrastructure | Ontology 2 §26 |
| 26 | `runtime:` | Runtime operations | Services, processes, jobs, dependencies | Ontology 2 §27 |
| 27 | `observe:` | Observability | Logs, metrics, traces, alerts, SLOs | Ontology 2 §27 |
| 28 | `governance:` | Governance | Lifecycle, approval, ownership, licensing status | Ontology 2 §31 |
| 29 | `agent:` | Agent engineering | Roles, tools, prompts, execution graphs | Ontology 2 §28 |
| 30 | `evolution:` | System evolution | Feedback, optimization, versions, adaptation | Ontology 2 §30 |
| 31 | `provenance:` | Provenance | Sources, derivation, confidence, history | Ontology 1 §12; PROV-O |
| 32 | `context:` | RLM context compiler | Context packages, investigations, transcripts | Ontology 2 §29 |
| 33 | `license:` | Licensing and IP | Licenses, obligations, compatibility | Ontology 2 §32 |
| 34 | `i18n:` | Internationalization | Locales, translations, formats, direction | Ontology 2 §33 |
| 35 | `lineage:` | Data quality and lineage | Quality rules, lineage, assessments | Ontology 2 §34 |
| 36 | `documentation:` | Documentation delivery | Generated docs linked to artifacts | Ontology 2 §35 |
| 37 | `human:` | Human factors and usability | Personas, goals, tasks, journeys, usability | Ontology 2 §36 |
| 38 | `ai:` | AI and model engineering | Models, prompts, inference, evaluation, AI safety | Expansion |
| 39 | `privacy:` | Privacy and consent | Consent, processing, retention, data-subject rights | Expansion |
| 40 | `identity:` | Identity and authentication | Providers, accounts, credentials, sessions, tokens | Expansion |
| 41 | `tenancy:` | Multi-tenancy | Tenants, isolation, quotas, regions, cross-tenant access | Expansion |
| 42 | `experiment:` | Experimentation and variability | Feature flags, rollouts, experiments, feature models | Expansion |
| 43 | `reliability:` | Reliability | Failure modes, resilience patterns, chaos tests | Expansion |
| 44 | `performance:` | Performance | Workloads, benchmarks, budgets, bottlenecks, capacity | Expansion |
| 45 | `time:` | Time | Instants, intervals, recurrences, calendars, SLA windows | Expansion |
| 46 | `measure:` | Measure and units | Quantities, units, currency, conversion, rounding | Expansion |
| 47 | `geo:` | Geography and jurisdiction | Places, addresses, boundaries, residency zones | Expansion |
| 48 | `form:` | Forms | Form definitions, fields, validation, submissions | Expansion |
| 49 | `file:` | Files and media | Files, blobs, uploads, storage, malware scans, renditions | Expansion |
| 50 | `comm:` | Communication | Templates, email, SMS, push, receipts, preferences | Expansion |
| 51 | `collab:` | Collaboration | Comments, threads, mentions, presence, sharing, feeds | Expansion |
| 52 | `search:` | Search and retrieval | Indexes, chunks, retrieval pipelines, ranking, relevance | Expansion |
| 53 | `decision:` | Business rules and decisions | Decision models, rule sets, hit policies, explanations | Expansion |
| 54 | `formal:` | Formal contracts and verification | Formal specs, temporal properties, proofs, counterexamples | Expansion |
| 55 | `meta:` | Meta-ontology and alignment | Modules, term records, mappings, deprecations, proposals | Expansion |
| 56 | `delivery:` | Project delivery | Projects, work items, estimates, sprints, capacity | Expansion |
| 57 | `support:` | Support and service management | Cases, queues, SLAs, triage, defects, root causes | Expansion |
| 58 | `extensibility:` | Extensibility and marketplace | Extension points, hooks, plugins, custom objects, listings | Expansion |
| 59 | `commerce:` | Commerce and entitlements | Products, plans, prices, subscriptions, invoices | Expansion |
| 60 | `finops:` | Cost and financial operations | Cost models, budgets, allocation, chargeback, forecasts | Expansion |
| 61 | `hardware:` | Hardware inventory and specs | Assets, components, system specs, racks, firmware, warranty | DevOps expansion |
| 62 | `os:` | Operating system specs | OS families, images, kernels, filesystems, services, users | DevOps expansion |
| 63 | `network:` | Network specs | Networks, subnets, addresses, DNS, firewall, mesh, links | DevOps expansion |
| 64 | `package:` | System packages | Package specs, categories, repos, dependencies, installs | DevOps expansion |
| 65 | `devops:` | DevOps engineering | Pipelines, builds, gates, IaC, GitOps, drift, rollouts | DevOps expansion |
| 66 | `ops:` | IT operations and service management | Service catalog, CMDB, changes, incidents, problems, shifts | DevOps expansion |
| 67 | `plan:` | Portable planning and delivery plans | Planning domains, problems, runs, results, delivery plan trees | Design extensions |
| 68 | `llm:` | LLM provenance and schema association | Prompts, messages, tools, structured outputs, DSPy flows, association | Design extensions |

### External vocabularies

| Prefix | IRI | Use |
| --- | --- | --- |
| `rdf:` | `http://www.w3.org/1999/02/22-rdf-syntax-ns#` | RDF |
| `rdfs:` | `http://www.w3.org/2000/01/rdf-schema#` | Labels, comments, subclass |
| `owl:` | `http://www.w3.org/2002/07/owl#` | Classes, properties, axioms |
| `xsd:` | `http://www.w3.org/2001/XMLSchema#` | Datatypes |
| `skos:` | `http://www.w3.org/2004/02/skos/core#` | Taxonomies and controlled vocabularies |
| `prov:` | `http://www.w3.org/ns/prov#` | Provenance |
| `sh:` | `http://www.w3.org/ns/shacl#` | Validation |
| `dct:` | `http://purl.org/dc/terms/` | Catalog metadata |
| `odrl:` | `http://www.w3.org/ns/odrl/2/` | Policy permissions/prohibitions/obligations |
| `dqv:` | `http://www.w3.org/ns/dqv#` | Data quality |
| `dcat:` | `http://www.w3.org/ns/dcat#` | Dataset catalogs |

Every RDF module declares `owl:Ontology` with `owl:versionInfo`, `dct:title`, `dct:description`, `owl:imports` for the modules it needs. Domain data uses separate namespaces such as `crm:`, `commerce:`, and `workflow:`.

### Module dependency order

```
core, taxonomy, provenance, time, measure, geo
  → knowledge, source, requirement, domain
  → artifact, contract, composition, architecture
  → technology, code, data, auth, security, bi, api, event
  → identity, tenancy, privacy, ai, search
  → ui, interaction, design, accessibility, form, file, comm, collab
  → quality, test, performance, reliability, deploy, runtime, observe
  → hardware, os, network, package, devops, ops, support
  → experiment, decision, formal, delivery, extensibility, commerce, finops
  → governance, license, i18n, lineage, documentation, human, meta
  → agent, context, evolution
```

A UI-only context can load `core`, `taxonomy`, `knowledge`, `artifact`, `contract`, `ui`, `interaction`, `design`, and `accessibility` without loading deployment or database modules.

---

