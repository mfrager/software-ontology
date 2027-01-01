## 24. Accessibility (`accessibility:`)

**Purpose:** Treat accessibility as a first-class engineering requirement with its own contract and tests.

### 24.1 Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `accessibility:AccessibilityStandard` | `core:KnowledgeObject` | WCAG, WAI-ARIA, or other standard. |
| `accessibility:AccessibilityCriterion` | `core:KnowledgeObject` | Individual success criterion. |
| `accessibility:AccessibilityRequirement` | `requirement:AccessibilityRequirement` | Requirement derived from a criterion. |
| `accessibility:AccessibilityTest` | `test:AccessibilityTest` | Accessibility test. |
| `accessibility:SemanticRole` | `core:KnowledgeObject` | ARIA or semantic role. |
| `accessibility:AccessibleName` | `core:KnowledgeObject` | Accessible name. |
| `accessibility:KeyboardInteraction` | `core:KnowledgeObject` | Keyboard operation definition. |
| `accessibility:FocusOrder` | `core:KnowledgeObject` | Focus sequence. |
| `accessibility:FocusManagement` | `core:KnowledgeObject` | Focus handling rules. |
| `accessibility:ScreenReaderBehavior` | `core:KnowledgeObject` | Announcement and reading behavior. |
| `accessibility:ContrastRequirement` | `core:Constraint` | Contrast ratio requirement. |
| `accessibility:MotionPreference` | `core:KnowledgeObject` | Reduced-motion preference. |
| `accessibility:AlternativeText` | `core:KnowledgeObject` | Text alternative for non-text content. |
| `accessibility:AccessibleState` | `core:KnowledgeObject` | Accessible state property. |
| `accessibility:AccessibleProperty` | `core:KnowledgeObject` | Accessible property. |
| `accessibility:AccessibilityFinding` | `core:KnowledgeObject` | Reported accessibility issue. |

### 24.2 Object properties

| Term | Domain → Range | Description |
| --- | --- | --- |
| `accessibility:conformsToCriterion` | `ui:Component`/`ui:View`/`core:Artifact` → `accessibility:AccessibilityCriterion` | Conformance target. |
| `accessibility:implementsSemanticRole` | `ui:Component` → `accessibility:SemanticRole` | Semantic role. |
| `accessibility:hasAccessibleName` | `ui:Component` → `accessibility:AccessibleName` | Accessible name. |
| `accessibility:supportsKeyboardOperation` | `ui:Component`/`interaction:InteractionPattern` → `accessibility:KeyboardInteraction` | Keyboard operation. |
| `accessibility:hasFocusOrder` | `ui:View`/`ui:Component` → `accessibility:FocusOrder` | Focus order. |
| `accessibility:announcesStateChange` | `ui:Component`/`interaction:InteractionPattern` → `accessibility:ScreenReaderBehavior` | State announcement. |
| `accessibility:providesAlternativeText` | `ui:Component`/`bi:Visualization` → `accessibility:AlternativeText` | Text alternative. |
| `accessibility:testedBy` | `ui:Component`/`ui:View`/`interaction:InteractionPattern` → `test:AccessibilityTest`/`accessibility:AccessibilityTest` | Test evidence. |
| `accessibility:hasContrastRequirement` | `ui:Component`/`design:DesignToken` → `accessibility:ContrastRequirement` | Contrast requirement. |
| `accessibility:hasFinding` | `accessibility:AccessibilityTest`/`ui:Component` → `accessibility:AccessibilityFinding` | Finding. |
| `accessibility:hasAccessibleState` | `ui:Component` → `accessibility:AccessibleState` | State property. |
| `accessibility:hasAccessibleProperty` | `ui:Component` → `accessibility:AccessibleProperty` | Property. |
| `accessibility:respectsMotionPreference` | `interaction:Animation`/`ui:Component` → `accessibility:MotionPreference` | Motion preference. |
| `accessibility:remediates` | `accessibility:AccessibilityFinding` → `ui:Component`/`design:DesignConstraint` | Fix link. |

### 24.3 Datatype properties

| Term | Domain → Range | Description |
| --- | --- | --- |
| `accessibility:wcagLevel` | `accessibility:AccessibilityCriterion` → `xsd:string` | A, AA, or AAA. |
| `accessibility:contrastRatio` | `accessibility:ContrastRequirement` → `xsd:decimal` | Required ratio. |
| `accessibility:keyBinding` | `accessibility:KeyboardInteraction` → `xsd:string` | Key or shortcut. |
| `accessibility:focusable` | `ui:Component` → `xsd:boolean` | Focusable flag. |
| `accessibility:keyboardOperable` | `ui:Component` → `xsd:boolean` | Full keyboard operation. |
| `accessibility:screenReaderTested` | `ui:Component` → `xsd:boolean` | Screen-reader test status. |
| `accessibility:findingStatus` | `accessibility:AccessibilityFinding` → `xsd:string` | Open, fixed, or accepted. |

Link UI components and interaction patterns to WCAG criteria and WAI-ARIA Authoring Practices. Semantic correctness and accessibility conformance must be tested, not inferred because a component declares an ARIA role.

SHACL 1.2 User Interfaces is an integration target for generating forms from RDF shapes. Its scope is form rendering, not complete page composition, visual design systems, or application interaction behavior. Treat it as a Working Draft integration target.

---

