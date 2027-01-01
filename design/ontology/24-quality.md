## 25. Quality engineering (`quality:`)

**Purpose:** Define software quality as independently measurable properties, separate from maturity and authority.

### 25.1 Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `quality:QualityAttribute` | `core:KnowledgeObject` | Measurable quality dimension. |
| `quality:QualityRequirement` | `requirement:NonFunctionalRequirement` | Requirement on a quality attribute. |
| `quality:QualityMetric` | `core:KnowledgeObject` | Quantitative quality measure. |
| `quality:QualityModel` | `core:Specification` | Structure of quality attributes. |
| `quality:QualityProfile` | `core:KnowledgeObject` | Measured quality of an artifact or composition. |
| `quality:QualityAssessment` | `core:KnowledgeObject` | Evaluation event/result. |
| `quality:QualityThreshold` | `core:Constraint` | Acceptable boundary. |
| `quality:QualityTradeoff` | `knowledge:Tradeoff` | Competing quality considerations. |
| `quality:QualityViolation` | `core:KnowledgeObject` | Failed quality condition. |
| `quality:QualityImprovement` | `core:KnowledgeObject` | Proposed or applied improvement. |

### 25.2 Quality dimensions (SKOS individuals)

| Individual | Example measurement |
| --- | --- |
| `quality:Correctness` | Acceptance tests passing |
| `quality:Reliability` | Failure rate, recovery success |
| `quality:Performance` | Latency, throughput |
| `quality:Scalability` | Behavior under increased load |
| `quality:Maintainability` | Change effort, coupling |
| `quality:Modularity` | Dependency cohesion |
| `quality:Usability` | Task completion and user effort |
| `quality:Accessibility` | WCAG test results |
| `quality:Security` | Verified controls, findings |
| `quality:Availability` | Uptime, recovery |
| `quality:Resilience` | Fault tolerance |
| `quality:Observability` | Trace and metric coverage |
| `quality:Compatibility` | Platform and version coverage |
| `quality:Portability` | Deployment portability |
| `quality:Consistency` | Data and behavior invariants |
| `quality:Efficiency` | Compute and storage cost |

### 25.3 Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `quality:measuresAttribute` | Object | `quality:QualityMetric` → `quality:QualityAttribute` | Measured attribute. |
| `quality:hasMetric` | Object | `quality:QualityProfile`/`quality:QualityRequirement` → `quality:QualityMetric` | Metric used. |
| `quality:hasAttribute` | Object | `quality:QualityModel`/`quality:QualityProfile` → `quality:QualityAttribute` | Attribute in model/profile. |
| `quality:hasThreshold` | Object | `quality:QualityRequirement`/`quality:QualityMetric` → `quality:QualityThreshold` | Threshold. |
| `quality:thresholdValue` | Datatype | `quality:QualityThreshold` → `xsd:decimal`/`xsd:string` | Threshold value. |
| `quality:measuredValue` | Datatype | `quality:QualityProfile`/`quality:QualityMetric` → `xsd:decimal` | Measured value. |
| `quality:profileOf` | Object | `quality:QualityProfile` → `core:Artifact`/`composition:Composition` | Subject of profile. |
| `quality:assessedBy` | Object | `quality:QualityAssessment` → `prov:Agent`/`test:TestRun` | Evaluator. |
| `quality:assessmentResult` | Datatype | `quality:QualityAssessment` → `xsd:string` | Pass, fail, or partial. |
| `quality:hasViolation` | Object | `quality:QualityAssessment`/`quality:QualityProfile` → `quality:QualityViolation` | Violation. |
| `quality:improves` | Object | `quality:QualityImprovement` → `core:KnowledgeObject` | Improved artifact. |
| `quality:improvementProposal` | Object | `quality:QualityImprovement` → `evolution:EvolutionProposal` | Evolution proposal. |
| `quality:hasTradeoff` | Object | `quality:QualityProfile`/`quality:QualityModel` → `quality:QualityTradeoff` | Tradeoff. |
| `quality:qualityScore` | Datatype | `core:KnowledgeObject` → `xsd:decimal` | Overall score; subproperty of `core:qualityScore`. |

Maturity and quality are separate. A production-tested component can have poor performance. A prototype can measure well but have no production evidence.

---

