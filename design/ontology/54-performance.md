# Performance (`performance:`)

**Purpose:** Model workloads, benchmarks, performance targets, bottlenecks, and capacity plans.

## Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `performance:LoadProfile` | `core:KnowledgeObject` | Model of expected load over time. |
| `performance:WorkloadModel` | `core:KnowledgeObject` | Model of user or system work. |
| `performance:Benchmark` | `test:TestRun` | Controlled performance measurement. |
| `performance:PerformanceBaseline` | `core:KnowledgeObject` | Accepted performance reference. |
| `performance:Bottleneck` | `core:KnowledgeObject` | Resource or path that limits performance. |
| `performance:CapacityPlan` | `core:Specification` | Plan for capacity needs. |
| `performance:LatencyBudget` | `core:Constraint` | Allowed latency for a path or operation. |
| `performance:ThroughputTarget` | `requirement:PerformanceRequirement` | Required throughput. |
| `performance:PerformanceTestRun` | `test:PerformanceTest` | Run of a performance test. |
| `performance:ResourceUtilization` | `core:KnowledgeObject` | Measured use of CPU, memory, storage, or network. |

## Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `performance:modelsWorkload` | Object | `performance:LoadProfile`/`performance:WorkloadModel` → `requirement:Requirement`/`architecture:System` | Modeled workload. |
| `performance:hasWorkloadModel` | Object | `core:Artifact`/`architecture:System` → `performance:WorkloadModel` | Workload model. |
| `performance:setsBudget` | Object | `performance:LatencyBudget`/`performance:ThroughputTarget` → `api:Operation`/`ui:View`/`runtime:RuntimeService` | Target operation. |
| `performance:budgetValue` | Datatype | `performance:LatencyBudget` → `xsd:duration` | Budget value. |
| `performance:targetThroughput` | Datatype | `performance:ThroughputTarget` → `xsd:decimal` | Target throughput. |
| `performance:identifiedBottleneck` | Object | `performance:Benchmark`/`performance:PerformanceTestRun` → `performance:Bottleneck` | Bottleneck. |
| `performance:hasBaseline` | Object | `core:Artifact`/`runtime:RuntimeService` → `performance:PerformanceBaseline` | Baseline. |
| `performance:measuredByBenchmark` | Object | `core:Artifact`/`api:Operation` → `performance:Benchmark` | Benchmark. |
| `performance:hasCapacityPlan` | Object | `architecture:System`/`runtime:RuntimeService` → `performance:CapacityPlan` | Capacity plan. |
| `performance:hasResourceUtilization` | Object | `runtime:RuntimeInstance`/`performance:Benchmark` → `performance:ResourceUtilization` | Resource utilization. |
| `performance:utilizationValue` | Datatype | `performance:ResourceUtilization` → `xsd:decimal` | Utilization value. |
| `performance:utilizationResource` | Object | `performance:ResourceUtilization` → `deploy:InfrastructureResource`/`core:Capability` | Resource measured. |
