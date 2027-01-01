## 41. SHACL validation shapes

OWL defines meaning and inference. SHACL validates actual graph data against structural requirements.

| Shape | Target class | Required validation |
| --- | --- | --- |
| `ComponentTemplateShape` | `artifact:ComponentTemplate` | At least one `core:hasInterface`, one `core:providesCapability`, one `artifact:hasImplementation`. |
| `ModuleTemplateShape` | `artifact:ModuleTemplate` | Dependencies declared. |
| `DataEntityShape` | `data:Entity` | Attributes and identity defined. |
| `RelationshipShape` | `data:Relationship` | Source, target, and cardinality defined. |
| `AuthorizationPolicyShape` | `auth:Policy` | Resource, operation, and conditions defined. |
| `MetricShape` | `bi:Metric` | Formula, measure, and aggregation defined. |
| `ViewTemplateShape` | `ui:ViewTemplate` | Data source and presentation defined. |
| `ViewShape` | `ui:View` | Entity or query binding defined; layout and sections where needed. |
| `InteractionShape` | `interaction:InteractionPattern` | States and transitions defined; initial state exists. |
| `CompositionShape` | `composition:Composition` | All connections have compatible endpoint ports and contract references. |
| `VerifiedImplementationShape` | `core:Implementation` | Evidence references exact artifact version. |
| `ContractShape` | `contract:Contract` | Inputs, outputs, and obligations defined. |
| `SourceShape` | `source:Source` | Locator, authority, and retrieval metadata where available. |
| `RequirementShape` | `requirement:Requirement` | Acceptance criteria and verification method where mandatory. |
| `RecipeShape` | `composition:CompositionRecipe` | Steps, required artifacts, and verification obligations defined. |
| `TestEvidenceShape` | `test:VerificationEvidence` | Tested version, environment, result, and timestamp present. |
| `DesignTokenShape` | `design:DesignToken` | Value or alias and token type defined. |
| `AccessibilityComponentShape` | `ui:Component` | Accessibility contract and semantic role defined. |
| `EventTypeShape` | `event:EventType` | Schema, producer, and version defined. |
| `AgentRoleShape` | `agent:Role` | Purpose, input/output contract, and version defined. |
| `ContextPackageShape` | `context:ContextPackage` | Token budget, target role, source versions, and expiry present. |
| `SecurityRequirementShape` | `security:SecurityRequirement` | Control or acceptance mapping and verification method present. |

Example shape:

```turtle
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix core: <https://schema.example.org/se/core#> .
@prefix artifact: <https://schema.example.org/se/artifact#> .

artifact:ComponentTemplateShape
    a sh:NodeShape ;
    sh:targetClass artifact:ComponentTemplate ;
    sh:property [ sh:path core:hasInterface ; sh:minCount 1 ; sh:class core:Interface ] ;
    sh:property [ sh:path core:providesCapability ; sh:minCount 1 ; sh:class core:Capability ] ;
    sh:property [ sh:path artifact:hasImplementation ; sh:minCount 1 ; sh:class core:Implementation ] .
```

Some composition rules need custom validation beyond SHACL: deep interface compatibility, policy semantics, resource budgets, and behavioral invariants. Use SHACL for graph integrity and a deterministic composition validator for deeper engineering constraints.

---

