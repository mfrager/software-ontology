## 16. Security engineering and supply chain (`security:`)

**Purpose:** Model threats, controls, assumptions, reviews, supply-chain risk, and security evidence. Authorization policy semantics remain in `auth:`.

### 16.1 Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `security:Threat` | `core:KnowledgeObject` | Potential adverse action or event. |
| `security:ThreatActor` | `core:KnowledgeObject` | Actor capable of a threat. |
| `security:AttackSurface` | `core:KnowledgeObject` | Exposed surface for attack. |
| `security:TrustBoundary` | `architecture:TrustBoundary` | Edge between trust levels. |
| `security:SecurityControl` | `core:KnowledgeObject` | Safeguard or countermeasure. |
| `security:SecurityRequirement` | `requirement:SecurityRequirement` | Security obligation. |
| `security:Vulnerability` | `core:KnowledgeObject` | Weakness that can be exploited. |
| `security:Risk` | `core:KnowledgeObject` | Likelihood and impact of harm. |
| `security:Mitigation` | `core:KnowledgeObject` | Action reducing risk. |
| `security:SecurityAssumption` | `core:KnowledgeObject` | Trust or security assumption. |
| `security:SecurityReview` | `core:KnowledgeObject` | Security review activity/record. |
| `security:ThreatModel` | `core:KnowledgeObject` | Structured threat analysis. |
| `security:SecurityTest` | `test:SecurityTest` | Security test. |
| `security:SecurityFinding` | `core:KnowledgeObject` | Discovered security issue. |
| `security:Incident` | `core:KnowledgeObject` | Security incident. |
| `security:Remediation` | `core:KnowledgeObject` | Fix or corrective action. |
| `security:SecurityContext` | `core:KnowledgeObject` | Trust and identity context of a connection or request. |
| `security:SecurityPolicy` | `auth:Policy` | Security policy; alias in auth module. |
| `security:ControlFamily` | `skos:Concept` | Control family category. |
| `security:ComplianceMapping` | `core:KnowledgeObject` | Mapping to ASVS, SSDF, or other standard. |

Supply-chain classes:

| Term | Subclass of | Description |
| --- | --- | --- |
| `security:SoftwareBillOfMaterials` | `core:KnowledgeObject` | SBOM for an artifact or release. |
| `security:ThirdPartyComponent` | `technology:Package`/`core:Artifact` | External component. |
| `security:OpenSourceLicense` | `license:License` | Open-source license. |
| `security:LicenseObligation` | `license:LicenseObligation` | License obligation. |
| `security:KnownVulnerability` | `security:Vulnerability` | Published vulnerability. |
| `security:VulnerabilityAssessment` | `core:KnowledgeObject` | Assessment of vulnerability exposure. |
| `security:DependencyRisk` | `security:Risk` | Risk from a dependency. |
| `security:BuildProvenance` | `provenance:ProvenanceRecord` | Build origin record. |
| `security:ArtifactAttestation` | `core:KnowledgeObject` | Attestation about a built artifact. |
| `security:SigningIdentity` | `core:KnowledgeObject` | Identity used to sign. |
| `security:BuildEnvironment` | `deploy:Environment` | Environment of a build. |
| `security:ReleaseArtifact` | `deploy:ReleaseArtifact` | Released artifact. |
| `security:SecurityAdvisory` | `core:KnowledgeObject` | Published security notice. |
| `security:Patch` | `core:KnowledgeObject` | Security or bug fix patch. |
| `security:DependencyUpdate` | `core:KnowledgeObject` | Update to a dependency. |

### 16.2 Object properties

