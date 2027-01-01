# Extensibility and marketplace (`extensibility:`)

**Purpose:** Model extension points, hooks, plugins, custom objects, sandbox policies, marketplace listings, and signatures.

## Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `extensibility:ExtensionPoint` | `core:KnowledgeObject` | Defined place where the system can be extended. |
| `extensibility:Hook` | `core:KnowledgeObject` | Callback attached to an extension point. |
| `extensibility:PluginManifest` | `core:Specification` | Declaration of plugin identity, permissions, and hooks. |
| `extensibility:CustomField` | `data:Attribute` | Customer-defined field on an entity. |
| `extensibility:CustomObject` | `data:Entity` | Customer-defined object. |
| `extensibility:SandboxPolicy` | `core:Constraint` | Runtime limits for extension code. |
| `extensibility:MarketplaceListing` | `core:KnowledgeObject` | Published listing for a plugin or template. |
| `extensibility:PackageSignature` | `security:ArtifactAttestation` | Signature that verifies a package or plugin. |
| `extensibility:Plugin` | `artifact:PluginArtifact` | Installable extension. |
| `extensibility:ExtensionScript` | `artifact:ScriptArtifact` | Script run by an extension. |
| `extensibility:ExtensionPermission` | `auth:Permission` | Permission required by an extension. |

## Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `extensibility:hasExtensionPoint` | Object | `core:Artifact`/`architecture:System` → `extensibility:ExtensionPoint` | Extension point. |
| `extensibility:definesHook` | Object | `extensibility:ExtensionPoint`/`extensibility:Plugin` → `extensibility:Hook` | Hook. |
| `extensibility:attachesTo` | Object | `extensibility:Hook`/`extensibility:Plugin` → `extensibility:ExtensionPoint` | Target extension point. |
| `extensibility:hasPluginManifest` | Object | `extensibility:Plugin` → `extensibility:PluginManifest` | Manifest. |
| `extensibility:hasPlugin` | Object | `extensibility:MarketplaceListing`/`core:Artifact` → `extensibility:Plugin` | Plugin. |
| `extensibility:requiresPermission` | Object | `extensibility:PluginManifest` → `extensibility:ExtensionPermission`/`auth:Permission` | Required permission. |
| `extensibility:hasSandboxPolicy` | Object | `extensibility:Plugin`/`extensibility:ExtensionPoint` → `extensibility:SandboxPolicy` | Sandbox policy. |
| `extensibility:addsCustomField` | Object | `extensibility:Plugin`/`extensibility:CustomObject` → `extensibility:CustomField` | Custom field. |
| `extensibility:definesCustomObject` | Object | `extensibility:Plugin` → `extensibility:CustomObject` | Custom object. |
| `extensibility:hasListing` | Object | `extensibility:Plugin` → `extensibility:MarketplaceListing` | Marketplace listing. |
| `extensibility:hasPackageSignature` | Object | `extensibility:Plugin`/`technology:PackageVersion` → `extensibility:PackageSignature` | Signature. |
| `extensibility:runsScript` | Object | `extensibility:Plugin`/`extensibility:Hook` → `extensibility:ExtensionScript` | Extension script. |
| `extensibility:sandboxLimit` | Datatype | `extensibility:SandboxPolicy` → `xsd:string` | Time, memory, or network limit. |
