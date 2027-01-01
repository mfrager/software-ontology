# Cost and financial operations (`finops:`)

**Purpose:** Model costs, budgets, cost allocation, chargeback, unit economics, resource prices, anomalies, and forecasts.

## Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `finops:CostModel` | `core:Specification` | Model of cost drivers and rates. |
| `finops:Budget` | `core:Constraint` | Spending limit for a scope or period. |
| `finops:CostCenter` | `core:KnowledgeObject` | Organizational unit that owns cost. |
| `finops:CostAllocation` | `core:KnowledgeObject` | Allocation of cost to a center, team, or tenant. |
| `finops:Chargeback` | `core:KnowledgeObject` | Internal charge for consumed resources. |
| `finops:UnitEconomics` | `core:KnowledgeObject` | Cost and revenue per unit. |
| `finops:ResourcePrice` | `core:KnowledgeObject` | Price for a resource unit. |
| `finops:CostAnomaly` | `core:KnowledgeObject` | Unexpected cost change. |
| `finops:CostForecast` | `core:KnowledgeObject` | Predicted future cost. |
| `finops:CostTag` | `skos:Concept` | Tag used to group cost. |
| `finops:ShowbackReport` | `bi:Report` | Report of cost without chargeback. |

## Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `finops:hasCostModel` | Object | `architecture:System`/`deploy:Environment`/`core:Artifact` → `finops:CostModel` | Cost model. |
| `finops:hasBudget` | Object | `finops:CostCenter`/`delivery:Team`/`tenancy:Tenant` → `finops:Budget` | Budget. |
| `finops:budgetLimit` | Object | `finops:Budget` → `measure:MoneyAmount` | Budget limit. |
| `finops:allocatesCostTo` | Object | `finops:CostAllocation` → `finops:CostCenter`/`delivery:Team`/`tenancy:Tenant` | Cost target. |
| `finops:hasCostAllocation` | Object | `deploy:Deployment`/`runtime:RuntimeService`/`core:Artifact` → `finops:CostAllocation` | Allocation. |
| `finops:computedChargeback` | Object | `finops:Chargeback` → `finops:CostAllocation`/`commerce:BillingAccount` | Chargeback. |
| `finops:hasCostCenter` | Object | `delivery:Team`/`delivery:Project` → `finops:CostCenter` | Cost center. |
| `finops:hasUnitEconomics` | Object | `commerce:Product`/`commerce:Plan` → `finops:UnitEconomics` | Unit economics. |
| `finops:unitCost` | Object | `finops:UnitEconomics` → `measure:MoneyAmount` | Cost per unit. |
| `finops:hasResourcePrice` | Object | `finops:CostModel`/`deploy:InfrastructureResource` → `finops:ResourcePrice` | Resource price. |
| `finops:pricePerUnit` | Object | `finops:ResourcePrice` → `measure:MoneyAmount`/`measure:Quantity` | Price per unit. |
| `finops:hasCostAnomaly` | Object | `finops:CostModel`/`finops:CostCenter`/`tenancy:Tenant` → `finops:CostAnomaly` | Cost anomaly. |
| `finops:hasCostForecast` | Object | `finops:Budget`/`finops:CostCenter` → `finops:CostForecast` | Forecast. |
| `finops:forecastAmount` | Object | `finops:CostForecast` → `measure:MoneyAmount` | Forecast amount. |
| `finops:costTag` | Object | `core:KnowledgeObject`/`deploy:Deployment` → `finops:CostTag` | Cost tag. |
| `finops:hasShowbackReport` | Object | `finops:CostCenter`/`tenancy:Tenant` → `finops:ShowbackReport` | Showback report. |
