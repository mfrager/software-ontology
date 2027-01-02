# Software Engineering Knowledge Ontology — Index

This is the top-level index for the split ontology specification. Each file is one module or one reference section. The index lists top-level categories only; it does not list every entity.

## Foundations and conventions

| File | Module | Purpose |
| --- | --- | --- |
| [00-conventions.md](00-conventions.md) | Conventions | Scope, modeling principles, naming, namespace registry, dependency order |
| [01-core.md](01-core.md) | `core:` | Identity, metadata, abstraction levels, versions, foundational relations |
| [04-taxonomy.md](04-taxonomy.md) | `taxonomy:` | SKOS schemes and classification |
| [35-provenance.md](35-provenance.md) | `provenance:` | Sources, derivation, confidence, statement annotations |
| [65-meta.md](65-meta.md) | `meta:` | Module definitions, term records, mappings, deprecations, releases |

## Knowledge, requirements, and domain

| File | Module | Purpose |
| --- | --- | --- |
| [02-knowledge.md](02-knowledge.md) | `knowledge:` | Concepts, principles, facts, patterns, decisions, documentation |
| [03-source.md](03-source.md) | `source:` | Documents, repositories, citations, extraction, authority |
| [05-requirement.md](05-requirement.md) | `requirement:` | Requirements, goals, acceptance criteria, trace links |
| [06-domain.md](06-domain.md) | `domain:` | Business domains, capabilities, processes, rules, lifecycles |

## Architecture, artifacts, and composition

| File | Module | Purpose |
| --- | --- | --- |
| [07-architecture.md](07-architecture.md) | `architecture:` | Systems, boundaries, views, patterns, decisions, context maps |
| [08-artifact.md](08-artifact.md) | `artifact:` | Templates, artifacts, implementations, parameters |
| [09-contract.md](09-contract.md) | `contract:` | Interfaces, schemas, pre/postconditions, assumptions, guarantees |
| [10-composition.md](10-composition.md) | `composition:` | Assembly, connections, recipes, compatibility, adapters |
| [11-technology.md](11-technology.md) | `technology:` | Languages, frameworks, platforms, versions |
| [12-code.md](12-code.md) | `code:` | Repositories, files, symbols, code links |

## Data, security, identity, and tenancy

| File | Module | Purpose |
| --- | --- | --- |
| [13-data.md](13-data.md) | `data:` | Entities, relationships, schemas, temporal data, data products |
| [14-auth.md](14-auth.md) | `auth:` | Roles, permissions, policies, conditions, decisions |
| [15-security.md](15-security.md) | `security:` | Threats, controls, vulnerabilities, keys, supply chain |
| [49-privacy.md](49-privacy.md) | `privacy:` | Consent, processing, retention, data-subject rights |
| [50-identity.md](50-identity.md) | `identity:` | Identity providers, accounts, credentials, sessions, tokens |
| [51-tenancy.md](51-tenancy.md) | `tenancy:` | Tenants, isolation, quotas, regions, cross-tenant access |

## Applications and experience

| File | Module | Purpose |
| --- | --- | --- |
| [16-bi.md](16-bi.md) | `bi:` | Metrics, semantic models, reports, dashboards, exports |
| [17-api.md](17-api.md) | `api:` | APIs, endpoints, operations, schemas, webhooks |
| [18-event.md](18-event.md) | `event:` | Events, subscriptions, projections, workflows, human tasks |
| [19-ui.md](19-ui.md) | `ui:` | Information architecture, views, components, table models |
| [20-layout.md](20-layout.md) | `ui:` layout | Layouts, regions, grids, breakpoints, responsive rules |
| [21-interaction.md](21-interaction.md) | `interaction:` | Interaction patterns, state machines, feedback, gestures |
| [22-design.md](22-design.md) | `design:` | Design systems, tokens, themes, visual states |
| [23-accessibility.md](23-accessibility.md) | `accessibility:` | Standards, criteria, roles, keyboard, focus, findings |
| [58-form.md](58-form.md) | `form:` | Forms, fields, validation, drafts, submissions |
| [59-file.md](59-file.md) | `file:` | Files, blobs, uploads, storage, malware scans, renditions |
| [60-comm.md](60-comm.md) | `comm:` | Message templates, email, SMS, push, receipts, preferences |
| [61-collab.md](61-collab.md) | `collab:` | Comments, threads, mentions, presence, sharing, feeds |
| [62-search.md](62-search.md) | `search:` | Indexes, chunks, retrieval pipelines, ranking, relevance |

## Quality, verification, and reliability

| File | Module | Purpose |
| --- | --- | --- |
| [24-quality.md](24-quality.md) | `quality:` | Quality attributes, metrics, profiles, assessments |
| [25-test.md](25-test.md) | `test:` | Tests, suites, coverage, results, evidence, visual checks |
| [53-reliability.md](53-reliability.md) | `reliability:` | Failure modes, fault trees, resilience patterns, chaos tests |
| [54-performance.md](54-performance.md) | `performance:` | Workloads, benchmarks, budgets, bottlenecks, capacity |
| [64-formal.md](64-formal.md) | `formal:` | Formal specs, temporal properties, refinement, proofs |

