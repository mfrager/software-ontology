## 44. Graph layers and named graphs

Use named graphs for source, authority, lifecycle, project, and validation boundaries.

```text
urn:library:ontology:core
urn:library:ontology:data
urn:library:ontology:ui
urn:library:ontology:security

urn:library:knowledge:official-docs
urn:library:knowledge:research
urn:library:knowledge:internal

urn:library:templates:approved
urn:library:templates:experimental

urn:library:projects:crm:requirements
urn:library:projects:crm:architecture
urn:library:projects:crm:composition

urn:library:verification:crm
urn:library:evolution:roles
urn:library:evolution:templates
```

Partition by access, update, and query boundary, not by one named graph per namespace. A project-specific composition must not overwrite a global template. It creates a project-scoped specialization and records derivation from the global version.

---

