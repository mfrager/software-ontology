# Complex Edge Plan

Plan intro paragraph.

- **Summary:** First summary.
- **Summary:** Final summary.
- **Goal:** Exercise edge cases.
- **Status:** predicted
- **Unknown plan field:** ignored into note

## Phase: Build <!-- plan-node: 01m00000000000000000000020 -->

- **Purpose:** Build with edge cases.

### Section: Step Prep
<!-- plan-node: 01m00000000000000000000021 -->

#### Step: Gather input
<!-- plan-node: 01m00000000000000000000022 -->

- **Description:** First description.
- **Description:** Final description.
- **Owner:** team/core
- **Depends on:** None
- **Addresses:** requirements
- **Addresses:** requirements, design
- **Produces:** input.md
- **Entry criteria:** Start one.
- **Entry criteria:** Start two.
- **Exit criteria:** Done one.
- **Acceptance:** Done two.
- **Maps to:** https://schema.example.org/se/requirement#Requirement,https://schema.example.org/se/core#Concept
- **Mystery field:** ignored as note

Paragraph after fields.

##### Step: Nested step
<!-- plan-node: 01m00000000000000000000023 -->

- **Description:** Runs after parent.
- **Depends on:** Gather input, 01m00000000000000000000022, External vendor review
- **Depends on:** 01m00000000000000000000021
- **Addresses:** None
- **Acceptance criteria:** Nested accepts.

```text
## Phase: Fake heading in fence
- **Description:** Not a real field
```

##### Milestone: Nested milestone
<!-- plan-node: 01m00000000000000000000024 -->

- **Depends on:** Nested step

### Section: Verify
<!-- plan-node: 01m00000000000000000000025 -->

#### Step: Hold point
<!-- plan-node: 01m00000000000000000000026 -->

- **Description:** Check the result before release.
- **Exit criteria:** Result is checked.
