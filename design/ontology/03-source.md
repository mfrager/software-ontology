### 5.2 Source management (`source:`)

**Purpose:** Represent original material from which knowledge is extracted, addressable down to section, paragraph, code symbol, line range, or page.

#### Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `source:Source` | `provenance:KnowledgeSource` | Any original information source. |
| `source:Document` | `source:Source` | Document or text artifact. |
| `source:WebPage` | `source:Document` | Web document. |
| `source:SpecificationDocument` | `source:Document` | Technical specification or standard. |
| `source:ResearchPaper` | `source:Document` | Research publication. |
| `source:Repository` | `source:Source` | Source code repository. |
| `source:SourceFile` | `source:Source` | Individual source file. |
| `source:CodeFragment` | `source:Source` | Extracted code. |
| `source:DocumentSection` | `source:Source` | Logical section. |
| `source:DocumentParagraph` | `source:Source` | Paragraph. |
| `source:DocumentBlock` | `source:Source` | Structured document element. |
| `source:ImageAsset` | `source:Source` | Diagram or image. |
| `source:Diagram` | `source:ImageAsset` | Architectural or conceptual diagram. |
| `source:Table` | `source:Source` | Structured tabular information; distinct from `data:Table`. |
| `source:Citation` | `core:KnowledgeObject` | Reference to source material. |
| `source:SourceSnapshot` | `source:Source` | Versioned capture of a source. |
| `source:ExtractionActivity` | `prov:Activity` | Content extraction operation. |
| `source:ExtractionResult` | `core:KnowledgeObject` | Result of an extraction. |
| `source:SourceAuthority` | `skos:Concept` | Authority classification. |
| `source:SourceReliability` | `core:KnowledgeObject` | Reliability assessment. |

#### Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `source:hasSection` | Object | `source:Document` → `source:DocumentSection` | Section containment. |
| `source:hasParagraph` | Object | `source:DocumentSection` → `source:DocumentParagraph` | Paragraph containment. |
| `source:hasBlock` | Object | `source:DocumentSection` → `source:DocumentBlock` | Structured block containment. |
| `source:hasCodeFragment` | Object | `source:Source` → `source:CodeFragment` | Code fragment containment. |
| `source:hasDiagram` | Object | `source:Source` → `source:Diagram` | Diagram containment. |
| `source:hasTable` | Object | `source:Source` → `source:Table` | Table containment. |
| `source:hasCitation` | Object | `core:KnowledgeObject` → `source:Citation` | Attaches citation to a claim or object. |
| `source:hasSnapshot` | Object | `source:Source` → `source:SourceSnapshot` | Versioned capture. |
| `source:extractedFrom` | Object | `source:ExtractionResult`/`core:KnowledgeObject` → `source:Source` | Origin of extracted content. |
| `source:referencesSource` | Object | `core:KnowledgeObject` → `source:Source` | Cites or links to source. |
| `source:publishedBy` | Object | `source:Source` → `prov:Agent` | Publisher or authoring organization. |
| `source:publishedAt` | Datatype | `source:Source` → `xsd:dateTime`/`xsd:date` | Publication date. |
| `source:retrievedAt` | Datatype | `source:Source` → `xsd:dateTime` | Retrieval date. |
| `source:sourceVersion` | Datatype | `source:Source` → `xsd:string` | Version of the source. |
| `source:sourceURL` | Datatype | `source:Source` → `xsd:anyURI` | Locator. |
| `source:sourceHash` | Datatype | `source:Source` → `xsd:string` | Content hash. |
| `source:sectionLocator` | Datatype | `source:Source` → `xsd:string` | Section identifier. |
| `source:lineStart` | Datatype | `source:Source` → `xsd:integer` | Start line. |
| `source:lineEnd` | Datatype | `source:Source` → `xsd:integer` | End line. |
| `source:pageNumber` | Datatype | `source:Source` → `xsd:integer` | Page number. |
| `source:authorityLevel` | Object | `source:Source` → `source:SourceAuthority` | Authority category. |
| `source:reliabilityAssessment` | Object | `source:Source` → `source:SourceReliability` | Reliability assessment. |
| `source:extractionInput` | Object | `source:ExtractionActivity` → `source:Source` | Extraction input. |
| `source:extractionOutput` | Object | `source:ExtractionActivity` → `source:ExtractionResult` | Extraction output. |

#### Source authority individuals

`source:NormativeStandard`, `source:OfficialVendorDocumentation`, `source:OfficialSourceCode`, `source:MaintainerDocumentation`, `source:PeerReviewedResearch`, `source:RecognizedTechnicalPublication`, `source:CommunityDocumentation`, `source:DiscussionOrForum`, `source:InternalEngineeringExperience`, `source:LLMGeneratedMaterial`.

Authority is contextual. Do not define one universal ranking. For example, vendor docs are authoritative for a framework API; a peer-reviewed paper may be more authoritative for an algorithmic claim.

