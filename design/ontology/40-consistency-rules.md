## 40. Cross-domain consistency rules

These rules are machine-readable and testable. Most serious failures occur across domains.

| Rule | Required consistency |
| --- | --- |
| Data/UI alignment | Every UI binding references a valid data field or query output. |
| Authorization/UI alignment | UI actions reflect effective authorization. |
| Authorization/query alignment | Queries enforce the same access rules. |
| Reporting/data alignment | Metric definitions reference valid semantic data. |
| Event/data alignment | Events correspond to defined business changes. |
| Event/UI alignment | Subscriptions update the appropriate views. |
| Interaction/API alignment | UI transitions use supported operations. |
| Component/contract alignment | Implementations satisfy declared contracts. |
| Design/component alignment | Components conform to design tokens and rules. |
| Requirement/test alignment | Acceptance criteria have verification coverage. |
| Migration/version alignment | Schema changes preserve required compatibility. |
| Deployment/runtime alignment | Runtime dependencies are deployable. |
| Security/composition alignment | Connected components respect trust boundaries. |
| Documentation/code alignment | Generated documentation matches implementation. |
| Version alignment | Every composed artifact uses compatible dependencies. |

Add these as `test:TestCase` or `governance:Constraint` resources where useful, and check them in SHACL plus deterministic validators.

---

