## 30. Licensing and intellectual property (`license:`)

**Purpose:** Preserve source licensing and attribution for imported and generated content.

### 30.1 Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `license:License` | `core:KnowledgeObject` | License. |
| `license:LicenseVersion` | `core:Version` | License version. |
| `license:LicenseObligation` | `core:KnowledgeObject` | Required action. |
| `license:LicensePermission` | `core:KnowledgeObject` | Permitted action. |
| `license:LicenseRestriction` | `core:Constraint` | Restricted action. |
| `license:CopyrightHolder` | `prov:Agent` | Copyright holder. |
| `license:AttributionRequirement` | `license:LicenseObligation` | Attribution requirement. |
| `license:PatentNotice` | `core:KnowledgeObject` | Patent notice. |
| `license:Trademark` | `core:KnowledgeObject` | Trademark. |
| `license:ContentAsset` | `core:Artifact` | Licensed content asset. |
| `license:ThirdPartyArtifact` | `core:Artifact` | Third-party artifact. |
| `license:DerivedArtifact` | `core:Artifact` | Artifact derived from licensed content. |
| `license:LicenseCompatibility` | `core:KnowledgeObject` | Compatibility assessment. |
| `license:LicenseConflict` | `core:KnowledgeObject` | Conflict between licenses. |

### 30.2 Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `license:licensedUnder` | Object | `core:KnowledgeObject` → `license:License`/`license:LicenseVersion` | License. |
| `license:derivedFrom` | Object | `license:DerivedArtifact` → `core:KnowledgeObject` | Source; subproperty of `core:derivedFrom`. |
| `license:requiresAttribution` | Object | `license:License`/`license:DerivedArtifact` → `license:AttributionRequirement` | Attribution. |
| `license:requiresDisclosure` | Object | `license:License` → `license:LicenseObligation` | Disclosure obligation. |
| `license:grantsPermission` | Object | `license:License` → `license:LicensePermission` | Permission. |
| `license:prohibitsUse` | Object | `license:License` → `license:LicenseRestriction` | Prohibition. |
| `license:compatibleWithLicense` | Symmetric object | `license:License` → `license:License` | Compatibility. |
| `license:incompatibleWithLicense` | Symmetric object | `license:License` → `license:License` | Incompatibility. |
| `license:hasCompatibility` | Object | `license:License`/`core:Artifact` → `license:LicenseCompatibility` | Assessment. |
| `license:hasConflict` | Object | `license:LicenseCompatibility`/`composition:Composition` → `license:LicenseConflict` | Conflict. |
| `license:copyrightHolder` | Object | `license:License`/`license:ContentAsset` → `license:CopyrightHolder` | Holder. |
| `license:licenseVersion` | Object | `license:License` → `license:LicenseVersion` | Version. |
| `license:hasPatentNotice` | Object | `license:License` → `license:PatentNotice` | Patent notice. |
| `license:hasTrademark` | Object | `license:License`/`core:Artifact` → `license:Trademark` | Trademark. |

Generated components preserve the provenance and licensing requirements of their source templates.

---

