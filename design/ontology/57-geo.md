# Geography and jurisdiction (`geo:`)

**Purpose:** Model places, jurisdictions, addresses, boundaries, and data residency.

## Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `geo:Country` | `core:KnowledgeObject` | Country. |
| `geo:Region` | `core:KnowledgeObject` | Subnational region. |
| `geo:Jurisdiction` | `core:KnowledgeObject` | Legal or regulatory jurisdiction. |
| `geo:Address` | `core:KnowledgeObject` | Postal address. |
| `geo:GeoPoint` | `core:KnowledgeObject` | Latitude and longitude point. |
| `geo:GeoBoundary` | `core:KnowledgeObject` | Polygon or boundary. |
| `geo:ResidencyZone` | `geo:Region` | Zone that defines where data may reside. |
| `geo:GeoCollection` | `core:KnowledgeObject` | Collection of places or features. |

## Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `geo:locatedIn` | Object | `geo:Address`/`geo:Region`/`deploy:Node` → `geo:Country`/`geo:Region`/`geo:Jurisdiction` | Location. |
| `geo:hasJurisdiction` | Object | `geo:Region`/`tenancy:TenantRegion`/`deploy:Environment` → `geo:Jurisdiction` | Applicable jurisdiction. |
| `geo:hasAddress` | Object | `domain:BusinessActor`/`deploy:Node`/`core:KnowledgeObject` → `geo:Address` | Address. |
| `geo:hasGeoPoint` | Object | `geo:Address`/`deploy:Node`/`geo:GeoCollection` → `geo:GeoPoint` | Coordinates. |
| `geo:hasBoundary` | Object | `geo:Region`/`geo:ResidencyZone`/`geo:Jurisdiction` → `geo:GeoBoundary` | Boundary. |
| `geo:latitude` | Datatype | `geo:GeoPoint` → `xsd:decimal` | Latitude. |
| `geo:longitude` | Datatype | `geo:GeoPoint` → `xsd:decimal` | Longitude. |
| `geo:postalCode` | Datatype | `geo:Address` → `xsd:string` | Postal code. |
| `geo:containsPlace` | Object | `geo:GeoCollection` → `geo:Country`/`geo:Region`/`geo:Address` | Member place. |
| `geo:isResidencyZone` | Datatype | `geo:ResidencyZone` → `xsd:boolean` | Residency flag. |
