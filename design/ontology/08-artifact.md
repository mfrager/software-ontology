## 9. Artifacts, templates, and implementations (`artifact:`)

**Purpose:** Represent reusable construction objects and their concrete realizations.

### 9.1 Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `artifact:ApplicationArtifact` | `core:Artifact` | Complete application or application-level artifact. |
| `artifact:ArchitectureArtifact` | `core:Artifact` | Architecture description or diagram. |
| `artifact:SubsystemArtifact` | `core:Artifact` | Subsystem implementation. |
| `artifact:ModuleArtifact` | `core:Artifact` | Functional module. |
| `artifact:PackageArtifact` | `core:Artifact` | Package. |
| `artifact:LibraryArtifact` | `core:Artifact` | Reusable library. |
| `artifact:ComponentArtifact` | `core:Artifact` | Software component. |
| `artifact:ServiceArtifact` | `core:Artifact` | Service. |
| `artifact:FunctionArtifact` | `core:Artifact` | Function-level artifact. |
| `artifact:ClassArtifact` | `core:Artifact` | Class-level artifact. |
| `artifact:InterfaceArtifact` | `core:Artifact` | Interface description artifact. |
| `artifact:SchemaArtifact` | `core:Artifact` | Schema artifact. |
| `artifact:ConfigurationArtifact` | `core:Artifact` | Configuration artifact. |
| `artifact:ScriptArtifact` | `core:Artifact` | Script artifact. |
| `artifact:WorkflowArtifact` | `core:Artifact` | Workflow artifact. |
| `artifact:QueryArtifact` | `core:Artifact` | Query artifact. |
| `artifact:ViewArtifact` | `core:Artifact` | UI view artifact. |
| `artifact:TemplateArtifact` | `core:Artifact` | Template container or template definition. |
| `artifact:AdapterArtifact` | `core:Artifact` | Interface or semantic adapter. |
| `artifact:PluginArtifact` | `core:Artifact` | Plugin. |
| `artifact:InfrastructureArtifact` | `core:Artifact` | Infrastructure definition. |
| `artifact:DocumentationArtifact` | `core:Artifact` | Documentation artifact. |
| `artifact:TestArtifact` | `core:Artifact` | Test code or test asset. |
| `artifact:ApplicationTemplate` | `core:Template` | Complete application composition template. |
| `artifact:ArchitectureTemplate` | `core:Template` | Architectural composition template. |
| `artifact:SubsystemTemplate` | `core:Template` | Reusable subsystem template. |
| `artifact:ModuleTemplate` | `core:Template` | Reusable functional module template. |
| `artifact:ComponentTemplate` | `core:Template` | Reusable software component template. |
| `artifact:AdapterTemplate` | `core:Template` | Interface or semantic adapter template. |
| `artifact:ConfigurationTemplate` | `core:Template` | Reusable configuration template. |
| `artifact:ExampleArtifact` | `core:Artifact` | Illustrative implementation or usage. |

`core:Implementation` is used for every concrete realization. Use an implementation class together with the matching artifact class or domain class when needed, for example `crm:TenantRepository a core:Implementation, artifact:ModuleArtifact, code:ClassArtifact`.

