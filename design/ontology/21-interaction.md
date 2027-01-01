## 22. Interaction (`interaction:`)

**Purpose:** Make interactions independent reusable behavior objects with state machines, not just component properties.

### 22.1 Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `interaction:InteractionPattern` | `core:KnowledgeObject`/`knowledge:Pattern` | Reusable interaction behavior. |
| `interaction:Interaction` | `core:KnowledgeObject` | Concrete interaction instance or definition. |
| `interaction:UserAction` | `core:KnowledgeObject` | Action a user can take. |
| `interaction:Gesture` | `core:KnowledgeObject` | Pointer or touch gesture. |
| `interaction:Trigger` | `core:KnowledgeObject` | Event or condition that starts a transition. |
| `interaction:Guard` | `core:Constraint` | Condition that must hold for a transition. |
| `interaction:StateMachine` | `core:Specification` | Interaction state machine. |
| `interaction:State` | `core:KnowledgeObject` | State in an interaction. |
| `interaction:Transition` | `core:KnowledgeObject` | State transition. |
| `interaction:ActionSequence` | `core:KnowledgeObject` | Ordered actions in a transition. |
| `interaction:Feedback` | `core:KnowledgeObject` | User-visible feedback. |
| `interaction:Animation` | `core:KnowledgeObject` | Animation or motion behavior. |
| `interaction:SideEffect` | `core:KnowledgeObject` | Side effect of an interaction. |
| `interaction:UndoOperation` | `core:KnowledgeObject` | Undo behavior. |
| `interaction:OptimisticOperation` | `core:KnowledgeObject` | Operation applied before confirmation. |
| `interaction:ErrorRecovery` | `core:KnowledgeObject` | Recovery behavior after failure. |
| `interaction:KeyboardBinding` | `core:KnowledgeObject` | Key binding. |
| `interaction:FocusTransition` | `core:KnowledgeObject` | Focus movement rule. |
| `interaction:InteractionContext` | `core:KnowledgeObject` | Context affecting interaction. |
| `interaction:InteractionSpecification` | `core:Specification` | Complete reusable interaction definition. |

### 22.2 Interaction pattern individuals

- **Editing:** `InlineEditing`, `MultiFieldEditing`, `Autosave`, `ExplicitSave`, `DraftState`, `Validation`, `UndoRedo`, `ConflictResolution`, `OptimisticInlineEdit`.
- **Collection management:** `Selection`, `BulkSelection`, `DragAndDrop`, `Reordering`, `Grouping`, `Filtering`, `Sorting`, `ColumnCustomization`, `SavedViews`.
- **Navigation:** `OpenDetail`, `DrillDown`, `Expand`, `Collapse`, `BreadcrumbNavigation`, `BackNavigation`, `KeyboardNavigation`.
- **Relationship management:** `AttachRelatedEntity`, `RemoveAssociation`, `ChangeRelationshipRole`, `ReassignOwnership`, `SelectMultipleRelatedRecords`, `CreateRelatedRecordInContext`.
- **Real-time:** `LiveRefresh`, `OptimisticUpdate`, `Reconciliation`, `ConflictNotification`, `PresenceIndication`, `EventAcknowledgement`.
- **Feedback:** `Toast`, `InlineValidation`, `ProgressIndicator`, `SuccessState`, `ErrorState`, `LoadingSkeleton`, `EmptyState`, `Confirmation`.

### 22.3 Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `interaction:hasInitialState` | Object | `interaction:InteractionPattern`/`interaction:StateMachine` → `interaction:State` | Initial state. |
| `interaction:hasState` | Object | `interaction:InteractionPattern`/`interaction:StateMachine` → `interaction:State` | State membership. |
| `interaction:hasTransition` | Object | `interaction:InteractionPattern`/`interaction:StateMachine` → `interaction:Transition` | Transition membership. |
| `interaction:hasTrigger` | Object | `interaction:Transition`/`interaction:InteractionPattern` → `interaction:Trigger`/`interaction:UserAction` | Trigger. |
| `interaction:sourceState` | Object | `interaction:Transition` → `interaction:State` | Source state. |
| `interaction:targetState` | Object | `interaction:Transition` → `interaction:State` | Destination state. |
| `interaction:hasGuard` | Object | `interaction:Transition` → `interaction:Guard` | Guard condition. |
| `interaction:hasAction` | Object | `interaction:Transition`/`interaction:ActionSequence` → `interaction:ActionSequence`/`interaction:UserAction`/`core:KnowledgeObject` | Action. |
| `interaction:hasFeedback` | Object | `interaction:Transition`/`interaction:State` → `interaction:Feedback` | Feedback. |
| `interaction:hasSideEffect` | Object | `interaction:Transition` → `interaction:SideEffect` | Side effect. |
| `interaction:hasAnimation` | Object | `interaction:Transition`/`interaction:Feedback` → `interaction:Animation` | Animation. |
| `interaction:hasErrorBehavior` | Object | `interaction:Transition`/`interaction:InteractionPattern` → `interaction:ErrorRecovery` | Error behavior. |
| `interaction:hasUndoBehavior` | Object | `interaction:InteractionPattern` → `interaction:UndoOperation` | Undo behavior. |
| `interaction:hasKeyboardBinding` | Object | `interaction:InteractionPattern`/`ui:Component` → `interaction:KeyboardBinding` | Keyboard binding. |
| `interaction:hasFocusTransition` | Object | `interaction:InteractionPattern`/`interaction:Transition` → `interaction:FocusTransition` | Focus change. |
| `interaction:usesOptimisticOperation` | Object | `interaction:Transition`/`interaction:InteractionPattern` → `interaction:OptimisticOperation` | Optimistic behavior. |
| `interaction:hasPrecondition` | Object | `interaction:Transition`/`interaction:InteractionPattern` → `core:Constraint` | Precondition. |
| `interaction:hasConcurrencyBehavior` | Datatype | `interaction:InteractionPattern` → `rdf:langString` | Concurrency behavior. |
| `interaction:hasFailureMode` | Datatype | `interaction:InteractionPattern` → `rdf:langString` | Failure mode. |
| `interaction:hasVisualTreatment` | Object | `interaction:State`/`design:VisualState` → `design:ComponentStyle`/`design:DesignToken` | Visual treatment. |
| `interaction:hasBehavior` | Datatype | `interaction:State` → `rdf:langString` | Interaction behavior. |

### 22.4 Example state machine: optimistic inline edit

```
Display -- edit action --> Editing --> (valid submit --> Saving -- success --> Saved)
Saving -- validation failure --> Editing
Saving -- network failure --> Error -- retry --> Saving
```

States: `DisplayState`, `EditingState`, `SavingState`, `SavedState`, `ErrorState`. Transitions: `BeginEdit`, `SubmitEdit`, `SaveSucceeded`, `SaveFailed`, `RetrySave`.

Interaction specification fields: trigger, preconditions, initialState, states, transitions, actions, effects, feedback, failureModes, recovery, undoBehavior, accessibilityBehavior, concurrencyBehavior.

---

