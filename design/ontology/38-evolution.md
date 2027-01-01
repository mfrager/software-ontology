## 38. Evolution and optimization (`evolution:`)

**Purpose:** Represent GEPA-style prompt and role optimization, controlled mutations, evaluation, and promotion. No agent certifies its own change.

### 38.1 Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `evolution:EvolutionProcess` | `core:KnowledgeObject` | Overall improvement process. |
| `evolution:OptimizationExperiment` | `core:KnowledgeObject` | One experiment. |
| `evolution:CandidateVersion` | `core:Version` | Candidate revision under evaluation. |
| `evolution:Mutation` | `core:KnowledgeObject` | Proposed change to knowledge, role, template, or system. |
| `evolution:MutationOperator` | `core:KnowledgeObject` | Method that produces a mutation. |
| `evolution:PromptMutation` | `evolution:Mutation` | Change to a prompt. |
| `evolution:ToolMutation` | `evolution:Mutation` | Change to a tool set. |
| `evolution:ContractMutation` | `evolution:Mutation` | Change to a contract. |
| `evolution:WorkflowMutation` | `evolution:Mutation` | Change to a workflow. |
| `evolution:RoleSplit` | `evolution:Mutation` | Split one role into several. |
| `evolution:RoleMerge` | `evolution:Mutation` | Merge roles. |
| `evolution:RoleCreation` | `evolution:Mutation` | Create a role. |
| `evolution:RoleRetirement` | `evolution:Mutation` | Retire a role. |
| `evolution:EvaluationDataset` | `core:KnowledgeObject` | Set of evaluation cases. |
| `evolution:EvaluationCase` | `core:KnowledgeObject` | One evaluation task. |
| `evolution:EvaluationRun` | `core:KnowledgeObject` | Execution of an evaluation. |
| `evolution:FitnessMetric` | `quality:QualityMetric` | Optimization measure. |
| `evolution:FitnessProfile` | `core:KnowledgeObject` | Multi-dimensional fitness result. |
| `evolution:ParetoFrontier` | `core:KnowledgeObject` | Set of non-dominated candidates. |
| `evolution:Regression` | `core:KnowledgeObject` | Loss of performance. |
| `evolution:Promotion` | `core:KnowledgeObject` | Promotion decision. |
| `evolution:Rollback` | `core:KnowledgeObject` | Reversion to a previous version. |
| `evolution:EvolutionLineage` | `governance:ArtifactLineage` | Lineage across evolution steps. |
| `evolution:FeedbackRecord` | `core:KnowledgeObject` | Feedback used for improvement. |

### 38.2 Relationships

| Term | Domain → Range | Description |
| --- | --- | --- |
| `evolution:mutates` | `evolution:Mutation` → `core:KnowledgeObject` | Target of mutation. |
| `evolution:evaluates` | `evolution:EvaluationRun`/`evolution:OptimizationExperiment` → `evolution:CandidateVersion`/`agent:Role`/`core:KnowledgeObject` | Evaluation target. |
| `evolution:competesWith` | `evolution:CandidateVersion` → `evolution:CandidateVersion` | Competing candidate. |
| `evolution:outperforms` | `evolution:CandidateVersion` → `evolution:CandidateVersion` | Dominance result. |
| `evolution:regressesOn` | `evolution:CandidateVersion` → `evolution:FitnessMetric` | Regression axis. |
| `evolution:derivedFrom` | `evolution:CandidateVersion` → `core:Version`/`core:KnowledgeObject` | Source version. |
| `evolution:promotedTo` | `evolution:CandidateVersion` → `core:Version` | Promoted version. |
| `evolution:rolledBackTo` | `evolution:CandidateVersion`/`core:KnowledgeObject` → `core:Version` | Rollback target. |
| `evolution:splitFrom` | `agent:Role` → `agent:Role` | Source role. |
| `evolution:mergedFrom` | `agent:Role` → `agent:Role` | Source roles. |
| `evolution:usesOperator` | `evolution:Mutation` → `evolution:MutationOperator` | Operator. |
| `evolution:hasCandidate` | `evolution:OptimizationExperiment` → `evolution:CandidateVersion` | Candidate. |
| `evolution:evaluatedBy` | `evolution:CandidateVersion` → `evolution:EvaluationRun` | Evaluation. |
| `evolution:hasFitnessProfile` | `evolution:EvaluationRun`/`evolution:CandidateVersion` → `evolution:FitnessProfile` | Fitness profile. |
| `evolution:usesMetric` | `evolution:FitnessProfile`/`evolution:EvaluationRun` → `evolution:FitnessMetric` | Metric. |
| `evolution:hasCase` | `evolution:EvaluationDataset` → `evolution:EvaluationCase` | Case. |
| `evolution:usesDataset` | `evolution:EvaluationRun` → `evolution:EvaluationDataset` | Dataset. |
| `evolution:hasRegression` | `evolution:EvaluationRun`/`evolution:Promotion` → `evolution:Regression` | Regression. |
| `evolution:hasPromotion` | `evolution:CandidateVersion` → `evolution:Promotion` | Promotion. |
| `evolution:hasRollback` | `evolution:Promotion`/`core:Version` → `evolution:Rollback` | Rollback. |
| `evolution:hasLineage` | `evolution:EvolutionProcess`/`evolution:CandidateVersion` → `evolution:EvolutionLineage` | Lineage. |
| `evolution:usesFeedback` | `evolution:OptimizationExperiment` → `evolution:FeedbackRecord` | Feedback source. |
| `evolution:proposal` | `evolution:Mutation` → `governance:EvolutionProposal` | Governance proposal. |

### 38.3 Optimization dimensions

Task success, requirement coverage, output correctness, evidence completeness, context efficiency, token consumption, latency, tool reliability, rework, coordination overhead, generalization, regression rate.

Do not collapse these into one fitness score too early. Maintain a Pareto frontier so a fast, cheap role stays distinguishable from an expensive, reliable one. Promotion needs independent evaluation and deterministic promotion gates.

---

