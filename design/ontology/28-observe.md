### 28.3 Observability classes (`observe:`)

| Term | Subclass of | Description |
| --- | --- | --- |
| `observe:LogEvent` | `core:KnowledgeObject` | Log record. |
| `observe:MetricSeries` | `core:KnowledgeObject` | Time series of a metric. |
| `observe:Trace` | `core:KnowledgeObject` | Distributed trace. |
| `observe:Span` | `core:KnowledgeObject` | Span in a trace. |
| `observe:Alert` | `core:KnowledgeObject` | Triggered alert. |
| `observe:SLO` | `core:KnowledgeObject` | Service-level objective. |
| `observe:SLI` | `core:KnowledgeObject` | Service-level indicator. |
| `observe:ErrorBudget` | `core:KnowledgeObject` | Allowed error budget. |
| `observe:ObservabilityContract` | `contract:Contract` | Logs, metrics, traces, and attribute contract. |
| `observe:OperationalDashboard` | `bi:Dashboard` | Dashboard for operations. |
| `observe:ObservabilityRule` | `core:Constraint` | Telemetry or alerting rule. |
| `observe:TelemetryAttribute` | `core:KnowledgeObject` | Semantic-convention attribute. |

### 28.4 Observability properties

| Term | Domain → Range | Description |
| --- | --- | --- |
| `observe:emitsLog` | `runtime:RuntimeService`/`core:Artifact` → `observe:LogEvent` | Log emission. |
| `observe:recordsMetric` | `runtime:RuntimeService`/`core:Artifact` → `observe:MetricSeries` | Metric recording. |
| `observe:createsSpan` | `runtime:RuntimeService`/`code:Function` → `observe:Span` | Span creation. |
| `observe:monitors` | `observe:OperationalDashboard`/`observe:Alert`/`observe:SLO` → `runtime:RuntimeService`/`core:Artifact` | Monitoring target. |
| `observe:alertsOn` | `observe:Alert` → `observe:SLI`/`bi:Metric`/`observe:SLO` | Alert condition. |
| `observe:measuresSLO` | `observe:SLI` → `observe:SLO` | SLO measurement. |
| `observe:recoversThrough` | `runtime:OperationalIncident` → `runtime:RecoveryAction` | Alias for runtime recovery link. |
| `observe:partOfTrace` | `observe:Span` → `observe:Trace` | Trace membership. |
| `observe:parentSpan` | `observe:Span` → `observe:Span` | Parent span. |
| `observe:hasSpan` | `observe:Trace` → `observe:Span` | Spans in trace. |
| `observe:usesAttribute` | `observe:Span`/`observe:LogEvent`/`observe:MetricSeries` → `observe:TelemetryAttribute` | Attribute. |
| `observe:hasObservabilityContract` | `core:Artifact`/`runtime:RuntimeService` → `observe:ObservabilityContract` | Contract. |
| `observe:hasErrorBudget` | `observe:SLO` → `observe:ErrorBudget` | Error budget. |
| `observe:sloTarget` | Datatype | `observe:SLO` → `xsd:decimal` | Target value. |
| `observe:errorBudgetRemaining` | Datatype | `observe:ErrorBudget` → `xsd:decimal` | Remaining budget. |

Align vocabulary with OpenTelemetry semantic conventions for attributes, events, metrics, spans, and resources so component telemetry, operational metrics, and generated dashboards share names and meanings.

---

