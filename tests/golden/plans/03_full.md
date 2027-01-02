# Full Delivery Plan

- **Summary:** Full plan with plan links, deep nesting, and notes.
- **Goal:** Deliver the complete service.
- **Status:** active
- **Realizes:** 01m00000000000000000000100
- **Result:** 01m00000000000000000000101

Plan-level note before the first phase.

```text
plan note fence
```

## Phase: Foundation
<!-- plan-node: 01m00000000000000000000110 -->

- **Purpose:** Establish the base.
- **Owner:** program/lead

### Section: Research
<!-- plan-node: 01m00000000000000000000111 -->

#### Step: Gather constraints
<!-- plan-node: 01m00000000000000000000112 -->

- **Description:** Collect limits and rules.
- **Owner:** analyst
- **Addresses:** requirements
- **Produces:** constraints.md
- **Entry criteria:** Kickoff complete.
- **Exit criteria:** Constraints are logged.
- **Acceptance:** Leads agree on the constraints.
- **Note:** First note line.

Second note paragraph.

#### Step: Review constraints
<!-- plan-node: 01m00000000000000000000115 -->

- **Description:** Confirm the constraints with all groups.
- **Depends on:** 01m00000000000000000000112
- **Maps to:** https://schema.example.org/se/core#Concept

##### Step: Record decisions
<!-- plan-node: 01m00000000000000000000116 -->

- **Description:** Write decisions for later handoff.
- **Depends on:** 01m00000000000000000000115

### Section: Architecture
<!-- plan-node: 01m00000000000000000000113 -->

#### Milestone: Architecture approved
<!-- plan-node: 01m00000000000000000000114 -->

- **Exit criteria:** Review board signs off.

#### Section: Interface Design
<!-- plan-node: 01m00000000000000000000117 -->

##### Step: Draft API
<!-- plan-node: 01m00000000000000000000118 -->

- **Description:** Define request and response shapes.
- **Depends on:** 01m00000000000000000000115
- **Produces:** api-contract.md

## Phase: Delivery
<!-- plan-node: 01m00000000000000000000120 -->

### Section: Release
<!-- plan-node: 01m00000000000000000000121 -->

#### Step: Deploy service
<!-- plan-node: 01m00000000000000000000122 -->

- **Description:** Deploy the service to production.
- **Depends on:** 01m00000000000000000000114, 01m00000000000000000000118
- **Entry criteria:** Architecture is approved.
- **Exit criteria:** Service is live.
- **Acceptance:** Smoke checks pass.

```bash
deploy --check
```