## Delivery, infrastructure, and operations

| File | Module | Purpose |
| --- | --- | --- |
| [26-deploy.md](26-deploy.md) | `deploy:` | Deployments, environments, infrastructure, backup, failover |
| [27-runtime.md](27-runtime.md) | `runtime:` | Runtime services, processes, jobs, on-call, escalation |
| [28-observe.md](28-observe.md) | `observe:` | Logs, metrics, traces, alerts, SLOs, error budgets |
| [66-delivery.md](66-delivery.md) | `delivery:` | Projects, work items, estimates, sprints, capacity |
| [67-support.md](67-support.md) | `support:` | Support cases, queues, SLAs, triage, defects, root causes |
| [71-hardware.md](71-hardware.md) | `hardware:` | Hardware inventory, components, system specs, racks, firmware |
| [72-os.md](72-os.md) | `os:` | OS families, images, kernels, filesystems, services, users |
| [73-network.md](73-network.md) | `network:` | Networks, subnets, addresses, DNS, firewall, mesh, links |
| [74-package.md](74-package.md) | `package:` | Package specs, categories, repos, dependencies, installs |
| [75-devops.md](75-devops.md) | `devops:` | Pipelines, builds, gates, IaC, GitOps, drift, rollouts |
| [76-ops.md](76-ops.md) | `ops:` | Service catalog, CMDB, changes, incidents, problems, shifts |
| [68-extensibility.md](68-extensibility.md) | `extensibility:` | Extension points, hooks, plugins, custom objects, marketplace |
| [69-commerce.md](69-commerce.md) | `commerce:` | Products, plans, prices, subscriptions, entitlements, invoices |
| [70-finops.md](70-finops.md) | `finops:` | Cost models, budgets, allocation, chargeback, forecasts |

## Intelligence, experimentation, and adaptation

| File | Module | Purpose |
| --- | --- | --- |
| [36-agent.md](36-agent.md) | `agent:` | Roles, prompts, tools, workflows, evaluations, failure types |
| [37-context.md](37-context.md) | `context:` | Context packages, recursive investigation, transcripts |
| [38-evolution.md](38-evolution.md) | `evolution:` | Mutations, experiments, fitness, promotion, rollback |
| [48-ai.md](48-ai.md) | `ai:` | Models, prompts, inference, embeddings, guardrails, drift |
| [52-experiment.md](52-experiment.md) | `experiment:` | Feature flags, rollouts, experiments, feature models |
| [29-governance.md](29-governance.md) | `governance:` | Lifecycle, maturity, reviews, proposals, change impact |
| [63-decision.md](63-decision.md) | `decision:` | Decision models, rule sets, hit policies, explanations |

## Shared concepts and compliance

| File | Module | Purpose |
| --- | --- | --- |
| [30-license.md](30-license.md) | `license:` | Licenses, obligations, compatibility, IP |
| [31-i18n.md](31-i18n.md) | `i18n:` | Locales, translations, time zones, formats, direction |
| [32-lineage.md](32-lineage.md) | `lineage:` | Data quality, lineage, assessments, anomalies |
| [33-documentation.md](33-documentation.md) | `documentation:` | Documentation sets, pages, generation, coverage |
| [34-human.md](34-human.md) | `human:` | Personas, goals, tasks, journeys, usability |
| [55-time.md](55-time.md) | `time:` | Instants, intervals, recurrence, calendars, SLA windows |
| [56-measure.md](56-measure.md) | `measure:` | Quantities, units, currency, conversion, rounding |
| [57-geo.md](57-geo.md) | `geo:` | Places, jurisdictions, addresses, boundaries, residency |

## LLM and planning extensions

| File | Module | Purpose |
| --- | --- | --- |
| [77-plan.md](77-plan.md) | `plan:` | Portable planning models and delivery plan trees |
| [78-llm.md](78-llm.md) | `llm:` | Prompts, messages, tools, structured outputs, DSPy flows, schema association |

## Cross-cutting reference

| File | Purpose |
| --- | --- |
| [39-bridge-objects.md](39-bridge-objects.md) | First-class bridge objects and the four representations of a capability |
| [40-consistency-rules.md](40-consistency-rules.md) | Cross-domain consistency rules |
| [41-shacl-shapes.md](41-shacl-shapes.md) | SHACL validation shape requirements |
| [42-query-catalog.md](42-query-catalog.md) | Competency questions and graph query patterns |
| [43-standards-reasoning.md](43-standards-reasoning.md) | Standards alignment and reasoning strategy |
| [44-graph-layers.md](44-graph-layers.md) | Graph layers and named-graph organization |
| [45-construction-engines.md](45-construction-engines.md) | Deterministic engines that consume the ontology |
| [46-integrated-example.md](46-integrated-example.md) | Linked CRM contact management example |
| [47-roadmap.md](47-roadmap.md) | Implementation roadmap and acceptance criteria |
