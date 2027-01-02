# Nested Delivery Plan

- **Summary:** More than one phase with nested sections and steps.
- **Goal:** Deliver the nested feature safely.
- **Status:** proposed

## Phase: Alpha
<!-- plan-node: 01m00000000000000000000010 -->

- **Purpose:** Discover and build the feature.

Introductory note for the alpha phase.

### Section: Discovery
<!-- plan-node: 01m00000000000000000000011 -->

#### Step: Interview users
<!-- plan-node: 01m00000000000000000000012 -->

- **Description:** Talk to five users.
- **Owner:** team/design
- **Depends on:** 01m00000000000000000000011
- **Addresses:** requirements, design/elements
- **Produces:** user-notes.md, interview-log.md
- **Entry criteria:** Interview guide is ready.
- **Acceptance:** Findings are reviewed.
- **Maps to:** https://schema.example.org/se/requirement#Requirement
- **Note:** Keep quotes short.
- **Risk:** Scheduling may slip.

Notes after the field list stay in the step note.

```text
sample code fence
line two
```

#### Milestone: Discovery signed off
<!-- plan-node: 01m00000000000000000000013 -->

- **Depends on:** 01m00000000000000000000012
- **Exit criteria:** Stakeholders approve the findings.

### Section: Build
<!-- plan-node: 01m00000000000000000000014 -->

#### Step: Implement feature
<!-- plan-node: 01m00000000000000000000015 -->

- **Description:** Build the core behavior.
- **Depends on:** 01m00000000000000000000012, 01m00000000000000000000013
- **Produces:** feature-module

#### Step: Verify feature
<!-- plan-node: 01m00000000000000000000016 -->

- **Description:** Run checks and review results.
- **Depends on:** 01m00000000000000000000015
- **Acceptance:** All checks pass.

## Phase: Beta
<!-- plan-node: 01m00000000000000000000017 -->

#### Step: Release feature
<!-- plan-node: 01m00000000000000000000018 -->

- **Description:** Publish the feature.
- **Depends on:** 01m00000000000000000000016