| Term | Domain → Range | Description |
| --- | --- | --- |
| `security:threatens` | `security:Threat`/`security:ThreatActor` → `core:KnowledgeObject` | Target of threat. |
| `security:exploits` | `security:ThreatActor`/`security:Threat` → `security:Vulnerability` | Exploitation. |
| `security:mitigates` | `security:SecurityControl`/`security:Mitigation` → `security:Risk`/`security:Threat`/`security:Vulnerability` | Mitigation. |
| `security:protects` | `security:SecurityControl` → `core:Artifact`/`data:Entity`/`auth:Resource` | Protection target. |
| `security:hasControl` | `architecture:System`/`core:Artifact` → `security:SecurityControl` | Applied control. |
| `security:hasThreatModel` | `architecture:System`/`core:Artifact` → `security:ThreatModel` | Threat model. |
| `security:hasRisk` | `core:KnowledgeObject` → `security:Risk` | Associated risk. |
| `security:hasVulnerability` | `security:ThirdPartyComponent`/`deploy:ReleaseArtifact` → `security:KnownVulnerability` | Known vulnerability. |
| `security:hasAssessment` | `security:Vulnerability`/`core:Artifact` → `security:VulnerabilityAssessment` | Assessment. |
| `security:hasFinding` | `security:SecurityReview`/`test:SecurityTest` → `security:SecurityFinding` | Finding. |
| `security:remediatedBy` | `security:SecurityFinding`/`security:Incident` → `security:Remediation`/`security:Patch` | Remediation. |
| `security:attests` | `security:ArtifactAttestation` → `deploy:ReleaseArtifact` | Attested artifact. |
| `security:signedBy` | `deploy:ReleaseArtifact`/`security:ArtifactAttestation` → `security:SigningIdentity` | Signature identity. |
| `security:hasSBOM` | `deploy:ReleaseArtifact`/`core:Artifact` → `security:SoftwareBillOfMaterials` | SBOM link. |
| `security:includesComponent` | `security:SoftwareBillOfMaterials` → `security:ThirdPartyComponent` | Component inventory entry. |
| `security:mapsToStandard` | `security:SecurityControl`/`security:SecurityRequirement` → `security:ComplianceMapping` | Mapping to ASVS/SSDF. |
| `security:dependsOnComponent` | `core:Artifact` → `security:ThirdPartyComponent` | Supply-chain dependency. |
| `security:protectedByBoundary` | `architecture:System`/`security:SecurityControl` → `security:TrustBoundary` | Boundary. |
| `security:usesSecurityContext` | `composition:Connection`/`api:Endpoint` → `security:SecurityContext` | Context. |

### 16.3 Datatype properties

| Term | Domain → Range | Description |
| --- | --- | --- |
| `security:confidentialityLevel` | `core:KnowledgeObject` → `xsd:string` | Confidentiality rating. |
| `security:integrityLevel` | `core:KnowledgeObject` → `xsd:string` | Integrity rating. |
| `security:availabilityLevel` | `core:KnowledgeObject` → `xsd:string` | Availability rating. |
| `security:sensitivity` | `data:Attribute`/`data:Entity`/`core:KnowledgeObject` → `xsd:string` | Sensitivity rating. |
| `security:dataClassification` | `data:Entity`/`data:Attribute` → `skos:Concept` | Classification; subproperty of `data:dataClassification`. |
| `security:encryptionAtRest` | `data:Store`/`deploy:StorageVolume`/`core:Artifact` → `xsd:boolean` | Encryption at rest. |
| `security:encryptionInTransit` | `core:Artifact`/`composition:Connection` → `xsd:boolean` | Encryption in transit. |
| `security:authenticationMethod` | `core:Artifact`/`api:API` → `api:AuthenticationScheme` | Authentication method. |
| `security:authorizationMechanism` | `core:Artifact`/`api:API` → `auth:Policy`/`xsd:string` | Authorization mechanism. |
| `security:trustLevel` | `security:TrustBoundary`/`security:SecurityContext` → `xsd:string` | Trust level. |
| `security:threatLikelihood` | `security:Risk` → `xsd:decimal` | Likelihood. |
| `security:impact` | `security:Risk`/`security:SecurityFinding` → `xsd:string` | Impact. |
| `security:riskScore` | `security:Risk` → `xsd:decimal` | Score. |
| `security:mitigationStatus` | `security:Risk`/`security:Mitigation` → `xsd:string` | Status. |
| `security:vulnerabilityStatus` | `security:VulnerabilityAssessment` → `xsd:string` | Open, patched, accepted, or unknown. |
| `security:cvssScore` | `security:KnownVulnerability` → `xsd:decimal` | Severity score if available. |

