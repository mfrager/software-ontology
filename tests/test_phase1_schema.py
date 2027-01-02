import unittest

from rdflib import URIRef

from se_design.ids import encode_ulid
from se_design.rdfjson import graph_to_json, json_to_graph
from se_design.schema import load_scheme, validate_value


def ulid(n: int) -> str:
    return encode_ulid(1_700_000_000_000, n.to_bytes(10, "big"))


def sample_payload() -> dict:
    return {
        "project": {"name": "Task Manager", "label": "Task Manager"},
        "requirementInputs": [
            {
                "id": ulid(1),
                "title": "Quick task entry",
                "text": "A user must be able to enter a task in one line.",
                "language": "en",
                "scope": {"kind": "project"},
                "status": "received",
            }
        ],
        "plans": [
            {
                "id": ulid(2),
                "title": "Delivery Plan",
                "summary": "Phased delivery.",
                "goal": "Deliver a usable task manager.",
                "status": "proposed",
                "scope": {"kind": "project"},
                "items": [
                    {
                        "id": ulid(3),
                        "kind": "phase",
                        "title": "Discovery",
                        "purpose": "Confirm the requirement baseline.",
                        "exitCriteria": ["Requirements are accepted."],
                        "children": [
                            {
                                "id": ulid(4),
                                "kind": "step",
                                "title": "Collect requirement inputs",
                                "children": [
                                    {
                                        "id": ulid(5),
                                        "kind": "step",
                                        "title": "Record statements",
                                    }
                                ],
                            }
                        ],
                    }
                ],
            }
        ],
        "planning": {
            "domains": [
                {
                    "id": ulid(6),
                    "name": "task-delivery",
                    "sourceFormat": "pddl",
                    "source": "planning/sources/domain.pddl",
                    "sourceDigest": "sha256:abc",
                    "types": [{"id": ulid(7), "name": "task", "symbol": "task"}],
                    "fluents": [
                        {"id": ulid(8), "name": "done", "fluentKind": "boolean"}
                    ],
                    "actions": [
                        {"id": ulid(9), "name": "start", "parameters": ["x"]}
                    ],
                    "tasks": [{"id": ulid(10), "name": "deliver", "symbol": "deliver"}],
                    "methods": [
                        {
                            "id": ulid(11),
                            "name": "default",
                            "task": "deliver",
                            "subtasks": ["deliver"],
                        }
                    ],
                }
            ],
            "problems": [
                {
                    "id": ulid(12),
                    "name": "task-delivery-instance",
                    "domain": ulid(6),
                    "objects": ["o1"],
                    "initial": ["done"],
                    "goals": ["done"],
                    "constraints": [],
                }
            ],
            "runs": [
                {
                    "id": ulid(13),
                    "problem": ulid(12),
                    "engine": "pyperplan",
                    "status": "solved",
                }
            ],
            "results": [
                {
                    "id": ulid(14),
                    "problem": ulid(12),
                    "run": ulid(13),
                    "resultKind": "sequential",
                    "status": "solved",
                    "metricValue": 1,
                    "actions": [
                        {
                            "id": ulid(15),
                            "action": ulid(9),
                            "parameters": ["x"],
                            "startTime": "0",
                        }
                    ],
                }
            ],
        },
        "design": {
            "summary": "Design system.",
            "constraints": ["Use the shared token set."],
            "layouts": [
                {
                    "id": ulid(16),
                    "name": "Main layout",
                    "layoutType": "grid",
                    "regions": ["main"],
                    "breakpoints": ["md"],
                    "status": "proposed",
                    "origin": "llm",
                    "confidence": 0.8,
                    "rationale": "Matches the dashboard need.",
                    "evidence": "Packet section 2.",
                }
            ],
            "themes": [
                {
                    "id": ulid(17),
                    "name": "Default theme",
                    "palette": "blue",
                    "typography": "sans",
                    "spacing": "4px",
                    "density": "compact",
                    "motion": "fast",
                    "tokenValues": ["primary=blue"],
                }
            ],
        },
        "platform": {
            "constraints": ["Must run on Linux."],
            "software": [
                {
                    "id": ulid(18),
                    "name": "Python",
                    "technologyType": "runtime",
                    "version": "3.14",
                    "role": "application runtime",
                    "status": "proposed",
                }
            ],
            "hardware": [
                {
                    "id": ulid(19),
                    "name": "Application server",
                    "hardwareType": "system",
                    "quantity": 1,
                    "specifications": "4 CPU, 16 GB RAM",
                    "status": "proposed",
                }
            ],
        },
    }


class Phase1SchemaTests(unittest.TestCase):
    def setUp(self):
        self.schema = load_scheme()

    def test_scheme_version_and_new_top_level_sections(self):
        self.assertEqual(self.schema.version, "1.2.0")
        keys = [child.key for child in self.schema.root.children]
        for key in ("requirementInputs", "plans", "planning", "design", "platform"):
            self.assertIn(key, keys)
        self.assertLess(keys.index("glossary"), keys.index("requirementInputs"))

    def test_recursive_plan_item_shapes_load(self):
        plans = self.schema.root.child_by_key("plans")
        self.assertIsNotNone(plans)
        plan_item = plans.item
        items = plan_item.child_by_key("items")
        node_item = items.item
        children = node_item.child_by_key("children")
        self.assertIs(children.item, node_item)
        self.assertEqual(node_item.child_by_key("kind").rdf_property, URIRef("https://schema.example.org/se/plan#nodeKind"))

    def test_nested_planning_arrays_load(self):
        planning = self.schema.root.child_by_key("planning")
        for key in ("domains", "problems", "runs", "results"):
            field = planning.child_by_key(key)
            self.assertEqual(field.kind, "array")
            self.assertIsNotNone(field.item)
        domains = planning.child_by_key("domains").item
        for key in ("types", "fluents", "actions", "tasks", "methods"):
            self.assertEqual(domains.child_by_key(key).kind, "array")

    def test_candidate_metadata_and_new_sections_validate(self):
        payload = sample_payload()
        validate_value(self.schema.root, payload, "project", require_required=True)

        requirements = self.schema.root.child_by_key("requirements").item
        for key in ("status", "origin", "confidence", "rationale", "evidence"):
            self.assertIsNotNone(requirements.child_by_key(key))
        elements = self.schema.root.child_by_key("elements").item
        for key in ("status", "origin", "confidence", "rationale", "evidence"):
            self.assertIsNotNone(elements.child_by_key(key))

    def test_new_sections_round_trip_through_rdf(self):
        payload = sample_payload()
        project_iri = URIRef("https://schema.example.org/projects/task-manager#project")
        base_iri = "https://schema.example.org/projects/task-manager#"
        graph = json_to_graph(payload, self.schema.root, project_iri, base_iri)
        round_tripped = graph_to_json(graph, self.schema.root, project_iri)
        validate_value(self.schema.root, round_tripped, "project", require_required=True)
        self.assertEqual(round_tripped["requirementInputs"], payload["requirementInputs"])
        self.assertEqual(round_tripped["plans"], payload["plans"])
        self.assertEqual(round_tripped["planning"], payload["planning"])
        self.assertEqual(round_tripped["design"], payload["design"])
        self.assertEqual(round_tripped["platform"], payload["platform"])


if __name__ == "__main__":
    unittest.main()
