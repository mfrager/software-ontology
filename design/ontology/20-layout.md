## 21. Layout (`ui:`, layout submodule)

**Purpose:** Make layout independently composable and constraint-based.

### 21.1 Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `ui:GridLayout` | `ui:Layout` | Grid layout. |
| `ui:FlexLayout` | `ui:Layout` | Flex layout. |
| `ui:StackLayout` | `ui:Layout` | Stack layout. |
| `ui:SplitLayout` | `ui:Layout` | Split layout. |
| `ui:SidebarLayout` | `ui:Layout` | Sidebar layout. |
| `ui:MasterDetailLayout` | `ui:Layout` | Master-detail layout. |
| `ui:MasonryLayout` | `ui:Layout` | Masonry layout. |
| `ui:ResponsiveLayout` | `ui:Layout` | Adaptive by breakpoint. |
| `ui:AdaptiveLayout` | `ui:Layout` | Adaptive by context. |
| `ui:GridTrack` | `core:KnowledgeObject` | Row or column track. |
| `ui:Breakpoint` | `core:KnowledgeObject` | Responsive breakpoint. |
| `ui:Container` | `ui:Region` | Contained layout area. |
| `ui:Alignment` | `skos:Concept` | Alignment option. |
| `ui:SpacingRule` | `core:Constraint` | Spacing rule. |
| `ui:OverflowRule` | `core:Constraint` | Overflow behavior. |
| `ui:StickyRule` | `core:Constraint` | Sticky positioning. |
| `ui:AspectRatioRule` | `core:Constraint` | Aspect ratio. |
| `ui:VisibilityRule` | `core:Constraint` | Visibility rule. |

### 21.2 Layout properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `ui:direction` | Datatype | `ui:Layout` → `xsd:string` | Row, column, or other. |
| `ui:alignment` | Object | `ui:Layout` → `ui:Alignment` | Alignment. |
| `ui:distribution` | Datatype | `ui:Layout` → `xsd:string` | Space distribution. |
| `ui:gap` | Datatype | `ui:Layout` → `xsd:string` | Gap token or value. |
| `ui:padding` | Datatype | `ui:Layout` → `xsd:string` | Padding token or value. |
| `ui:margin` | Datatype | `ui:Layout` → `xsd:string` | Margin token or value. |
| `ui:width` | Datatype | `ui:Region`/`ui:Layout` → `xsd:string` | Width. |
| `ui:height` | Datatype | `ui:Region`/`ui:Layout` → `xsd:string` | Height. |
| `ui:minWidth` | Datatype | `ui:Region`/`ui:Layout` → `xsd:string` | Minimum width. |
| `ui:maxWidth` | Datatype | `ui:Region`/`ui:Layout` → `xsd:string` | Maximum width. |
| `ui:minHeight` | Datatype | `ui:Region`/`ui:Layout` → `xsd:string` | Minimum height. |
| `ui:maxHeight` | Datatype | `ui:Region`/`ui:Layout` → `xsd:string` | Maximum height. |
| `ui:gridColumns` | Datatype | `ui:GridLayout` → `xsd:string` | Column definition. |
| `ui:gridRows` | Datatype | `ui:GridLayout` → `xsd:string` | Row definition. |
| `ui:columnSpan` | Datatype | `ui:Region` → `xsd:integer` | Grid column span. |
| `ui:rowSpan` | Datatype | `ui:Region` → `xsd:integer` | Grid row span. |
| `ui:breakpoint` | Object | `ui:ResponsiveRule`/`ui:ResponsiveLayout` → `ui:Breakpoint` | Target breakpoint. |
| `ui:overflow` | Datatype | `ui:Region` → `xsd:string` | Overflow mode. |
| `ui:sticky` | Datatype | `ui:Region` → `xsd:boolean` | Sticky flag. |
| `ui:visibility` | Datatype | `ui:Region` → `xsd:string` | Visibility condition. |
| `ui:hasRegion` | Object | `ui:Layout`/`ui:LayoutTemplate` → `ui:Region`/`ui:Panel` | Layout region. |
| `ui:hasBreakpoint` | Object | `ui:ResponsiveLayout` → `ui:Breakpoint` | Breakpoint. |
| `ui:hasSpacingRule` | Object | `ui:Layout`/`ui:LayoutTemplate` → `ui:SpacingRule` | Spacing rule. |

A layout template defines constraints, not only fixed pixels. Example requirements for a hybrid contact workspace: collection pane has a minimum usable width; detail pane takes remaining width; on narrow screens the collection becomes a navigation route; detail scrolls independently; selection state persists during navigation.

---

