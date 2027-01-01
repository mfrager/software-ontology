## 8. Architecture (`architecture:`)

**Purpose:** Describe systems and their structural organization, boundaries, topology, and decisions.

### 8.1 Classes

| Category | Term | Subclass of | Description |
| --- | --- | --- | --- |
| System | `architecture:System` | `core:Artifact` | Coherent collection of parts with a purpose. |
| System | `architecture:Application` | `architecture:System` | User-facing software system. |
| System | `architecture:Platform` | `architecture:System` | Shared foundation for applications. |
| System | `architecture:Service` | `architecture:System` | Independently addressable system capability. |
| Structure | `architecture:Architecture` | `core:Specification` | Structural specification of a system. |
| Structure | `architecture:Subsystem` | `core:Artifact` | Major bounded part of a system. |
| Structure | `architecture:Module` | `core:Artifact` | Cohesive functional unit. |
| Structure | `architecture:Package` | `core:Artifact` | Grouping unit for code or artifacts. |
| Structure | `architecture:Layer` | `core:KnowledgeObject` | Horizontal level in a layered architecture. |
| Boundary | `architecture:BoundedContext` | `core:KnowledgeObject` | Explicit boundary of a domain model. |
| Boundary | `architecture:SystemBoundary` | `core:KnowledgeObject` | Edge of a system. |
| Boundary | `architecture:TrustBoundary` | `core:KnowledgeObject` | Edge between trust levels; also used by `security:`. |
| Runtime | `architecture:Process` | `core:Artifact` | Running program image. |
| Runtime | `architecture:ServiceInstance` | `runtime:RuntimeInstance` | Deployed instance of a service. |
| Runtime | `architecture:Worker` | `core:Artifact` | Background processing unit. |
| Runtime | `architecture:Job` | `core:Artifact` | Scheduled or one-off task. |
| Communication | `architecture:Channel` | `core:KnowledgeObject` | Communication path. |
| Communication | `architecture:Connector` | `core:KnowledgeObject` | Connector between parts. |
| Communication | `architecture:MessageBroker` | `core:KnowledgeObject` | Message routing infrastructure. |
| Infrastructure | `architecture:Node` | `core:Artifact` | Server or execution host; also `deploy:Node`. |
| Infrastructure | `architecture:Cluster` | `core:Artifact` | Group of nodes; also `deploy:Cluster`. |
| Infrastructure | `architecture:DatabaseServer` | `deploy:DatabaseInstance` | Database host or instance. |
| Infrastructure | `architecture:Cache` | `deploy:CacheInstance` | Cache resource. |
| Design | `architecture:ArchitecturePattern` | `knowledge:Pattern` | Reusable architectural solution. |
| Design | `architecture:ArchitecturalDecision` | `core:EngineeringDecision` | Recorded architecture choice. |
| Design | `architecture:Topology` | `core:KnowledgeObject` | Arrangement of nodes and connections. |
| Integration | `architecture:ExternalSystem` | `architecture:System` | System outside the project boundary. |
| Integration | `architecture:IntegrationBoundary` | `core:KnowledgeObject` | Edge of an integrated system. |
| Integration | `architecture:Adapter` | `artifact:AdapterArtifact` | Connector between differing contracts. |
| Constraints | `architecture:DependencyRule` | `core:Constraint` | Allowed dependency direction. |
| Constraints | `architecture:LayeringRule` | `core:Constraint` | Layer access rule. |
| Constraints | `architecture:BoundaryInvariant` | `core:Invariant` | Property preserved across boundaries. |

### 8.2 Architecture pattern properties

A pattern is not just a label. It has a reusable structure and constraints.

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `architecture:problem` | Datatype | `architecture:ArchitecturePattern` → `rdf:langString` | Problem solved. |
| `architecture:context` | Datatype | `architecture:ArchitecturePattern` → `rdf:langString` | Situation where it applies. |
| `architecture:force` | Datatype | `architecture:ArchitecturePattern` → `rdf:langString` | Competing forces; repeatable. |
| `architecture:solution` | Datatype | `architecture:ArchitecturePattern` → `rdf:langString` | Core solution. |
| `architecture:structure` | Object | `architecture:ArchitecturePattern` → `core:KnowledgeObject` | Structural specification or diagram. |
| `architecture:participant` | Object | `architecture:ArchitecturePattern` → `core:KnowledgeObject` | Participating role or component. |
| `architecture:collaboration` | Datatype | `architecture:ArchitecturePattern` → `rdf:langString` | How participants work together. |
| `architecture:consequence` | Datatype | `architecture:ArchitecturePattern` → `rdf:langString` | Resulting qualities and costs. |
| `architecture:tradeoff` | Object | `architecture:ArchitecturePattern` → `knowledge:Tradeoff` | Tradeoff involved. |
| `architecture:knownLimitation` | Datatype | `architecture:ArchitecturePattern` → `rdf:langString` | Known limit. |
| `architecture:applicability` | Datatype | `architecture:ArchitecturePattern` → `rdf:langString` | When to use. |
| `architecture:technology` | Datatype | `architecture:Subsystem`/`architecture:Module` → `xsd:string` | Technology, runtime, or platform used by a subsystem or module. |
| `architecture:publicInterface` | Datatype | `architecture:Module` → `xsd:string` | Public interface exposed by a module. |
| `architecture:dependsOnModule` | Datatype | `architecture:Module` → `xsd:string` | Identifier of a module this module depends on; repeatable. |
| `architecture:ownedData` | Datatype | `architecture:Module` → `xsd:string` | Identifier or name of data owned by a module; repeatable. |

