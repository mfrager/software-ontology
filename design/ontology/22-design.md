## 23. Design systems (`design:`)

**Purpose:** Encode visual and behavioral conventions as a system, not only CSS variables.

### 23.1 Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `design:DesignSystem` | `core:KnowledgeObject` | Complete visual and interaction language. |
| `design:DesignLanguage` | `core:Specification` | Normative design rules. |
| `design:DesignToken` | `core:KnowledgeObject` | Color, typography, spacing, and other token. |
| `design:PrimitiveToken` | `design:DesignToken` | Raw value token. |
| `design:SemanticToken` | `design:DesignToken` | Role-based token. |
| `design:ColorToken` | `design:DesignToken` | Color token. |
| `design:TokenGroup` | `core:KnowledgeObject` | Token grouping. |
| `design:TokenAlias` | `core:KnowledgeObject` | Alias from role to value or another token. |
| `design:Theme` | `core:KnowledgeObject` | Token and style configuration. |
| `design:ThemeVariant` | `design:Theme` | Theme variant. |
| `design:ColorPalette` | `core:KnowledgeObject` | Color palette. |
| `design:TypographyScale` | `core:KnowledgeObject` | Type scale. |
| `design:SpacingScale` | `core:KnowledgeObject` | Spacing scale. |
| `design:ElevationScale` | `core:KnowledgeObject` | Elevation scale. |
| `design:MotionScale` | `core:KnowledgeObject` | Motion scale. |
| `design:ComponentStyle` | `core:KnowledgeObject` | Visual style for a component. |
| `design:ComponentVariant` | `core:KnowledgeObject` | Variant of a component. |
| `design:VisualState` | `skos:Concept` | Visual state, e.g. hover, focus, disabled. |
| `design:IconSet` | `core:KnowledgeObject` | Icon library. |
| `design:IllustrationStyle` | `core:KnowledgeObject` | Illustration conventions. |
| `design:DensityMode` | `skos:Concept` | Comfortable, compact, or dense. |
| `design:ResponsiveRule` | `core:Constraint` | Design responsiveness rule. |
| `design:DesignConstraint` | `core:Constraint` | Visual or behavioral design constraint. |

### 23.2 Design primitives

| Kind | Terms |
| --- | --- |
| Color | `design:Color`, `design:ColorRole` |
| Typography | `design:FontFamily`, `design:FontWeight`, `design:FontSize`, `design:LineHeight`, `design:LetterSpacing`, `design:TypographyRole` |
| Space and shape | `design:Spacing`, `design:Border`, `design:Radius`, `design:Shadow`, `design:Elevation`, `design:Opacity`, `design:Sizing`, `design:ZIndex` |
| Iconography | `design:Iconography` |
| Motion | `design:MotionDuration`, `design:Easing` |
| Responsive | `design:Breakpoint` (also `ui:Breakpoint`) |

### 23.3 Semantic token roles

`design:PrimaryAction`, `design:SecondaryAction`, `design:DestructiveAction`, `design:Success`, `design:Warning`, `design:Error`, `design:Informational`, `design:Surface`, `design:ElevatedSurface`, `design:MutedSurface`, `design:BorderColor`, `design:FocusRing`, `design:TextPrimary`, `design:TextSecondary`, `design:TextDisabled`, `design:Selection`, `design:Hover`, `design:Active`, `design:Disabled`.

### 23.4 Visual states

`design:Default`, `design:Hover`, `design:Focus`, `design:Active`, `design:Selected`, `design:Disabled`, `design:Loading`, `design:Success`, `design:Warning`, `design:Error`, `design:Expanded`, `design:Collapsed`, `design:ReadOnly`.

Each visual state specifies visual treatment and interaction behavior.

### 23.5 Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `design:tokenValue` | Datatype | `design:DesignToken` → `xsd:string` | Raw token value. |
| `design:tokenType` | Datatype | `design:DesignToken` → `xsd:string` | Token type. |
| `design:semanticRole` | Object | `design:DesignToken` → `skos:Concept`/`design:SemanticToken` | Semantic role. |
| `design:aliasOf` | Object | `design:DesignToken`/`design:TokenAlias` → `design:DesignToken` | Alias target. |
| `design:belongsToGroup` | Object | `design:DesignToken` → `design:TokenGroup` | Group membership. |
| `design:belongsToTheme` | Object | `design:DesignToken` → `design:Theme` | Theme membership. |
| `design:hasVariant` | Object | `design:Theme`/`ui:Component` → `design:ThemeVariant`/`design:ComponentVariant` | Variant. |
| `design:hasVisualState` | Object | `design:ComponentStyle`/`design:ComponentVariant` → `design:VisualState` | State styling. |
| `design:conformsToDesignRule` | Object | `ui:Component`/`ui:ViewTemplate` → `design:DesignConstraint` | Design rule conformance. |
| `design:tokenFormatFile` | Datatype | `design:DesignSystem` → `xsd:anyURI` | Linked Design Tokens Format file. |
| `design:motionDuration` | Datatype | `design:Animation`/`ui:Animation` → `xsd:duration` | Duration. |
| `design:easing` | Datatype | `design:Animation` → `xsd:string` | Easing function. |
| `design:prefersReducedMotion` | Object | `design:DesignConstraint` → `accessibility:MotionPreference` | Reduced motion behavior. |

A button should depend on `design:PrimaryAction` role, not a literal hex color. This lets the design system change without rewriting templates. Design rules also apply at higher levels: a dashboard template can require a grid, spacing rhythm, card hierarchy, and responsive behavior.

W3C Design Tokens Community Group format is a serialization target. Link exported token files through `design:tokenFormatFile`; keep richer semantics in RDF.

---

