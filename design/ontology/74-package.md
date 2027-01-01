# System packages and package categories (`package:`)

**Purpose:** Model system and software packages, package specs, categories, repositories, dependencies, installation, updates, signatures, and packaging metadata.

## Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `package:SystemPackage` | `technology:Package` | Installable system or software package. |
| `package:PackageVersion` | `technology:PackageVersion` | Version of a package. |
| `package:PackageSpecification` | `core:Specification` | Name, version, dependencies, files, and install behavior. |
| `package:PackageCategory` | `skos:Concept` | Category such as system, runtime, development, or security. |
| `package:PackageGroup` | `core:KnowledgeObject` | Named group of packages. |
| `package:PackageFamily` | `core:KnowledgeObject` | Related packages that share a source. |
| `package:PackageFormat` | `skos:Concept` | deb, rpm, apk, nix, wheel, npm, jar, container, or other. |
| `package:PackageRepository` | `core:KnowledgeObject` | Repository of packages. |
| `package:PackageSource` | `core:KnowledgeObject` | Source tree or upstream project. |
| `package:PackageChannel` | `skos:Concept` | Stable, beta, nightly, LTS, or vendor channel. |
| `package:PackageDependency` | `core:Dependency` | Required or optional package dependency. |
| `package:PackageConflict` | `core:Constraint` | Incompatible packages or versions. |
| `package:PackageConstraint` | `contract:DependencyConstraint` | Version or architecture constraint. |
| `package:PackageArtifact` | `file:FileObject` | Built package file. |
| `package:PackageMetadata` | `core:KnowledgeObject` | Metadata such as maintainer, license, URL, and checksum. |
| `package:PackageInstallation` | `core:KnowledgeObject` | Record of an installed package. |
| `package:PackageUpdate` | `security:DependencyUpdate` | Update to an installed package. |
| `package:PackageSigningKey` | `security:CryptographicKey` | Key used to sign packages. |
| `package:PackageRecipe` | `core:Specification` | Build recipe or manifest for a package. |
| `package:PackageMaintainer` | `prov:Agent` | Maintainer of a package. |
| `package:PackageBuildInput` | `core:KnowledgeObject` | Source or build input for a package. |
| `package:PackageFileList` | `core:KnowledgeObject` | Files installed by a package. |
| `package:PackageChecksum` | `core:KnowledgeObject` | Hash or checksum of a package artifact. |
| `package:PackageRepositorySigning` | `core:KnowledgeObject` | Repository signature and trust configuration. |
| `package:PackageLifecycle` | `governance:LifecycleState` | Supported, deprecated, end of life, or removed. |

## Package category individuals

`package:SystemPackageCategory`, `package:RuntimeCategory`, `package:DevelopmentCategory`, `package:ServerCategory`, `package:DesktopCategory`, `package:SecurityCategory`, `package:DatabaseCategory`, `package:NetworkCategory`, `package:UtilityCategory`, `package:DocumentationCategory`, `package:DriverCategory`, `package:KernelModuleCategory`, `package:ContainerCategory`, `package:ApplicationCategory`, `package:FirmwareCategory`, `package:LibraryCategory`.

## Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `package:hasVersion` | Object | `package:SystemPackage` → `package:PackageVersion` | Package version. |
| `package:hasSpecification` | Object | `package:SystemPackage` → `package:PackageSpecification` | Package specification. |
| `package:inCategory` | Object | `package:SystemPackage` → `package:PackageCategory` | Category. |
| `package:belongsToGroup` | Object | `package:SystemPackage` → `package:PackageGroup` | Group membership. |
| `package:inFamily` | Object | `package:SystemPackage` → `package:PackageFamily` | Family. |
| `package:hasFormat` | Object | `package:SystemPackage`/`package:PackageVersion` → `package:PackageFormat` | Package format. |
| `package:fromRepository` | Object | `package:SystemPackage`/`package:PackageVersion` → `package:PackageRepository` | Repository. |
| `package:hasSource` | Object | `package:SystemPackage` → `package:PackageSource` | Upstream source. |
| `package:inChannel` | Object | `package:PackageVersion` → `package:PackageChannel` | Release channel. |
| `package:hasDependency` | Object | `package:SystemPackage`/`package:PackageVersion` → `package:PackageDependency` | Package dependency. |
| `package:dependsOnPackage` | Object | `package:PackageDependency` → `package:SystemPackage`/`package:PackageVersion` | Required package. |
| `package:versionConstraint` | Object | `package:PackageDependency`/`package:PackageConstraint` → `package:PackageConstraint`/`contract:DependencyConstraint` | Version constraint. |
| `package:conflictsWithPackage` | Object | `package:PackageConflict`/`package:SystemPackage` → `package:SystemPackage` | Conflicting package. |
| `package:hasArtifact` | Object | `package:PackageVersion` → `package:PackageArtifact` | Built package file. |
| `package:hasMetadata` | Object | `package:SystemPackage`/`package:PackageVersion` → `package:PackageMetadata` | Package metadata. |
| `package:maintainedBy` | Object | `package:SystemPackage` → `package:PackageMaintainer`/`prov:Agent` | Maintainer. |
| `package:hasRecipe` | Object | `package:SystemPackage` → `package:PackageRecipe` | Build recipe. |
| `package:hasBuildInput` | Object | `package:PackageRecipe` → `package:PackageBuildInput`/`source:Source` | Build input. |
| `package:hasFileList` | Object | `package:SystemPackage`/`package:PackageVersion` → `package:PackageFileList` | File list. |
| `package:installedOn` | Object | `package:PackageInstallation` → `os:OperatingSystemSpecification`/`runtime:RuntimeInstance`/`hardware:PhysicalServer` | Installation target. |
| `package:installsPackage` | Object | `package:PackageInstallation` → `package:SystemPackage`/`package:PackageVersion` | Installed package. |
| `package:installedVersion` | Object | `package:PackageInstallation` → `package:PackageVersion` | Installed version. |
| `package:hasUpdate` | Object | `package:PackageInstallation` → `package:PackageUpdate` | Available or applied update. |
| `package:signedBy` | Object | `package:PackageArtifact`/`package:PackageRepository` → `package:PackageSigningKey`/`security:CryptographicKey` | Signing key. |
| `package:hasChecksum` | Object | `package:PackageArtifact` → `package:PackageChecksum` | Checksum. |
| `package:checksumValue` | Datatype | `package:PackageChecksum` → `xsd:string` | Checksum value. |
| `package:packageName` | Datatype | `package:SystemPackage` → `xsd:string` | Package name. |
| `package:packageEpoch` | Datatype | `package:PackageVersion` → `xsd:integer` | Epoch. |
| `package:packageRelease` | Datatype | `package:PackageVersion` → `xsd:string` | Release or revision. |
| `package:packageArchitecture` | Object | `package:PackageVersion` → `hardware:CPUArchitecture` | Target architecture. |
| `package:packageSize` | Object | `package:PackageArtifact` → `measure:Quantity` | Package size. |
| `package:hasLicense` | Object | `package:SystemPackage`/`package:PackageMetadata` → `license:License` | License. |
| `package:lifecycleState` | Object | `package:SystemPackage` → `package:PackageLifecycle` | Lifecycle state. |