**Architecture pattern individuals (SKOS concepts):** `LayeredArchitecture`, `HexagonalArchitecture`, `CleanArchitecture`, `ModularMonolith`, `Microservices`, `EventDrivenArchitecture`, `CQRS`, `EventSourcing`, `RepositoryPattern`, `UnitOfWork`, `Saga`, `OutboxPattern`, `StranglerMigration`, `BackendForFrontend`, `APIGateway`, `MultiTenantArchitecture`, `PluginArchitecture`, `ActorModel`, `DataOrientedArchitecture`, `FunctionalCoreImperativeShell`.

### 8.3 Architecture decision record

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `architecture:decisionContext` | Datatype | `architecture:ArchitecturalDecision` → `rdf:langString` | Situation of decision. |
| `architecture:consideredAlternative` | Object | `architecture:ArchitecturalDecision` → `core:KnowledgeObject` | Option considered. |
| `architecture:chosenAlternative` | Object | `architecture:ArchitecturalDecision` → `core:KnowledgeObject` | Selected option. |
| `architecture:rejectedAlternative` | Object | `architecture:ArchitecturalDecision` → `core:KnowledgeObject` | Rejected option. |
| `architecture:rationale` | Datatype | `architecture:ArchitecturalDecision` → `rdf:langString` | Reason for choice. |
| `architecture:decisionConsequence` | Datatype | `architecture:ArchitecturalDecision` → `rdf:langString` | Expected result. |
| `architecture:decisionStatus` | Datatype | `architecture:ArchitecturalDecision` → `xsd:string` | Decision status, such as proposed, accepted, or superseded. |
| `architecture:relatedRequirement` | Object | `architecture:ArchitecturalDecision` → `requirement:Requirement` | Requirement driving decision. |
| `architecture:affectedArtifact` | Object | `architecture:ArchitecturalDecision` → `core:Artifact` | Artifact affected. |
| `architecture:decisionOwner` | Object | `architecture:ArchitecturalDecision` → `prov:Agent` | Owner. |
| `architecture:supersededBy` | Object | `architecture:ArchitecturalDecision` → `architecture:ArchitecturalDecision` | Replacement decision. |

### 8.4 Structural relationships

| Term | Domain → Range | Description |
| --- | --- | --- |
| `architecture:containsSubsystem` | `architecture:System` → `architecture:Subsystem` | Containment. |
| `architecture:containsModule` | `architecture:Subsystem`/`architecture:Module` → `architecture:Module` | Containment. |
| `architecture:containsLayer` | `architecture:Architecture` → `architecture:Layer` | Layer membership. |
| `architecture:hasBoundary` | `architecture:System` → `architecture:SystemBoundary`/`architecture:BoundedContext` | Boundary. |
| `architecture:hasTrustBoundary` | `architecture:System`/`architecture:Subsystem` → `architecture:TrustBoundary` | Trust boundary. |
| `architecture:connectsTo` | `architecture:Connector` → `architecture:Channel` | Channel connection. |
| `architecture:runsOn` | `architecture:Process`/`runtime:RuntimeService` → `architecture:Node`/`deploy:Node` | Hosting. |
| `architecture:usesTopology` | `architecture:Architecture` → `architecture:Topology` | Topology. |
| `architecture:hasDecision` | `architecture:Architecture`/`core:Artifact` → `architecture:ArchitecturalDecision` | Associated decision. |
| `architecture:realizesPattern` | `architecture:Architecture`/`core:Artifact` → `architecture:ArchitecturePattern` | Pattern realization. |
| `architecture:dependsOn` | `architecture:Subsystem`/`architecture:Module`/`architecture:Service` → `core:KnowledgeObject` | Dependency. |
| `architecture:integrates` | `architecture:System` → `architecture:ExternalSystem` | External integration. |
| `architecture:governedBy` | `architecture:Architecture`/`architecture:Subsystem` → `architecture:DependencyRule`/`architecture:LayeringRule`/`architecture:BoundaryInvariant` | Constraint. |

---



## Architecture expansion

