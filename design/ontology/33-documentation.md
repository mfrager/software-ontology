## 33. Documentation and knowledge delivery (`documentation:`)

**Purpose:** Keep generated documentation connected to the artifacts, requirements, APIs, and decisions it describes.

### 33.1 Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `documentation:DocumentationSet` | `core:KnowledgeObject` | Collection of documentation. |
| `documentation:DocumentationPage` | `core:KnowledgeObject` | One documentation page. |
| `documentation:DocumentationSection` | `core:KnowledgeObject` | Section of a page. |
| `documentation:APIReference` | `documentation:DocumentationPage` | API reference. |
| `documentation:ArchitectureDocument` | `documentation:DocumentationPage` | Architecture document. |
| `documentation:DeploymentGuide` | `documentation:DocumentationPage` | Deployment guide. |
| `documentation:DeveloperGuide` | `documentation:DocumentationPage` | Developer guide. |
| `documentation:UserGuide` | `documentation:DocumentationPage` | User guide. |
| `documentation:Runbook` | `documentation:DocumentationPage` | Operational runbook. |
| `documentation:Tutorial` | `documentation:DocumentationPage` | Tutorial. |
| `documentation:CodeExample` | `knowledge:Example` | Example code. |
| `documentation:DecisionRecord` | `architecture:ArchitecturalDecision` | Published decision record. |
| `documentation:TroubleshootingGuide` | `documentation:DocumentationPage` | Troubleshooting guide. |
| `documentation:DocumentationGeneration` | `core:KnowledgeObject` | Documentation generation activity/result. |
| `documentation:DocumentationCoverage` | `core:KnowledgeObject` | Coverage of artifacts by documentation. |

### 33.2 Properties

| Term | Domain → Range | Description |
| --- | --- | --- |
| `documentation:documents` | `documentation:DocumentationPage`/`documentation:DocumentationSet` → `core:KnowledgeObject` | Described object. |
| `documentation:describes` | `documentation:DocumentationPage` → `core:Artifact`/`api:API`/`architecture:Architecture` | Description target. |
| `documentation:explains` | `documentation:DocumentationPage` → `knowledge:Concept`/`knowledge:Pattern` | Explanation target. |
| `documentation:demonstrates` | `documentation:Tutorial`/`documentation:CodeExample` → `core:Artifact`/`api:Operation` | Demonstrated usage. |
| `documentation:generatedFrom` | `documentation:DocumentationPage` → `core:Artifact`/`core:Specification` | Generation source. |
| `documentation:referencesArtifact` | `documentation:DocumentationPage` → `core:Artifact` | Artifact reference. |
| `documentation:referencesRequirement` | `documentation:DocumentationPage` → `requirement:Requirement` | Requirement reference. |
| `documentation:referencesAPI` | `documentation:DocumentationPage` → `api:API`/`api:Operation` | API reference. |
| `documentation:hasSection` | `documentation:DocumentationPage` → `documentation:DocumentationSection` | Section. |
| `documentation:hasPage` | `documentation:DocumentationSet` → `documentation:DocumentationPage` | Page membership. |
| `documentation:coversArtifact` | `documentation:DocumentationCoverage` → `core:Artifact`/`core:KnowledgeObject` | Covered item. |
| `documentation:coverageValue` | `documentation:DocumentationCoverage` → `xsd:decimal` | Coverage measure. |
| `documentation:generatedBy` | `documentation:DocumentationPage` → `documentation:DocumentationGeneration`/`prov:Activity` | Generator. |

A change to a public API must identify documentation that needs an update.

---

