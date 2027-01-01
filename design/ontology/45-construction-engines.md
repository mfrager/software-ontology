## 45. Construction engines that consume the ontology

| Engine | Responsibility |
| --- | --- |
| Knowledge resolver | Find relevant concepts, sources, patterns. |
| Requirement compiler | Normalize and decompose requirements. |
| Domain model compiler | Build entities and relationships. |
| Architecture planner | Select architecture and boundaries. |
| Dependency resolver | Resolve capabilities and versions. |
| Composition planner | Assemble templates and modules. |
| Schema compiler | Generate database schemas and migrations. |
| Policy compiler | Generate authorization policies. |
| Query compiler | Generate data access and analytical queries. |
| Reporting compiler | Generate metrics and dashboards. |
| UI compiler | Generate views and components. |
| Interaction compiler | Generate state machines and behavior. |
| Event compiler | Generate events, subscriptions, projections. |
| Workflow compiler | Generate workflows. |
| Code generator | Materialize implementation artifacts. |
| Verification engine | Validate contracts and behavior. |
| Impact analyzer | Calculate change propagation. |
| Evolution engine | Improve templates, roles, and composition strategies. |

Engines are exposed as capabilities for dynamic roles. The ontology supplies meaning and relationships; the engines perform specialized operations.

Construction is iterative. For example, the system can create a conceptual data model, discover that reporting needs historical ownership, refine the model to add temporal membership, then regenerate affected schema and reporting artifacts. The graph supports this because it knows which artifacts depend on which specifications.

---

