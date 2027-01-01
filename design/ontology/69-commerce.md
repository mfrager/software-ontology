# Commerce and entitlements (`commerce:`)

**Purpose:** Model products, plans, prices, subscriptions, entitlements, metering, invoices, payments, refunds, and tax rules.

## Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `commerce:Product` | `core:KnowledgeObject` | Sellable product or service. |
| `commerce:Plan` | `core:KnowledgeObject` | Packaging and feature set for a product. |
| `commerce:Price` | `core:KnowledgeObject` | Price for a plan or product. |
| `commerce:Subscription` | `core:KnowledgeObject` | Customer subscription to a plan. |
| `commerce:Entitlement` | `core:KnowledgeObject` | Right granted by a subscription. |
| `commerce:Quota` | `core:Constraint` | Usage limit tied to an entitlement. |
| `commerce:Meter` | `core:KnowledgeObject` | Usage measurement definition. |
| `commerce:UsageRecord` | `core:KnowledgeObject` | Metered usage event or total. |
| `commerce:Invoice` | `core:KnowledgeObject` | Request for payment. |
| `commerce:Payment` | `core:KnowledgeObject` | Payment transaction. |
| `commerce:Refund` | `core:KnowledgeObject` | Return of payment. |
| `commerce:TaxRule` | `core:Constraint` | Tax calculation rule. |
| `commerce:BillingAccount` | `core:KnowledgeObject` | Customer billing identity. |
| `commerce:PriceBook` | `core:KnowledgeObject` | Collection of prices for a market or period. |

## Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `commerce:hasPlan` | Object | `commerce:Product` → `commerce:Plan` | Product plan. |
| `commerce:hasPrice` | Object | `commerce:Product`/`commerce:Plan`/`commerce:PriceBook` → `commerce:Price` | Price. |
| `commerce:priceAmount` | Object | `commerce:Price` → `measure:MoneyAmount` | Amount. |
| `commerce:hasSubscription` | Object | `commerce:BillingAccount`/`tenancy:Tenant` → `commerce:Subscription` | Subscription. |
| `commerce:subscribesToPlan` | Object | `commerce:Subscription` → `commerce:Plan` | Subscribed plan. |
| `commerce:grantsEntitlement` | Object | `commerce:Subscription`/`commerce:Plan` → `commerce:Entitlement` | Entitlement. |
| `commerce:entitlesCapability` | Object | `commerce:Entitlement` → `core:Capability`/`experiment:FeatureFlag` | Enabled capability or feature. |
| `commerce:hasQuota` | Object | `commerce:Entitlement`/`commerce:Plan` → `commerce:Quota` | Quota. |
| `commerce:measuredByMeter` | Object | `commerce:Entitlement`/`core:Capability` → `commerce:Meter` | Meter. |
| `commerce:recordsUsage` | Object | `commerce:Meter` → `commerce:UsageRecord` | Usage record. |
| `commerce:usageQuantity` | Object | `commerce:UsageRecord` → `measure:Quantity` | Usage amount. |
| `commerce:hasInvoice` | Object | `commerce:BillingAccount`/`commerce:Subscription` → `commerce:Invoice` | Invoice. |
| `commerce:invoiceTotal` | Object | `commerce:Invoice` → `measure:MoneyAmount` | Invoice total. |
| `commerce:paidBy` | Object | `commerce:Invoice` → `commerce:Payment` | Payment. |
| `commerce:paymentAmount` | Object | `commerce:Payment` → `measure:MoneyAmount` | Paid amount. |
| `commerce:refunds` | Object | `commerce:Refund` → `commerce:Payment`/`commerce:Invoice` | Refunded payment. |
| `commerce:appliesTaxRule` | Object | `commerce:Price`/`commerce:Invoice` → `commerce:TaxRule` | Tax rule. |
| `commerce:hasBillingAccount` | Object | `tenancy:Tenant`/`auth:Principal` → `commerce:BillingAccount` | Billing account. |
