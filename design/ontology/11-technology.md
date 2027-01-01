## 12. Technology and frameworks (`technology:`)

**Purpose:** Keep technical knowledge current and version-aware.

### 12.1 Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `technology:Technology` | `core:KnowledgeObject` | Any tool, language, platform, or standard. |
| `technology:ProgrammingLanguage` | `technology:Technology` | Programming language. |
| `technology:LanguageVersion` | `core:Version` | Version of a language. |
| `technology:Runtime` | `technology:Technology` | Execution runtime. |
| `technology:RuntimeVersion` | `core:Version` | Runtime version. |
| `technology:Framework` | `technology:Technology` | Software framework. |
| `technology:FrameworkVersion` | `core:Version` | Framework version. |
| `technology:Library` | `technology:Technology` | Software library. |
| `technology:LibraryVersion` | `core:Version` | Library version. |
| `technology:Package` | `technology:Technology` | Distributed package. |
| `technology:PackageVersion` | `core:Version` | Package version. |
| `technology:Platform` | `technology:Technology` | Execution or deployment platform. |
| `technology:OperatingSystem` | `technology:Platform` | Operating system. |
| `technology:DatabaseTechnology` | `technology:Technology` | Database product or family. |
| `technology:MessageBrokerTechnology` | `technology:Technology` | Message broker product. |
| `technology:Protocol` | `technology:Standard` | Communication protocol. |
| `technology:Standard` | `technology:Technology` | Published standard. |
| `technology:Specification` | `technology:Technology` | Technical specification. |
| `technology:Toolchain` | `technology:Technology` | Set of development tools. |
| `technology:Compiler` | `technology:DevelopmentTool` | Compiler. |
| `technology:BuildTool` | `technology:DevelopmentTool` | Build tool. |
| `technology:PackageManager` | `technology:DevelopmentTool` | Package manager. |
| `technology:DevelopmentTool` | `technology:Technology` | Development tool. |
| `technology:CloudProvider` | `technology:Technology` | Cloud provider. |
| `technology:InfrastructureTechnology` | `technology:Technology` | Infrastructure product or technology. |
| `technology:VersionRange` | `core:KnowledgeObject` | Supported range of versions. |

### 12.2 Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `technology:supportsLanguage` | Object | `technology:Runtime`/`technology:Framework`/`technology:Toolchain` → `technology:ProgrammingLanguage` | Language support. |
| `technology:runsOn` | Object | `technology:Framework`/`technology:Runtime`/`core:Artifact` → `technology:Platform`/`technology:Runtime` | Hosting or execution. |
| `technology:requiresVersion` | Object | `technology:Technology`/`core:Artifact` → `technology:VersionRange`/`core:Version` | Version requirement. |
| `technology:compatibleWith` | Symmetric object | `technology:Technology` → `technology:Technology` | General compatibility. |
| `technology:deprecatedIn` | Object | `technology:Technology`/`code:Symbol` → `core:Version` | Deprecation version. |
| `technology:introducedIn` | Object | `technology:Technology`/`code:Symbol` → `core:Version` | Introduction version. |
| `technology:removedIn` | Object | `technology:Technology`/`code:Symbol` → `core:Version` | Removal version. |
| `technology:replacedBy` | Object | `technology:Technology` → `technology:Technology` | Replacement. |
| `technology:implementsSpecification` | Object | `technology:Technology` → `technology:Specification`/`technology:Standard` | Specification realization. |
| `technology:providesCapability` | Object | `technology:Technology` → `core:Capability` | Provided capability. |
| `technology:dependsOnPackage` | Object | `technology:Package`/`technology:PackageVersion` → `technology:Package`/`technology:PackageVersion` | Dependency. |
| `technology:hasVersion` | Object | `technology:Technology` → `core:Version` | Version. |
| `technology:versionRangeStart` | Datatype | `technology:VersionRange` → `xsd:string` | Lower bound. |
| `technology:versionRangeEnd` | Datatype | `technology:VersionRange` → `xsd:string` | Upper bound. |
| `technology:versionRangeIncludes` | Datatype | `technology:VersionRange` → `xsd:string` | Included version. |

Version-sensitive knowledge rule: every API, function, configuration property, and pattern can link to a supported version range. For example: `introducedIn Version 3.1`, `deprecatedIn Version 4.0`, `removedIn Version 5.0`, `documentedBy Official Documentation`, `implementedBy Source Symbol`.

---