### Additional classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `architecture:ArchitectureView` | `core:KnowledgeObject` | A representation of an architecture for a specific audience and concern. |
| `architecture:SystemContextView` | `architecture:ArchitectureView` | C4 system context view. |
| `architecture:ContainerView` | `architecture:ArchitectureView` | C4 container view. |
| `architecture:ComponentView` | `architecture:ArchitectureView` | C4 component view. |
| `architecture:DeploymentView` | `architecture:ArchitectureView` | Deployment view. |
| `architecture:DataView` | `architecture:ArchitectureView` | Data architecture view. |
| `architecture:LogicalView` | `architecture:ArchitectureView` | 4+1 logical view. |
| `architecture:ProcessView` | `architecture:ArchitectureView` | 4+1 process view. |
| `architecture:DevelopmentView` | `architecture:ArchitectureView` | 4+1 development view. |
| `architecture:PhysicalView` | `architecture:ArchitectureView` | 4+1 physical view. |
| `architecture:QualityAttributeScenario` | `requirement:NonFunctionalRequirement` | Concrete quality scenario with stimulus, response, and measure. |
| `architecture:ArchitectureTactic` | `knowledge:Pattern` | Design tactic that improves a quality attribute. |
| `architecture:SensitivityPoint` | `core:KnowledgeObject` | Design decision that strongly affects a quality attribute. |
| `architecture:TradeoffPoint` | `core:KnowledgeObject` | Design decision that affects several quality attributes in different directions. |
| `architecture:RiskTheme` | `core:KnowledgeObject` | Recurring architectural risk. |
| `architecture:ContextMap` | `core:KnowledgeObject` | Map of bounded contexts and their relationships. |
| `architecture:BoundedContextMapping` | `core:KnowledgeObject` | Relationship between two bounded contexts. |
| `architecture:UbiquitousLanguage` | `core:KnowledgeObject` | Shared language of a bounded context. |
| `architecture:UbiquitousTerm` | `knowledge:Term` | Term in a ubiquitous language. |
| `architecture:C4Level` | `skos:Concept` | Context, container, component, or code level. |

### Additional properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `architecture:hasView` | Object | `architecture:Architecture`/`architecture:System` → `architecture:ArchitectureView` | Associated architecture view. |
| `architecture:viewOf` | Object | `architecture:ArchitectureView` → `architecture:Architecture`/`architecture:System` | Represented architecture. |
| `architecture:hasQualityScenario` | Object | `architecture:Architecture`/`architecture:ArchitectureView` → `architecture:QualityAttributeScenario` | Quality scenario. |
| `architecture:hasTactic` | Object | `architecture:Architecture`/`architecture:QualityAttributeScenario` → `architecture:ArchitectureTactic` | Applied tactic. |
| `architecture:improvesAttribute` | Object | `architecture:ArchitectureTactic` → `quality:QualityAttribute` | Quality attribute improved. |
| `architecture:stimulus` | Datatype | `architecture:QualityAttributeScenario` → `rdf:langString` | Event that starts the scenario. |
| `architecture:response` | Datatype | `architecture:QualityAttributeScenario` → `rdf:langString` | Expected response. |
| `architecture:responseMeasure` | Datatype | `architecture:QualityAttributeScenario` → `xsd:string` | Measurable response. |
| `architecture:scenarioEnvironment` | Datatype | `architecture:QualityAttributeScenario` → `rdf:langString` | Context of the scenario. |
| `architecture:scenarioSource` | Object | `architecture:QualityAttributeScenario` → `core:KnowledgeObject` | Source of stimulus. |
| `architecture:scenarioArtifact` | Object | `architecture:QualityAttributeScenario` → `core:Artifact` | Stimulated artifact. |
| `architecture:hasSensitivityPoint` | Object | `architecture:Architecture`/`architecture:ArchitectureView` → `architecture:SensitivityPoint` | Sensitivity point. |
| `architecture:hasTradeoffPoint` | Object | `architecture:Architecture`/`architecture:ArchitectureView` → `architecture:TradeoffPoint` | Tradeoff point. |
| `architecture:hasRiskTheme` | Object | `architecture:Architecture`/`architecture:ArchitectureView` → `architecture:RiskTheme` | Risk theme. |
| `architecture:sensitiveTo` | Object | `architecture:SensitivityPoint` → `quality:QualityAttribute` | Affected quality attribute. |
| `architecture:tradeoffAt` | Object | `architecture:TradeoffPoint` → `quality:QualityAttribute` | Affected quality attribute. |
| `architecture:hasContextMap` | Object | `architecture:Architecture`/`architecture:System` → `architecture:ContextMap` | Context map. |
| `architecture:mapsToContext` | Object | `architecture:BoundedContextMapping` → `architecture:BoundedContext` | Target context. |
| `architecture:contextRelationship` | Object | `architecture:BoundedContextMapping` → `skos:Concept` | Relationship type such as shared kernel, customer-supplier, or anti-corruption layer. |
| `architecture:definesTerm` | Object | `architecture:UbiquitousLanguage` → `architecture:UbiquitousTerm` | Defined term. |
| `architecture:usesUbiquitousLanguage` | Object | `architecture:BoundedContext` → `architecture:UbiquitousLanguage` | Language used by context. |
| `architecture:hasC4Level` | Object | `architecture:ArchitectureView` → `architecture:C4Level` | C4 level. |
