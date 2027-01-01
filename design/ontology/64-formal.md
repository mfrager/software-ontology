# Formal contracts and verification (`formal:`)

**Purpose:** Model formal specifications, temporal properties, refinement, proofs, and counterexamples.

## Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `formal:FormalSpecification` | `core:Specification` | Specification in a formal language. |
| `formal:Assumption` | `core:Constraint` | Condition assumed to be true. |
| `formal:Guarantee` | `core:Constraint` | Condition guaranteed to be true. |
| `formal:TemporalProperty` | `core:Constraint` | Property over time. |
| `formal:SafetyProperty` | `formal:TemporalProperty` | Property that bad states never occur. |
| `formal:LivenessProperty` | `formal:TemporalProperty` | Property that good states eventually occur. |
| `formal:Refinement` | `core:KnowledgeObject` | Relation where a concrete model refines an abstract one. |
| `formal:Proof` | `test:VerificationEvidence` | Formal proof of a property. |
| `formal:ProofObligation` | `core:KnowledgeObject` | Condition that must be proved. |
| `formal:ModelCheckRun` | `test:TestRun` | Run of a model checker. |
| `formal:CounterexampleTrace` | `core:KnowledgeObject` | Trace that disproves a property. |
| `formal:SymbolicExecutionRun` | `test:TestRun` | Run of symbolic execution. |
| `formal:InvariantProof` | `formal:Proof` | Proof of an invariant. |
| `formal:SpecificationLanguage` | `technology:Standard` | Formal language or logic used. |

## Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `formal:refinesSpecification` | Object | `formal:FormalSpecification`/`formal:Refinement` → `formal:FormalSpecification`/`core:Specification` | Refined specification. |
| `formal:refinedBy` | Object | `formal:FormalSpecification`/`core:Specification` → `formal:FormalSpecification` | Refining specification. |
| `formal:provesProperty` | Object | `formal:Proof` → `formal:TemporalProperty`/`core:Constraint` | Proved property. |
| `formal:violatesProperty` | Object | `formal:CounterexampleTrace` → `formal:TemporalProperty`/`core:Constraint` | Violated property. |
| `formal:dischargesObligation` | Object | `formal:Proof` → `formal:ProofObligation` | Discharged obligation. |
| `formal:producesCounterexample` | Object | `formal:ModelCheckRun`/`formal:SymbolicExecutionRun` → `formal:CounterexampleTrace` | Counterexample. |
| `formal:hasProofObligation` | Object | `formal:FormalSpecification`/`contract:Contract` → `formal:ProofObligation` | Proof obligation. |
| `formal:assumes` | Object | `formal:FormalSpecification`/`contract:Contract` → `formal:Assumption` | Assumption. |
| `formal:guarantees` | Object | `formal:FormalSpecification`/`contract:Contract` → `formal:Guarantee` | Guarantee. |
| `formal:hasTemporalProperty` | Object | `formal:FormalSpecification`/`contract:Contract` → `formal:TemporalProperty` | Temporal property. |
| `formal:isSafetyProperty` | Datatype | `formal:TemporalProperty` → `xsd:boolean` | Safety flag. |
| `formal:isLivenessProperty` | Datatype | `formal:TemporalProperty` → `xsd:boolean` | Liveness flag. |
| `formal:usesSpecificationLanguage` | Object | `formal:FormalSpecification` → `formal:SpecificationLanguage` | Specification language. |
| `formal:modelChecks` | Object | `formal:ModelCheckRun` → `formal:FormalSpecification`/`core:Artifact` | Checked model. |
