# Experimentation and variability (`experiment:`)

**Purpose:** Model feature flags, rollouts, experiments, and product-line variability.

## Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `experiment:FeatureFlag` | `core:Parameter` | Named switch that controls behavior at runtime. |
| `experiment:FlagRule` | `core:Constraint` | Rule that decides a flag value for a context. |
| `experiment:Rollout` | `core:KnowledgeObject` | Gradual release of a feature. |
| `experiment:TargetSegment` | `core:KnowledgeObject` | Group that receives a variant or rollout. |
| `experiment:Experiment` | `core:Specification` | Controlled comparison of variants. |
| `experiment:ExperimentVariant` | `core:KnowledgeObject` | One treatment in an experiment. |
| `experiment:ExperimentMetric` | `bi:Metric` | Metric used to judge an experiment. |
| `experiment:GuardrailMetric` | `experiment:ExperimentMetric` | Metric that must not worsen. |
| `experiment:Assignment` | `core:KnowledgeObject` | Assignment of a subject to a variant. |
| `experiment:ExposureRecord` | `core:KnowledgeObject` | Record that a subject saw a variant. |
| `experiment:FeatureModel` | `core:Specification` | Model of features and constraints in a product line. |
| `experiment:FeatureConstraint` | `core:Constraint` | Constraint between features. |
| `experiment:ConfigurationSpace` | `core:KnowledgeObject` | Set of allowed configurations. |
| `experiment:ValidConfiguration` | `core:KnowledgeObject` | One allowed configuration. |
| `experiment:CanaryRelease` | `experiment:Rollout` | Small early release to a limited audience. |

## Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `experiment:targetsFlag` | Object | `experiment:FlagRule`/`experiment:Experiment`/`experiment:Rollout` → `experiment:FeatureFlag` | Target flag. |
| `experiment:hasRule` | Object | `experiment:FeatureFlag`/`experiment:Rollout` → `experiment:FlagRule` | Flag rule. |
| `experiment:exposesVariant` | Object | `experiment:Experiment`/`experiment:Rollout` → `experiment:ExperimentVariant` | Exposed variant. |
| `experiment:measuresExperiment` | Object | `experiment:Experiment` → `experiment:ExperimentMetric` | Experiment metric. |
| `experiment:guardedBy` | Object | `experiment:Experiment`/`experiment:Rollout` → `experiment:GuardrailMetric` | Guardrail metric. |
| `experiment:constrainsFeature` | Object | `experiment:FeatureConstraint`/`experiment:FeatureModel` → `experiment:FeatureFlag`/`core:KnowledgeObject` | Constrained feature. |
| `experiment:assignedToVariant` | Object | `experiment:Assignment` → `experiment:ExperimentVariant` | Assigned variant. |
| `experiment:assignedSubject` | Object | `experiment:Assignment` → `auth:Principal`/`tenancy:Tenant` | Assigned subject. |
| `experiment:hasExposure` | Object | `experiment:Experiment`/`experiment:ExperimentVariant` → `experiment:ExposureRecord` | Exposure record. |
| `experiment:rolloutPercentage` | Datatype | `experiment:Rollout`/`experiment:FlagRule` → `xsd:decimal` | Percentage enabled. |
| `experiment:targetSegment` | Object | `experiment:Rollout`/`experiment:FlagRule` → `experiment:TargetSegment` | Target segment. |
| `experiment:hasFeatureModel` | Object | `core:Artifact`/`commerce:Product` → `experiment:FeatureModel` | Feature model. |
| `experiment:hasFeatureConstraint` | Object | `experiment:FeatureModel` → `experiment:FeatureConstraint` | Feature constraint. |
| `experiment:validInConfiguration` | Object | `experiment:FeatureFlag`/`core:KnowledgeObject` → `experiment:ConfigurationSpace`/`experiment:ValidConfiguration` | Allowed configuration. |
| `experiment:promotedFlag` | Object | `experiment:CanaryRelease` → `experiment:FeatureFlag` | Promoted flag. |
| `experiment:experimentStatus` | Datatype | `experiment:Experiment` → `xsd:string` | Draft, running, stopped, or concluded. |
