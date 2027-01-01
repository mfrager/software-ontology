# Privacy and consent (`privacy:`)

**Purpose:** Model consent, lawful basis, personal data processing, data-subject rights, and privacy risk.

## Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `privacy:Consent` | `core:KnowledgeObject` | Consent given by a data subject. |
| `privacy:ConsentPurpose` | `core:KnowledgeObject` | Purpose for which consent is given. |
| `privacy:LegalBasis` | `skos:Concept` | Legal basis for processing, such as consent or contract. |
| `privacy:ProcessingActivity` | `core:KnowledgeObject` | Activity that processes personal data. |
| `privacy:DataSubjectRequest` | `core:KnowledgeObject` | Request to access, correct, delete, export, or restrict data. |
| `privacy:DataProcessingAgreement` | `contract:Contract` | Agreement between controller and processor. |
| `privacy:RetentionRule` | `core:Constraint` | Rule for how long data is kept. |
| `privacy:AnonymizationTechnique` | `core:KnowledgeObject` | Method that removes identifiability. |
| `privacy:PseudonymizationTechnique` | `core:KnowledgeObject` | Method that replaces identifiers with pseudonyms. |
| `privacy:PIIIdentifier` | `data:Attribute` | Attribute that identifies a person. |
| `privacy:CrossBorderTransfer` | `core:KnowledgeObject` | Transfer of data across jurisdictions. |
| `privacy:PrivacyImpactAssessment` | `core:KnowledgeObject` | Assessment of privacy risk. |
| `privacy:DataProcessingRecord` | `core:KnowledgeObject` | Record of processing activities. |
| `privacy:ConsentWithdrawal` | `core:KnowledgeObject` | Withdrawal of consent. |
| `privacy:LegalHold` | `core:Constraint` | Rule that stops deletion during legal proceedings. |

## Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `privacy:collectsData` | Object | `privacy:ProcessingActivity`/`core:Artifact` → `data:Entity`/`data:Attribute`/`privacy:PIIIdentifier` | Collected data. |
| `privacy:processesData` | Object | `privacy:ProcessingActivity` → `data:Entity`/`data:Attribute` | Processed data. |
| `privacy:requiresConsent` | Object | `privacy:ProcessingActivity`/`data:Entity` → `privacy:ConsentPurpose`/`privacy:Consent` | Required consent. |
| `privacy:hasLegalBasis` | Object | `privacy:ProcessingActivity` → `privacy:LegalBasis` | Legal basis. |
| `privacy:withdrawsConsent` | Object | `privacy:ConsentWithdrawal` → `privacy:Consent` | Withdrawn consent. |
| `privacy:anonymizes` | Object | `privacy:AnonymizationTechnique`/`privacy:ProcessingActivity` → `data:Attribute`/`data:Entity` | Anonymized data. |
| `privacy:pseudonymizes` | Object | `privacy:PseudonymizationTechnique` → `data:Attribute`/`privacy:PIIIdentifier` | Pseudonymized data. |
| `privacy:transfersAcrossBorder` | Object | `privacy:CrossBorderTransfer` → `data:Entity`/`data:DataProduct` | Transferred data. |
| `privacy:transferFromJurisdiction` | Object | `privacy:CrossBorderTransfer` → `geo:Jurisdiction` | Source jurisdiction. |
| `privacy:transferToJurisdiction` | Object | `privacy:CrossBorderTransfer` → `geo:Jurisdiction` | Target jurisdiction. |
| `privacy:subjectOfRequest` | Object | `privacy:DataSubjectRequest` → `auth:Principal`/`domain:BusinessActor` | Data subject. |
| `privacy:requestType` | Datatype | `privacy:DataSubjectRequest` → `xsd:string` | Access, deletion, correction, export, or restriction. |
| `privacy:requestedData` | Object | `privacy:DataSubjectRequest` → `data:Entity`/`data:Attribute` | Requested data. |
| `privacy:retainedUnder` | Object | `data:Entity`/`data:Attribute`/`data:Table` → `privacy:RetentionRule` | Retention rule. |
| `privacy:retentionPeriod` | Datatype | `privacy:RetentionRule` → `xsd:duration` | Retention duration. |
| `privacy:hasProcessingRecord` | Object | `privacy:ProcessingActivity` → `privacy:DataProcessingRecord` | Processing record. |
| `privacy:hasImpactAssessment` | Object | `privacy:ProcessingActivity`/`core:Artifact` → `privacy:PrivacyImpactAssessment` | Privacy impact assessment. |
| `privacy:requiresDPA` | Object | `privacy:ProcessingActivity` → `privacy:DataProcessingAgreement` | Required data processing agreement. |
| `privacy:hasLegalHold` | Object | `data:Entity`/`data:DataStore` → `privacy:LegalHold` | Legal hold. |
