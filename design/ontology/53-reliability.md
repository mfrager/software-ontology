# Reliability (`reliability:`)

**Purpose:** Model failure modes, resilience patterns, fault tolerance, and resilience tests.

## Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `reliability:FailureMode` | `core:KnowledgeObject` | Way a component or system can fail. |
| `reliability:FaultTree` | `core:KnowledgeObject` | Tree that shows how faults lead to failure. |
| `reliability:FailurePropagation` | `core:KnowledgeObject` | Link showing how one failure causes another. |
| `reliability:CircuitBreaker` | `core:Artifact` | Pattern that stops calls to a failing dependency. |
| `reliability:Bulkhead` | `core:Artifact` | Pattern that isolates resources from failure. |
| `reliability:RetryBudget` | `core:Constraint` | Limit on retries. |
| `reliability:FallbackPolicy` | `core:Specification` | Fallback behavior on failure. |
| `reliability:DegradationMode` | `core:KnowledgeObject` | Limited-service behavior under stress. |
| `reliability:ChaosExperiment` | `test:TestCase` | Controlled experiment that injects failure. |
| `reliability:ResilienceTest` | `test:TestCase` | Test of recovery and fault tolerance. |
| `reliability:FaultInjection` | `core:KnowledgeObject` | Injected fault for a chaos test. |
| `reliability:BlastRadius` | `core:KnowledgeObject` | Scope of impact from a failure. |

## Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `reliability:hasFailureMode` | Object | `core:Artifact`/`runtime:RuntimeService` → `reliability:FailureMode` | Failure mode. |
| `reliability:mitigatedBy` | Object | `reliability:FailureMode`/`security:Risk` → `reliability:CircuitBreaker`/`reliability:Bulkhead`/`reliability:FallbackPolicy` | Mitigation. |
| `reliability:containsFault` | Object | `reliability:FaultTree` → `reliability:FailureMode` | Fault in tree. |
| `reliability:hasFaultTree` | Object | `architecture:System`/`runtime:RuntimeService` → `reliability:FaultTree` | Fault tree. |
| `reliability:propagatesTo` | Object | `reliability:FailureMode`/`reliability:FailurePropagation` → `reliability:FailureMode` | Failure propagation. |
| `reliability:testedByChaos` | Object | `runtime:RuntimeService`/`architecture:System` → `reliability:ChaosExperiment` | Chaos experiment. |
| `reliability:injectsFault` | Object | `reliability:ChaosExperiment` → `reliability:FaultInjection` | Injected fault. |
| `reliability:hasRetryBudget` | Object | `runtime:RuntimeService`/`api:Operation` → `reliability:RetryBudget` | Retry budget. |
| `reliability:retryLimit` | Datatype | `reliability:RetryBudget` → `xsd:integer` | Maximum retries. |
| `reliability:hasFallbackPolicy` | Object | `runtime:RuntimeService`/`reliability:FailureMode` → `reliability:FallbackPolicy` | Fallback policy. |
| `reliability:hasDegradationMode` | Object | `runtime:RuntimeService`/`architecture:System` → `reliability:DegradationMode` | Degradation mode. |
| `reliability:hasBlastRadius` | Object | `reliability:FailureMode`/`reliability:ChaosExperiment` → `reliability:BlastRadius` | Blast radius. |
| `reliability:testedByResilienceTest` | Object | `reliability:FailureMode`/`reliability:FallbackPolicy` → `reliability:ResilienceTest` | Resilience test. |
