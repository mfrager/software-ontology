# Measure and units (`measure:`)

**Purpose:** Provide quantities, units, currency, conversion, and rounding. This module replaces loose string unit and currency fields.

## Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `measure:Quantity` | `core:KnowledgeObject` | Value with a unit. |
| `measure:Unit` | `core:KnowledgeObject` | Unit of measure. |
| `measure:Dimension` | `core:KnowledgeObject` | Physical or business dimension, such as length or money. |
| `measure:ConversionRule` | `core:Specification` | Rule to convert between units. |
| `measure:Currency` | `measure:Unit` | Currency unit. |
| `measure:MoneyAmount` | `measure:Quantity` | Amount with a currency. |
| `measure:ExchangeRate` | `core:KnowledgeObject` | Rate between two currencies. |
| `measure:RoundingRule` | `core:Constraint` | Rule for rounding values. |

## Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `measure:numericValue` | Datatype | `measure:Quantity` → `xsd:decimal` | Numeric value. |
| `measure:unit` | Object | `measure:Quantity` → `measure:Unit` | Unit. |
| `measure:hasDimension` | Object | `measure:Unit` → `measure:Dimension` | Dimension. |
| `measure:convertsFrom` | Object | `measure:ConversionRule` → `measure:Unit` | Source unit. |
| `measure:convertsTo` | Object | `measure:ConversionRule` → `measure:Unit` | Target unit. |
| `measure:conversionFactor` | Datatype | `measure:ConversionRule` → `xsd:decimal` | Factor or formula. |
| `measure:hasCurrency` | Object | `measure:MoneyAmount` → `measure:Currency` | Currency. |
| `measure:exchangeRateFrom` | Object | `measure:ExchangeRate` → `measure:Currency` | Source currency. |
| `measure:exchangeRateTo` | Object | `measure:ExchangeRate` → `measure:Currency` | Target currency. |
| `measure:exchangeRateValue` | Datatype | `measure:ExchangeRate` → `xsd:decimal` | Rate value. |
| `measure:usesRoundingRule` | Object | `measure:MoneyAmount`/`bi:MetricDefinition` → `measure:RoundingRule` | Rounding rule. |
| `measure:roundingMode` | Datatype | `measure:RoundingRule` → `xsd:string` | Half-up, half-even, floor, or ceil. |
