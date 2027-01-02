# Portable planning and delivery plans (`plan:`)

**Purpose:** Model portable planning domains, problems, runs, results, and readable delivery plans with OWL classes and properties compatible with PDDL, Web-PDDL, ANML, and HDDL.

## Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `plan:Domain` | `core:Specification` | Reusable planning domain with types, fluents, actions, tasks, methods, and constraints. |
| `plan:PlanningProblem` | `core:Specification` | Planning problem with a domain, objects, initial state, goals, constraints, and metric. |
| `plan:Type` | | Type or class in the planning domain. |
| `plan:Object` | | Typed constant or problem object. |
| `plan:Parameter` | | Typed action, task, fluent, or query parameter. |
| `plan:Fluent` | | State variable or resource. |
| `plan:Predicate` | `plan:Fluent` | Boolean fluent. |
| `plan:Function` | `plan:Fluent` | Numeric, temporal, or resource function. |
| `plan:Expression` | | Normalized formula or value tree used by conditions, effects, goals, metrics, and axioms. |
| `plan:Action` | | Action schema with parameters, conditions, and effects. |
| `plan:InstantaneousAction` | `plan:Action` | Action with no duration. |
| `plan:DurativeAction` | `plan:Action` | Action with duration, timed conditions, and timed effects. |
| `plan:Condition` | | Formula with a timing or interval qualifier. |
| `plan:Effect` | | State change with a timing or interval qualifier. |
| `plan:Timing` | | Start, end, absolute time, or relative time point. |
| `plan:Interval` | | Interval with start and end bounds. |
| `plan:Task` | | Compound or primitive task in a hierarchical task network. |
| `plan:Method` | | Decomposition of a task into subtasks. |
| `plan:Subtask` | | Task or action invocation inside a method or task network. |
| `plan:TaskNetwork` | | Root task network or method body. |
| `plan:Constraint` | | Trajectory, duration, ordering, or logical axiom constraint. |
| `plan:Query` | | Web-PDDL query with query variables and a formula. |
| `plan:Metric` | | Optimization objective. |
| `plan:PlanningRun` | `prov:Activity` | Solver, validator, compiler, or simulation run. |
| `plan:PlanResult` | | Solver or validator output for one planning problem. |
| `plan:PlanAction` | | Grounded action occurrence with parameters, time, duration, and decomposition parent. |
| `plan:Plan` | `core:Specification` | Delivery plan for the project or a scoped part. |
| `plan:PlanNode` | `core:KnowledgeObject` | Common superclass for delivery plan entries. |
| `plan:Phase` | `plan:PlanNode` | Major stage of work. |
| `plan:Section` | `plan:PlanNode` | Grouping inside a phase, section, or step. |
| `plan:Step` | `plan:PlanNode` | Actionable step. |
| `plan:Milestone` | `plan:PlanNode` | Checkpoint or decision point. |

## Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `plan:namespaceIri` | Datatype | `plan:Domain`/`plan:PlanningProblem`/`plan:Type`/`plan:Object`/`plan:Fluent`/`plan:Action`/`plan:Task`/`plan:Method` → `xsd:anyURI` | Source namespace IRI preserved for round-trip. |
| `plan:namespacePrefix` | Datatype | `plan:Domain`/`plan:PlanningProblem`/`plan:Type`/`plan:Object`/`plan:Fluent`/`plan:Action`/`plan:Task`/`plan:Method` → `xsd:string` | Source namespace prefix preserved for round-trip. |
| `plan:symbol` | Datatype | `plan:Domain`/`plan:PlanningProblem`/`plan:Type`/`plan:Object`/`plan:Fluent`/`plan:Action`/`plan:Task`/`plan:Method` → `xsd:string` | Source local symbol preserved for round-trip. |
| `plan:sourceFormat` | Datatype | `plan:Domain`/`plan:PlanningProblem` → `xsd:string` | Source format such as pddl, web-pddl, anml, hddl, or native. |
| `plan:sourceDigest` | Datatype | `plan:Domain`/`plan:PlanningProblem` → `xsd:string` | Digest of the imported source file. |
| `plan:sourcePath` | Datatype | `plan:Domain`/`plan:PlanningProblem` → `xsd:string` | Project-relative path of the imported source file. |
| `plan:domain` | Object | `plan:PlanningProblem`/`plan:PlanningRun`/`plan:PlanResult` → `plan:Domain` | Domain used by a problem, run, or result. |
| `plan:imports` | Object | `plan:Domain` → `plan:Domain` | Imported domain or ontology. |
| `plan:hasType` | Object | `plan:Domain` → `rdf:List` | Ordered list of domain types. |
| `plan:hasObject` | Object | `plan:Domain` → `rdf:List` | Ordered list of domain or problem objects. |
| `plan:hasFluent` | Object | `plan:Domain` → `rdf:List` | Ordered list of domain fluents. |
| `plan:hasAction` | Object | `plan:Domain` → `rdf:List` | Ordered list of domain actions. |
| `plan:hasTask` | Object | `plan:Domain` → `rdf:List` | Ordered list of domain tasks. |
| `plan:hasMethod` | Object | `plan:Domain` → `rdf:List` | Ordered list of domain methods. |
| `plan:superType` | Object | `plan:Type` → `plan:Type` | Supertype in the type hierarchy. |
| `plan:sameAsType` | Object | `plan:Type` → `plan:Type` | Web-PDDL type equality. |
| `plan:disjointType` | Object | `plan:Type` → `plan:Type` | Disjoint type. |
| `plan:parameter` | Object | `plan:Action`/`plan:Task`/`plan:Fluent`/`plan:Query`/`plan:Method` → `rdf:List` | Ordered action, task, fluent, or query parameter list. |
| `plan:parameterType` | Object | `plan:Parameter` → `plan:Type` | Type of a parameter. |
| `plan:returnType` | Object | `plan:Fluent`/`plan:Query` → `plan:Type` | Return type of a fluent or query. |
| `plan:fluentKind` | Datatype | `plan:Fluent` → `xsd:string` | Boolean, numeric, resource, or temporal fluent kind. |
| `plan:valueType` | Object | `plan:Fluent` → `plan:Type` | Value type of a fluent. |
| `plan:expressionKind` | Datatype | `plan:Expression` → `xsd:string` | Kind of normalized expression node. |
| `plan:operator` | Datatype | `plan:Expression` → `xsd:string` | Operator of an expression node. |
| `plan:operands` | Object | `plan:Expression` → `rdf:List` | Ordered operand list of an expression node. |
| `plan:literal` | Datatype | `plan:Expression` → `xsd:string` | Literal value of an expression node. |
| `plan:variable` | Datatype | `plan:Expression` → `xsd:string` | Variable name of an expression node. |
| `plan:fluent` | Object | `plan:Expression` → `plan:Fluent` | Fluent referenced by an expression node. |
| `plan:expression` | Object | `plan:Condition`/`plan:Effect`/`plan:Constraint`/`plan:Query`/`plan:Metric` → `plan:Expression` | Formula or value tree of a condition, effect, constraint, query, or metric. |
| `plan:precondition` | Object | `plan:Action` → `plan:Expression` | Precondition formula of an action. |
| `plan:condition` | Object | `plan:Action`/`plan:Method` → `plan:Condition` | Condition used by an action or method. |
| `plan:effect` | Object | `plan:Action` → `plan:Effect` | Effect of an action. |
| `plan:interval` | Object | `plan:Condition`/`plan:Effect` → `plan:Interval` | Timing interval of a condition or effect. |
| `plan:conditionKind` | Datatype | `plan:Condition` → `xsd:string` | Timing qualifier of a condition: start, end, over interval, at start, at end, or continuous. |
| `plan:effectKind` | Datatype | `plan:Effect` → `xsd:string` | Timing qualifier of an effect: start, end, over interval, at start, at end, or continuous. |
| `plan:timePoint` | Object | `plan:Timing` → `plan:Expression` | Time point expression for a timing qualifier. |
| `plan:duration` | Object | `plan:DurativeAction` → `plan:Expression` | Duration expression or duration constraint of a durative action. |
| `plan:subtask` | Object | `plan:Method`/`plan:TaskNetwork` → `rdf:List` | Ordered subtask list of a method or task network. |
| `plan:task` | Object | `plan:Method`/`plan:Subtask` → `plan:Task` | Task referenced by a method or subtask. |
| `plan:method` | Object | `plan:TaskNetwork`/`plan:Subtask` → `plan:Method` | Method used for a task decomposition. |
| `plan:ordering` | Datatype | `plan:Method`/`plan:TaskNetwork` → `xsd:string` | Ordering constraint among subtasks. |
| `plan:decomposition` | Object | `plan:Method` → `plan:TaskNetwork` | Method body task network. |
| `plan:taskNetwork` | Object | `plan:PlanningProblem` → `plan:TaskNetwork` | Root task network of a hierarchical problem. |
| `plan:initialValue` | Object | `plan:PlanningProblem` → `rdf:List` | Ordered initial state values. |
| `plan:goal` | Object | `plan:PlanningProblem` → `plan:Expression` | Goal expression. |
| `plan:constraint` | Object | `plan:PlanningProblem`/`plan:Domain` → `plan:Constraint` | Constraint of a problem or domain. |
| `plan:query` | Object | `plan:Domain`/`plan:PlanningProblem` → `plan:Query` | Web-PDDL query attached to a domain or problem. |
| `plan:metric` | Object | `plan:PlanningProblem` → `plan:Metric` | Optimization objective of a problem. |
| `plan:queryVariable` | Object | `plan:Query` → `rdf:List` | Ordered query variable list. |
| `plan:usesFeature` | Object | `plan:Domain`/`plan:PlanningProblem` → `core:KnowledgeObject` | Feature flag such as classical, numeric, temporal, or hierarchical. |
| `plan:optimizationDirection` | Datatype | `plan:Metric` → `xsd:string` | Minimize or maximize. |
| `plan:metricKind` | Datatype | `plan:Metric` → `xsd:string` | Metric expression kind. |
| `plan:engine` | Datatype | `plan:PlanningRun` → `xsd:string` | Name of the solver, validator, compiler, or simulation engine. |
| `plan:engineVersion` | Datatype | `plan:PlanningRun` → `xsd:string` | Version of the planning engine. |
| `plan:upVersion` | Datatype | `plan:PlanningRun` → `xsd:string` | Version of Unified Planning used for the run. |
| `plan:problemDigest` | Datatype | `plan:PlanningRun`/`plan:PlanResult` → `xsd:string` | Canonical digest of the planning problem. |
| `plan:resultKind` | Datatype | `plan:PlanResult` → `xsd:string` | Result kind: sequential, time-triggered, or hierarchical. |
| `plan:status` | Datatype | `plan:PlanningRun`/`plan:PlanResult`/`plan:Plan`/`plan:PlanNode` → `xsd:string` | Run, result, or plan status. |
| `plan:result` | Object | `plan:PlanningProblem`/`plan:Plan` → `plan:PlanResult` | Solver or validator result for a problem or delivery plan. |
| `plan:planAction` | Object | `plan:PlanResult` → `rdf:List` | Ordered grounded action list of a result. |
| `plan:action` | Object | `plan:PlanAction` → `plan:Action` | Action schema referenced by a grounded action occurrence. |
| `plan:parameters` | Object | `plan:PlanAction` → `rdf:List` | Ordered grounded action arguments. |
| `plan:startTime` | Datatype | `plan:PlanAction` → `xsd:string` | Occurrence time of a grounded action. |
| `plan:parentSubtask` | Object | `plan:PlanAction` → `plan:Subtask` | Decomposition parent subtask of a grounded action. |
| `plan:metricValue` | Datatype | `plan:PlanResult` → `xsd:decimal` | Achieved metric value when reported by the engine. |
| `plan:problem` | Object | `plan:PlanningRun`/`plan:PlanResult` → `plan:PlanningProblem` | Problem used or returned by a run or result. |
| `plan:run` | Object | `plan:PlanResult` → `plan:PlanningRun` | Run that produced a result. |
| `plan:hasPhase` | Object | `plan:Plan` → `rdf:List` | Ordered phase list of a delivery plan. Subproperty of `plan:children`. |
| `plan:children` | Object | `plan:Plan`/`plan:PlanNode` → `rdf:List` | Ordered child node list of a plan or plan node. |
| `plan:parent` | Object | `plan:PlanNode` → `plan:Plan`/`plan:PlanNode` | Parent plan or plan node; inverse of child containment. |
| `plan:dependsOn` | Object | `plan:PlanNode` → `plan:PlanNode`/`plan:Plan` | External dependency of a plan node. |
| `plan:addresses` | Object | `plan:PlanNode` → `core:KnowledgeObject` | Requirement or design resource addressed by a plan node. |
| `plan:produces` | Object | `plan:PlanNode` → `core:Artifact` | Artifact or deliverable produced by a plan node. |
| `plan:assignedTo` | Object | `plan:PlanNode` → `prov:Agent` | Agent or role assigned to a plan node. |
| `plan:realizes` | Object | `plan:Plan` → `plan:PlanningProblem` | Formal planning problem addressed by a delivery plan. |
| `plan:mapsTo` | Object | `plan:PlanNode` → `plan:Action`/`plan:Task` | Action or task represented by a plan node. |
| `plan:entryCondition` | Object | `plan:PlanNode` → `plan:Condition` | Formal entry condition of a plan node. |
| `plan:exitCondition` | Object | `plan:PlanNode` → `plan:Condition` | Formal exit condition of a plan node. |
| `plan:purpose` | Datatype | `plan:Plan`/`plan:PlanNode` → `rdf:langString` | Why the plan or node exists. |
| `plan:entryCriteria` | Datatype | `plan:PlanNode` → `rdf:langString` | Readable condition required before starting a plan node. |
| `plan:exitCriteria` | Datatype | `plan:PlanNode` → `rdf:langString` | Readable condition required before completing a plan node. |
| `plan:nodeKind` | Datatype | `plan:PlanNode` → `xsd:string` | Node kind: phase, section, step, or milestone. |
| `plan:note` | Datatype | `plan:Plan`/`plan:PlanNode` → `rdf:langString` | Additional plan note. |
