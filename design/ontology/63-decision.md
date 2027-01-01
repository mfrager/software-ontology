# Business rules and decisions (`decision:`)

**Purpose:** Model executable business rules and decision logic, separate from authorization policy.

## Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `decision:DecisionModel` | `core:Specification` | Inputs, rules, and outputs for a decision. |
| `decision:DecisionTable` | `core:Specification` | Tabular rule representation. |
| `decision:RuleSet` | `core:KnowledgeObject` | Collection of rules. |
| `decision:RuleExpression` | `core:KnowledgeObject` | Structured or textual rule expression. |
| `decision:InputData` | `core:KnowledgeObject` | Input used by a decision. |
| `decision:OutputDecision` | `core:KnowledgeObject` | Result produced by a decision. |
| `decision:HitPolicy` | `skos:Concept` | First, unique, priority, collect, or rule order. |
| `decision:DecisionExplanation` | `core:KnowledgeObject` | Explanation of how a decision was reached. |
| `decision:RuleVersion` | `core:Version` | Version of a rule or rule set. |
| `decision:DecisionTest` | `test:TestCase` | Test for a decision model. |

## Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `decision:hasInput` | Object | `decision:DecisionModel`/`decision:DecisionTable` → `decision:InputData` | Decision input. |
| `decision:hasOutput` | Object | `decision:DecisionModel`/`decision:DecisionTable` → `decision:OutputDecision` | Decision output. |
| `decision:hasRuleSet` | Object | `decision:DecisionModel`/`decision:DecisionTable` → `decision:RuleSet` | Rule set. |
| `decision:hasRule` | Object | `decision:RuleSet`/`decision:DecisionTable` → `knowledge:Rule`/`decision:RuleExpression`/`domain:BusinessRule` | Rule. |
| `decision:hasHitPolicy` | Object | `decision:DecisionTable` → `decision:HitPolicy` | Hit policy. |
| `decision:hasExpression` | Object | `knowledge:Rule`/`domain:BusinessRule` → `decision:RuleExpression` | Rule expression. |
| `decision:producesDecision` | Object | `decision:DecisionModel` → `decision:OutputDecision` | Output. |
| `decision:explainedBy` | Object | `decision:OutputDecision` → `decision:DecisionExplanation` | Explanation. |
| `decision:hasRuleVersion` | Object | `decision:DecisionModel`/`decision:RuleSet` → `decision:RuleVersion` | Version. |
| `decision:testedByDecisionTest` | Object | `decision:DecisionModel`/`decision:RuleSet` → `decision:DecisionTest` | Test. |
| `decision:appliesToEntity` | Object | `decision:DecisionModel` → `data:Entity`/`domain:BusinessEntity` | Target entity. |
