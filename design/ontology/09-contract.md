## 10. Contracts (`contract:`)

**Purpose:** Define exact boundaries, data shapes, obligations, and guarantees.

### 10.1 Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `contract:Contract` | `core:Contract` | Machine-checkable behavioral obligation. |
| `contract:Interface` | `core:Interface` | Boundary exposed or consumed. |
| `contract:InputPort` | `core:Port` | Input connection point. |
| `contract:OutputPort` | `core:Port` | Output connection point. |
| `contract:DataContract` | `contract:Contract` | Shape and semantics of exchanged data. |
| `contract:Schema` | `core:KnowledgeObject` | Structural definition of data or messages. |
| `contract:SchemaProperty` | `core:KnowledgeObject` | Property in a schema. |
| `contract:Precondition` | `core:Constraint` | Must hold before an operation. |
| `contract:Postcondition` | `core:Constraint` | Must hold after an operation. |
| `contract:ErrorContract` | `contract:Contract` | Failure and error behavior. |
| `contract:Protocol` | `core:KnowledgeObject` | Interaction protocol. |
| `contract:CompatibilityRule` | `core:Constraint` | Contract compatibility rule. |
| `contract:DependencyConstraint` | `core:Constraint` | Dependency version or capability limit. |
| `contract:ParameterDefinition` | `core:Parameter` | Parameter schema and constraints. |

### 10.2 Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `contract:hasInput` | Object | `contract:Interface` → `contract:DataContract`/`contract:Schema` | Accepted input. |
| `contract:hasOutput` | Object | `contract:Interface` → `contract:DataContract`/`contract:Schema` | Produced output. |
| `contract:exposes` | Object | `core:Artifact` → `contract:Interface` | Exposed interface; subproperty of `core:hasInterface`. |
| `contract:consumes` | Object | `core:Artifact` → `contract:Interface` | Consumed interface. |
| `contract:hasPort` | Object | `contract:Interface`/`core:Artifact` → `core:Port` | Port. |
| `contract:hasPrecondition` | Object | `contract:Contract` → `contract:Precondition` | Precondition. |
| `contract:hasPostcondition` | Object | `contract:Contract` → `contract:Postcondition` | Postcondition. |
| `contract:hasInvariant` | Object | `contract:Contract` → `core:Invariant` | Invariant. |
| `contract:hasConstraint` | Object | `contract:Contract` → `core:Constraint` | Constraint. |
| `contract:hasProtocol` | Object | `contract:Contract` → `contract:Protocol` | Protocol. |
| `contract:hasErrorBehavior` | Object | `contract:Contract` → `contract:ErrorContract` | Failure contract. |
| `contract:hasProperty` | Object | `contract:Schema` → `contract:SchemaProperty` | Schema property. |
| `contract:propertyType` | Object | `contract:SchemaProperty` → `data:DataType`/`contract:Schema` | Property type. |
| `contract:parentSchema` | Object | `contract:Schema` → `contract:Schema` | Schema inheritance. |
| `contract:contractVersion` | Object | `contract:Contract` → `core:Version` | Contract version. |
| `contract:compatibleWithContract` | Symmetric object | `contract:Contract` → `contract:Contract` | Compatible contracts. |
| `contract:inputPort` | Object | `contract:Contract` → `contract:InputPort` | Input port. |
| `contract:outputPort` | Object | `contract:Contract` → `contract:OutputPort` | Output port. |
| `contract:protocolName` | Datatype | `contract:Protocol` → `xsd:string` | Protocol identifier. |
| `contract:required` | Datatype | `contract:SchemaProperty` → `xsd:boolean` | Required property. |
| `contract:cardinality` | Datatype | `contract:SchemaProperty` → `xsd:string` | Property cardinality. |

A contract can require inputs and guarantee outputs, preconditions, postconditions, invariants, error behavior, and protocol. These are obligations, not implementation details.

---



## Contracts expansion

### Additional classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `contract:ContractAssumption` | `formal:Assumption` | Condition assumed by a contract. |
| `contract:ContractGuarantee` | `formal:Guarantee` | Condition guaranteed by a contract. |
| `contract:TemporalContract` | `contract:Contract` | Contract with temporal obligations. |
| `contract:SafetyObligation` | `formal:SafetyProperty` | Obligation that bad states never occur. |
| `contract:LivenessObligation` | `formal:LivenessProperty` | Obligation that good states eventually occur. |
| `contract:RefinementLink` | `formal:Refinement` | Refinement from one contract or specification to another. |
| `contract:InterfaceVersion` | `core:Version` | Version of an interface contract. |
| `contract:GuaranteeCondition` | `core:Constraint` | Condition guaranteed under assumptions. |

### Additional properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `contract:assumes` | Object | `contract:Contract` → `contract:ContractAssumption` | Contract assumption. |
| `contract:guarantees` | Object | `contract:Contract` → `contract:ContractGuarantee` | Contract guarantee. |
| `contract:underCondition` | Object | `contract:ContractGuarantee` → `contract:ContractAssumption`/`core:Constraint` | Condition under which guarantee holds. |
| `contract:hasTemporalObligation` | Object | `contract:TemporalContract` → `contract:SafetyObligation`/`contract:LivenessObligation` | Temporal obligation. |
| `contract:hasSafetyObligation` | Object | `contract:TemporalContract` → `contract:SafetyObligation` | Safety obligation. |
| `contract:hasLivenessObligation` | Object | `contract:TemporalContract` → `contract:LivenessObligation` | Liveness obligation. |
| `contract:refinesContract` | Object | `contract:Contract`/`contract:RefinementLink` → `contract:Contract` | Refined contract. |
| `contract:refinedBy` | Object | `contract:Contract` → `contract:Contract` | Refining contract. |
| `contract:hasInterfaceVersion` | Object | `contract:Interface`/`contract:Contract` → `contract:InterfaceVersion` | Interface version. |
| `contract:compatibleWithVersion` | Object | `contract:InterfaceVersion` → `contract:InterfaceVersion` | Compatible interface version. |
