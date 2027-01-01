### 5.3 Taxonomy and classification (`taxonomy:`)

Use SKOS for controlled vocabularies. OWL classes define meaning; SKOS schemes classify instances and can evolve independently.

#### Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `taxonomy:ConceptScheme` | `skos:ConceptScheme` | A controlled vocabulary. |
| `taxonomy:Category` | `skos:Concept` | Classification category. |
| `taxonomy:Tag` | `skos:Concept` | Free or controlled tag. |
| `taxonomy:Classification` | `core:KnowledgeObject` | Assignment of an object to a scheme concept. |

#### Concept schemes and vocabularies

| Scheme IRI | Contents | Defined in |
| --- | --- | --- |
| `taxonomy:ArtifactCategoryScheme` | Artifact categories | `artifact:` |
| `taxonomy:EngineeringDomainScheme` | Engineering domains (`core:EngineeringDomain` individuals) | `core:` |
| `taxonomy:AbstractionLevelScheme` | Abstraction levels | `core:` |
| `taxonomy:BusinessDomainScheme` | Business domains | `domain:` |
| `taxonomy:ArchitecturePatternScheme` | Architecture patterns | `architecture:` |
| `taxonomy:ViewFamilyScheme` | UI view families | `ui:` |
| `taxonomy:InteractionFamilyScheme` | Interaction families | `interaction:` |
| `taxonomy:ComponentFamilyScheme` | Component families | `ui:` |
| `taxonomy:QualityAttributeScheme` | Quality attributes | `quality:` |
| `taxonomy:SecurityControlFamilyScheme` | Security control families | `security:` |
| `taxonomy:TechnologyCategoryScheme` | Technology categories | `technology:` |
| `taxonomy:LifecycleStateScheme` | Lifecycle states | `governance:` |
| `taxonomy:MaturityLevelScheme` | Maturity levels | `governance:` |
| `taxonomy:VerificationMethodScheme` | Verification methods | `test:` |
| `taxonomy:SourceAuthorityScheme` | Source authority categories | `source:` |
| `taxonomy:CompatibilityDimensionScheme` | Compatibility dimensions | `composition:` |
| `taxonomy:DataClassificationScheme` | Data classifications | `data:` |

Engineering domain individuals include `core:SecurityDomain`, `core:DataModelingDomain`, `core:UIDesignDomain`, `core:DeploymentDomain`, `core:KnowledgeManagementDomain`, `core:RequirementsDomain`, `core:ArchitectureDomain`, `core:CompositionDomain`, `core:VerificationDomain`, `core:RuntimeDomain`, and `core:EvolutionDomain`. An object can have several `core:engineeringDomain` values.

The three independent classifications:

| Dimension | Question | Property | Controlled by |
| --- | --- | --- | --- |
| Artifact type | What kind of thing is it? | `rdf:type` | OWL class hierarchy |
| Abstraction level | How broad or detailed? | `core:abstractionLevel` | `core:AbstractionLevel` individuals |
| Engineering domain | What subject does it concern? | `core:engineeringDomain` | `core:EngineeringDomain` individuals |

---