Use ODRL's permission, prohibition, obligation, and constraint concepts where usage-policy semantics fit. ODRL is a W3C Recommendation but is not a runtime access-control engine. Map controls and application test requirements to OWASP ASVS; map secure development lifecycle requirements to NIST SSDF.

---



## Security expansion

### Additional classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `security:CryptographicKey` | `core:KnowledgeObject` | Key used for encryption, signing, or authentication. |
| `security:KeyManagementSystem` | `core:Artifact` | System that manages keys. |
| `security:KeyRotationPolicy` | `core:Constraint` | Rule for key rotation. |
| `security:CertificateAuthority` | `core:KnowledgeObject` | Authority that issues certificates. |
| `security:CipherSuite` | `core:KnowledgeObject` | Set of cryptographic algorithms. |
| `security:VEXStatement` | `core:KnowledgeObject` | Vulnerability Exploitability eXchange statement. |
| `security:SLSACompliance` | `core:KnowledgeObject` | Supply-chain security level statement. |
| `security:TransparencyLogEntry` | `core:KnowledgeObject` | Entry in a transparency log. |
| `security:AttackTree` | `core:KnowledgeObject` | Tree of attack goals and steps. |
| `security:AttackTreeNode` | `core:KnowledgeObject` | Node in an attack tree. |
| `security:StrideCategory` | `skos:Concept` | STRIDE threat category. |
| `security:RedTeamTest` | `test:SecurityTest` | Red-team exercise. |
| `security:RedTeamFinding` | `security:SecurityFinding` | Finding from a red-team exercise. |

### Additional properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `security:keyProtects` | Object | `security:CryptographicKey` → `core:KnowledgeObject`/`data:Entity` | Protected object. |
| `security:managedByKMS` | Object | `security:CryptographicKey` → `security:KeyManagementSystem` | Key management system. |
| `security:hasRotationPolicy` | Object | `security:CryptographicKey` → `security:KeyRotationPolicy` | Rotation policy. |
| `security:rotationInterval` | Datatype | `security:KeyRotationPolicy` → `xsd:duration` | Rotation interval. |
| `security:issuedByCA` | Object | `deploy:Certificate`/`security:CryptographicKey` → `security:CertificateAuthority` | Issuing authority. |
| `security:usesCipherSuite` | Object | `core:Artifact`/`api:API`/`deploy:Gateway` → `security:CipherSuite` | Cipher suite. |
| `security:hasVEXStatement` | Object | `security:KnownVulnerability`/`deploy:ReleaseArtifact` → `security:VEXStatement` | VEX statement. |
| `security:vexStatus` | Datatype | `security:VEXStatement` → `xsd:string` | Not affected, affected, fixed, or under investigation. |
| `security:hasSLSACompliance` | Object | `deploy:ReleaseArtifact`/`core:Artifact` → `security:SLSACompliance` | Supply-chain level. |
| `security:slsaLevel` | Datatype | `security:SLSACompliance` → `xsd:integer` | SLSA level. |
| `security:hasTransparencyLogEntry` | Object | `deploy:ReleaseArtifact`/`security:Attestation` → `security:TransparencyLogEntry` | Transparency log entry. |
| `security:hasAttackTree` | Object | `security:ThreatModel`/`security:Threat` → `security:AttackTree` | Attack tree. |
| `security:rootAttackGoal` | Object | `security:AttackTree` → `security:AttackTreeNode` | Root node. |
| `security:hasAttackStep` | Object | `security:AttackTreeNode` → `security:AttackTreeNode` | Child step. |
| `security:usesStrideCategory` | Object | `security:Threat`/`security:AttackTreeNode` → `security:StrideCategory` | STRIDE category. |
| `security:hasRedTeamTest` | Object | `security:ThreatModel`/`architecture:System` → `security:RedTeamTest` | Red-team test. |
| `security:redTeamTargets` | Object | `security:RedTeamTest` → `architecture:System`/`core:Artifact` | Target. |
| `security:producesRedTeamFinding` | Object | `security:RedTeamTest` → `security:RedTeamFinding` | Finding. |

STRIDE individuals: `security:Spoofing`, `security:Tampering`, `security:Repudiation`, `security:InformationDisclosure`, `security:DenialOfService`, `security:ElevationOfPrivilege`.