### 9.2 Implementation properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `artifact:hasSourceCode` | Object | `core:Artifact` → `code:SourceFile`/`code:CodeFragment` | Implementation source. |
| `artifact:hasBuildDefinition` | Object | `core:Artifact` → `deploy:BuildDefinition` | Build instructions. |
| `artifact:hasRuntimeDefinition` | Object | `core:Artifact` → `runtime:RuntimeDefinition` | Runtime description. |
| `artifact:hasConfiguration` | Object | `core:Artifact` → `core:Parameter`/`artifact:ConfigurationArtifact` | Configuration. |
| `artifact:hasDependency` | Object | `core:Artifact` → `artifact:Dependency`/`technology:PackageVersion` | Dependencies. |
| `artifact:hasPackage` | Object | `core:Artifact` → `code:Package`/`technology:Package` | Distribution package. |
| `artifact:hasEntryPoint` | Object | `core:Artifact` → `code:Function`/`code:Export` | Entry point. |
| `artifact:hasExport` | Object | `core:Artifact` → `code:Export` | Public export. |
| `artifact:hasPublicInterface` | Object | `core:Artifact` → `core:Interface` | Public boundary. |
| `artifact:hasImplementationLanguage` | Object | `core:Artifact` → `technology:ProgrammingLanguage` | Language. |
| `artifact:hasTargetPlatform` | Object | `core:Artifact` → `technology:Platform` | Target platform. |
| `artifact:hasRuntimeVersion` | Object | `core:Artifact` → `technology:RuntimeVersion`/`core:Version` | Target runtime version. |
| `artifact:hasBuildArtifact` | Object | `core:Artifact` → `artifact:BinaryArtifact`/`deploy:ReleaseArtifact` | Built result. |
| `artifact:hasGeneratedArtifact` | Object | `core:Artifact` → `core:Artifact` | Generated output. |
| `artifact:hasDocumentation` | Object | `core:Artifact` → `documentation:DocumentationPage`/`knowledge:Documentation` | Documentation. |
| `artifact:hasImplementation` | Object | `artifact:*Template` → `core:Implementation` | Reference implementation. |
| `artifact:hasImplementationReference` | Object | `core:Artifact` → `code:SourceFile`/`source:Repository` | Code location. |

### 9.3 Component and template characteristics

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `artifact:componentKind` | Object | `artifact:ComponentArtifact` → `skos:Concept` | Component kind. |
| `artifact:componentFamily` | Object | `artifact:ComponentArtifact` → `skos:Concept` | Component family. |
| `artifact:exposesInterface` | Object | `core:Artifact` → `core:Interface` | Exposed interface. |
| `artifact:consumesInterface` | Object | `core:Artifact` → `core:Interface` | Consumed interface. |
| `artifact:hasInput` | Object | `core:Interface`/`core:Artifact` → `contract:DataContract`/`core:Parameter` | Input. |
| `artifact:hasOutput` | Object | `core:Interface`/`core:Artifact` → `contract:DataContract` | Output. |
| `artifact:hasSideEffect` | Datatype | `core:Artifact` → `rdf:langString` | Observable side effect. |
| `artifact:hasLifecycle` | Object | `core:Artifact` → `data:Lifecycle`/`governance:LifecycleState` | Lifecycle behavior. |
| `artifact:hasConcurrencyModel` | Datatype | `core:Artifact` → `rdf:langString` | Concurrency behavior. |
| `artifact:hasResourceRequirement` | Object | `core:Artifact` → `runtime:ResourceRequirement` | CPU, memory, storage, and other needs. |
| `artifact:hasFailureMode` | Datatype | `core:Artifact` → `rdf:langString` | Failure mode. |
| `artifact:hasObservabilityBehavior` | Object | `core:Artifact` → `observe:ObservabilityContract` | Logs, metrics, traces. |
| `artifact:hasSecurityAssumption` | Object | `core:Artifact` → `security:SecurityAssumption` | Trust or security assumption. |
| `artifact:hasTestedConfiguration` | Object | `core:Artifact` → `test:TestedConfiguration` | Configuration covered by tests. |
| `artifact:excludesCapability` | Object | `core:Artifact` → `core:Capability` | Capability explicitly not provided. |
| `artifact:hasSlot` | Object | `artifact:Template`/`ui:Component` → `ui:Slot` | Named replaceable region. |

### 9.4 Parameter definition

A `core:Parameter` has a type, default, allowed values, constraints, and optional dependency on other parameters.

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `core:parameterType` | Object | `core:Parameter` → `data:DataType`/`contract:Schema` | Parameter type. |
| `core:defaultValue` | Datatype | `core:Parameter` → `xsd:string`/typed literal | Default value. |
| `core:allowedValue` | Datatype | `core:Parameter` → `xsd:string` | Allowed literal value; repeatable. |
| `core:required` | Datatype | `core:Parameter` → `xsd:boolean` | Whether a value is required. |
| `core:parameterDependsOn` | Object | `core:Parameter` → `core:Parameter` | Parameter dependency. |

For complex configuration, use a structured `contract:Schema` rather than many RDF literals.

**Example:** `core:RetryPolicy a core:Parameter; core:parameterType data:RetryPolicyType; core:defaultValue "exponential"; core:allowedValue "fixed", "exponential", "none"`.

---

