"""Independent spec-derived contract tests for canonical plan Markdown.

Expected trees, rendered text, and error locations are written by hand from the
grammar. They do not come from the parser or from generator output.
"""

import unittest

from se_design.planning.markdown import (
    PlanMarkdownError,
    decode_plan_markdown,
    render_plan_markdown,
)

CHARS = "0123456789abcdefghjkmnpqrstvwxyz"


def ulid(value: int) -> str:
    text = ""
    number = value
    for _ in range(26):
        text = CHARS[number % 32] + text
        number //= 32
    return text


PLAN_ID = ulid(300)
PHASE_ID = ulid(301)
SECTION_ID = ulid(302)
STEP_ID = ulid(303)

EXPECTED_MARKDOWN = f"""# Contract Plan

- **Summary:** Short summary.
- **Goal:** Ship the contract.
- **Status:** proposed

Plan note.

## Phase: Discovery
<!-- plan-node: {PHASE_ID} -->

- **Purpose:** Confirm the scope.

### Section: Requirements
<!-- plan-node: {SECTION_ID} -->

#### Step: Collect inputs
<!-- plan-node: {STEP_ID} -->

- **Description:** Capture statements.
- **Owner:** Product lead
- **Exit criteria:** Inputs stored.
- **Depends on:** {PHASE_ID}

Keep notes.
"""

EXPECTED_PLAN = {
    "id": PLAN_ID,
    "title": "Contract Plan",
    "summary": "Short summary.",
    "goal": "Ship the contract.",
    "status": "proposed",
    "note": "Plan note.",
    "scope": {"kind": "project"},
    "items": [
        {
            "id": PHASE_ID,
            "kind": "phase",
            "title": "Discovery",
            "purpose": "Confirm the scope.",
            "children": [
                {
                    "id": SECTION_ID,
                    "kind": "section",
                    "title": "Requirements",
                    "children": [
                        {
                            "id": STEP_ID,
                            "kind": "step",
                            "title": "Collect inputs",
                            "description": "Capture statements.",
                            "owner": "Product lead",
                            "dependsOn": [PHASE_ID],
                            "exitCriteria": ["Inputs stored."],
                            "note": "Keep notes.",
                        }
                    ],
                }
            ],
        }
    ],
}

PLAN_INPUT = {
    "id": PLAN_ID,
    "title": "Contract Plan",
    "summary": "Short summary.",
    "goal": "Ship the contract.",
    "status": "proposed",
    "note": "Plan note.",
    "items": EXPECTED_PLAN["items"],
}


class PlanContractOracleTests(unittest.TestCase):
    def test_render_matches_hand_written_grammar_output(self):
        self.assertEqual(render_plan_markdown(PLAN_INPUT), EXPECTED_MARKDOWN)

    def test_decode_matches_hand_written_plan_tree(self):
        report = decode_plan_markdown(EXPECTED_MARKDOWN, plan_id=PLAN_ID)
        self.assertEqual(report["plan"], EXPECTED_PLAN)
        self.assertEqual(report["warnings"], [])

    def test_hand_written_markdown_without_ids_keeps_structure_and_order(self):
        text = (
            "# Another Plan\r\n\r\n"
            "## Phase: Build\r\n\r\n"
            "### Section: Core\r\n\r\n"
            "#### Step: Write code\r\n\r\n"
            "#### Milestone: Code done\r\n\r\n"
            "## Phase: Ship\r\n"
        )
        report = decode_plan_markdown(text)
        plan = report["plan"]
        self.assertEqual(plan["title"], "Another Plan")
        self.assertEqual(
            [(node["kind"], node["title"]) for node in plan["items"]],
            [("phase", "Build"), ("phase", "Ship")],
        )
        core = plan["items"][0]["children"][0]
        self.assertEqual((core["kind"], core["title"]), ("section", "Core"))
        self.assertEqual(
            [(node["kind"], node["title"]) for node in core["children"]],
            [("step", "Write code"), ("milestone", "Code done")],
        )
        self.assertEqual(report["warnings"], [])

    def test_error_messages_and_positions_match_grammar_contract(self):
        cases = [
            ("# Title\n## Discovery\n", "plan node heading must use", 2, 3),
            ("# Title\n# Title Two\n## Phase: P\n", "exactly one H1", 2, 1),
            ("## Phase: P\n", "must start with one H1", 1, 1),
            ("# Title\n", "at least one plan node", 1, 1),
            ("# Title\n## Phase: \n", "plan node title is empty", 2, 4),
            ("# Title\n### Step: Early\n", "needs at least 4", 2, 4),
            (
                "# Title\n#### Milestone: M\n##### Step: S\n",
                "cannot appear under a milestone",
                3,
                6,
            ),
            (
                "# Title\n## Phase: P\n<!-- plan-node: bad -->\n",
                "not a lowercase ULID",
                3,
                1,
            ),
        ]
        for text, message, line, column in cases:
            with self.subTest(text=text):
                with self.assertRaises(PlanMarkdownError) as caught:
                    decode_plan_markdown(text)
                self.assertIn(message, caught.exception.message)
                self.assertEqual(caught.exception.line, line)
                self.assertEqual(caught.exception.column, column)

    def test_single_character_mutation_changes_or_breaks_result(self):
        # Changing a field label must move the value into note text, not a field.
        mutated = EXPECTED_MARKDOWN.replace(
            "- **Owner:** Product lead", "- **Mystery:** Product lead"
        )
        report = decode_plan_markdown(mutated, plan_id=PLAN_ID)
        step = report["plan"]["items"][0]["children"][0]["children"][0]
        self.assertNotIn("owner", step)
        self.assertIn("- **Mystery:** Product lead", step["note"])

        # Removing one '#' breaks the step nesting level.
        broken = EXPECTED_MARKDOWN.replace("#### Step: Collect inputs", "### Step: Collect inputs")
        with self.assertRaises(PlanMarkdownError) as caught:
            decode_plan_markdown(broken, plan_id=PLAN_ID)
        self.assertIn("needs at least 4", caught.exception.message)


if __name__ == "__main__":
    unittest.main()
