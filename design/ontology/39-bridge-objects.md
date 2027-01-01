## 39. Cross-cutting bridge objects

These objects connect static knowledge to active engineering and deserve first-class treatment.

| Object | Canonical term | Why it matters |
| --- | --- | --- |
| Engineering decision | `core:EngineeringDecision`, `architecture:ArchitecturalDecision` | Records why a design was selected. |
| Engineering constraint | `core:Constraint`, `composition:CompositionConstraint` | Prevents incompatible compositions. |
| Engineering invariant | `core:Invariant` | Preserves critical correctness properties. |
| Capability | `core:Capability` | Allows interchangeable implementations. |
| Contract | `core:Contract` | Defines exact component behavior. |
| Composition recipe | `composition:CompositionRecipe` | Describes how to build a larger system. |
| Context requirement | `context:ContextRequirement` | Determines what an RLM node needs. |
| Verification evidence | `test:VerificationEvidence` | Establishes whether an artifact works. |
| Change impact | `governance:ChangeImpact` | Describes effects of modifications. |
| Evolution proposal | `governance:EvolutionProposal` | Represents proposed library improvement. |
| Artifact lineage | `governance:ArtifactLineage` | Tracks derivation and version history. |
| Quality profile | `quality:QualityProfile` | Describes independently measured quality. |

### Four representations of one capability

A CRM contact detail experience can appear in four connected forms:

1. **Knowledge:** a design principle explaining that contact detail views should prioritize identity and important relationships.
2. **Specification:** a machine-checkable description that the view must expose identity, account associations, ownership, and activity.
3. **Template:** a configurable composition of header, property groups, relationship panels, and activity timeline, with parameters and alternatives.
4. **Implementation:** a concrete React implementation with project design system, data bindings, version, dependencies, and tests.

The loop: knowledge informs specifications; specifications constrain templates; templates generate implementations; implementations produce verification evidence; verification results improve knowledge and templates.

---

