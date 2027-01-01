## 32. Data quality and lineage (`lineage:`)

**Purpose:** Connect data models, transformations, reports, and source records, and measure data quality.

### 32.1 Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `lineage:DataQualityDimension` | `skos:Concept` | Quality dimension, e.g. completeness. |
| `lineage:DataQualityMetric` | `core:KnowledgeObject` | Measurement of a data quality dimension. |
| `lineage:DataQualityAssessment` | `core:KnowledgeObject` | Assessment result. |
| `lineage:DataQualityRule` | `core:Constraint` | Rule for acceptable data. |
| `lineage:DataQualityIssue` | `core:KnowledgeObject` | Detected quality problem. |
| `lineage:DataAnomaly` | `core:KnowledgeObject` | Unexpected data pattern. |
| `lineage:DataLineage` | `core:KnowledgeObject` | Graph of data derivation. |
| `lineage:DataLineageNode` | `core:KnowledgeObject` | Node in a lineage graph. |
| `lineage:DataTransformation` | `core:KnowledgeObject` | Transformation between data sets. |
| `lineage:DataDependency` | `core:Dependency` | Data dependency. |
| `lineage:DataFreshness` | `lineage:DataQualityDimension` | Freshness dimension. |
| `lineage:DataCompleteness` | `lineage:DataQualityDimension` | Completeness dimension. |
| `lineage:DataAccuracy` | `lineage:DataQualityDimension` | Accuracy dimension. |
| `lineage:DataConsistency` | `lineage:DataQualityDimension` | Consistency dimension. |
| `lineage:DataUniqueness` | `lineage:DataQualityDimension` | Uniqueness dimension. |
| `lineage:DataValidity` | `lineage:DataQualityDimension` | Validity dimension. |

### 32.2 Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `lineage:derivedFromData` | Object | `core:KnowledgeObject`/`lineage:DataLineageNode` → `data:Entity`/`data:Table`/`lineage:DataLineageNode` | Source data. |
| `lineage:transformedBy` | Object | `lineage:DataLineageNode`/`core:Artifact` → `lineage:DataTransformation` | Transformation. |
| `lineage:validatedBy` | Object | `data:Entity`/`data:Table`/`core:Artifact` → `lineage:DataQualityRule` | Quality rule. |
| `lineage:measuredBy` | Object | `core:KnowledgeObject`/`data:Entity` → `lineage:DataQualityMetric` | Quality metric. |
| `lineage:dependsOnData` | Object | `core:KnowledgeObject` → `core:KnowledgeObject` | Data dependency. |
| `lineage:containsAnomaly` | Object | `lineage:DataQualityAssessment`/`lineage:DataQualityMetric` → `lineage:DataAnomaly` | Anomaly. |
| `lineage:affectsMetric` | Object | `lineage:DataQualityIssue`/`lineage:DataQualityRule`/`lineage:DataLineageNode` → `bi:Metric` | Affected metric. |
| `lineage:hasSource` | Object | `lineage:DataLineageNode`/`bi:DataProjection` → `data:Table`/`data:Entity`/`lineage:DataLineageNode` | Lineage source. |
| `lineage:hasTarget` | Object | `lineage:DataTransformation`/`lineage:DataLineageNode` → `data:Table`/`data:Entity`/`bi:DataProjection` | Lineage target. |
| `lineage:hasLineageNode` | Object | `lineage:DataLineage` → `lineage:DataLineageNode` | Node membership. |
| `lineage:hasQualityRule` | Object | `data:Entity`/`data:Table`/`lineage:DataQualityAssessment` → `lineage:DataQualityRule` | Rule. |
| `lineage:hasAssessment` | Object | `lineage:DataQualityMetric`/`data:Entity` → `lineage:DataQualityAssessment` | Assessment. |
| `lineage:qualityDimension` | Object | `lineage:DataQualityMetric`/`lineage:DataQualityRule` → `lineage:DataQualityDimension` | Dimension. |
| `lineage:qualityThreshold` | Datatype | `lineage:DataQualityRule` → `xsd:decimal` | Threshold. |
| `lineage:measuredValue` | Datatype | `lineage:DataQualityAssessment` → `xsd:decimal` | Value. |
| `lineage:freshness` | Datatype | `lineage:DataLineageNode`/`bi:DataProjection` → `xsd:duration`/`xsd:dateTime` | Freshness. |

A dashboard metric must be traceable through its analytical projection, transformations, database columns, and original source entities. W3C DQV is a useful basis for dataset quality measurements and assessments.

---

