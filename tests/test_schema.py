import unittest

from rdflib import URIRef, XSD

from se_design.cli import _schema_tree_text
from se_design.ids import IdError
from se_design.schema import (
    CORE,
    SchemaError,
    load_scheme,
    node_to_dict,
    validate_payload,
)

ID_1 = "01mb4pay0000014d2pf28aqkff"
ID_2 = "01mb4pb0xr0004asw9nf1xy092"
ID_3 = "01mb4pb3vg0007h6nwvvvh4d2n"
ID_4 = "01mb4pb4tr0008kaydy0426hb6"


class SchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = load_scheme()

    def base_payload(self):
        return {"project": {"name": "Test Project"}}

    def test_scheme_version_and_root(self):
        self.assertGreaterEqual(tuple(int(p) for p in self.schema.version.split(".")), (1, 1, 0))
        self.assertEqual(len(self.schema.root.children), 25)
        keys = [c.key for c in self.schema.root.children]
        for required in (
            "project",
            "modules",
            "elements",
            "bootstrap",
            "build",
            "requirementInputs",
            "plans",
            "planning",
            "design",
            "platform",
        ):
            self.assertIn(required, keys)

    def test_recursive_modules_and_elements_are_same_node(self):
        modules = self.schema.root.child_by_key("modules")
        elements = self.schema.root.child_by_key("elements")
        self.assertIsNotNone(modules)
        self.assertIsNotNone(elements)
        self.assertIs(modules.item, modules.item.child_by_key("submodules").item)
        self.assertIs(elements.item, elements.item.child_by_key("children").item)

    def test_tree_views_terminate_and_mark_recursion(self):
        tree = node_to_dict(self.schema.root)
        self.assertIn("children", tree)

        modules = self.schema.root.child_by_key("modules")
        module_dict = node_to_dict(modules)
        self.assertIn("item", module_dict)
        submodules = next(c for c in module_dict["item"]["children"] if c.get("key") == "submodules")
        self.assertTrue(submodules["item"].get("recursiveRef"))

        elements = self.schema.root.child_by_key("elements")
        element_dict = node_to_dict(elements)
        children = next(c for c in element_dict["item"]["children"] if c.get("key") == "children")
        self.assertTrue(children["item"].get("recursiveRef"))

        text = "\n".join(_schema_tree_text(self.schema.root))
        self.assertIn("recursive reference", text)

    def test_all_id_fields_map_to_core_id_string(self):
        for node in self.schema.nodes.values():
            if node.kind != "dictionary":
                continue
            id_node = node.child_by_key("id")
            if id_node is None:
                continue
            self.assertEqual(id_node.kind, "value", str(node.iri))
            self.assertEqual(id_node.rdf_property, CORE.id, str(node.iri))
            self.assertIn(id_node.datatype, (None, XSD.string), str(node.iri))
        self.assertEqual(CORE.id, URIRef("https://schema.example.org/se/core#id"))

    def test_valid_payload_passes(self):
        payload = self.base_payload()
        validate_payload(self.schema.root, payload)

        payload["requirements"] = [{"id": ID_1, "title": "Create tasks"}]
        payload["modules"] = [
            {
                "id": ID_2,
                "name": "Billing",
                "dependsOn": [ID_3],
                "submodules": [{"id": ID_3, "name": "Invoicing"}],
            }
        ]
        payload["elements"] = [
            {
                "id": ID_3,
                "name": "Root element",
                "children": [{"id": ID_4, "name": "Child element", "children": []}],
            }
        ]
        validate_payload(self.schema.root, payload)

    def test_invalid_readable_id_fails_with_path(self):
        payload = self.base_payload()
        payload["requirements"] = [{"id": "FR-01", "title": "Create tasks"}]
        with self.assertRaises(IdError) as ctx:
            validate_payload(self.schema.root, payload)
        message = str(ctx.exception)
        self.assertIn("project.requirements[0].id", message)
        self.assertIn("'FR-01'", message)

    def test_invalid_uppercase_and_nested_ids_fail(self):
        payload = self.base_payload()
        payload["requirements"] = [{"id": ID_1.upper(), "title": "Upper"}]
        with self.assertRaises(IdError):
            validate_payload(self.schema.root, payload)

        payload = self.base_payload()
        payload["elements"] = [
            {
                "id": ID_3,
                "name": "Root",
                "children": [{"id": "E-1-1", "name": "Child"}],
            }
        ]
        with self.assertRaises(IdError) as ctx:
            validate_payload(self.schema.root, payload)
        self.assertIn("project.elements[0].children[0].id", str(ctx.exception))

    def test_unknown_field_wrong_types_null_and_missing_required(self):
        with self.assertRaises(SchemaError):
            validate_payload(self.schema.root, {"project": {}})

        payload = {"project": {"name": 5}}
        with self.assertRaises(SchemaError) as ctx:
            validate_payload(self.schema.root, payload)
        self.assertIn("expected a string", str(ctx.exception))

        payload = self.base_payload()
        payload["unknown"] = True
        with self.assertRaises(SchemaError) as ctx:
            validate_payload(self.schema.root, payload)
        self.assertIn("unknown field", str(ctx.exception))

        payload = self.base_payload()
        payload["requirements"] = "not an array"
        with self.assertRaises(SchemaError):
            validate_payload(self.schema.root, payload)

        payload = self.base_payload()
        payload["requirements"] = [{"id": None, "title": "Null id"}]
        with self.assertRaises(SchemaError):
            validate_payload(self.schema.root, payload)

    def test_invalid_duration_and_duplicate_identities(self):
        payload = self.base_payload()
        payload["data"] = {"stores": [{"name": "DB", "retention": "30 days"}]}
        with self.assertRaises(SchemaError) as ctx:
            validate_payload(self.schema.root, payload)
        self.assertIn("ISO 8601 duration", str(ctx.exception))

        payload = self.base_payload()
        payload["requirements"] = [
            {"id": ID_1, "title": "One"},
            {"id": ID_1, "title": "Two"},
        ]
        with self.assertRaises(SchemaError) as ctx:
            validate_payload(self.schema.root, payload)
        self.assertIn("duplicate id", str(ctx.exception))

        payload = self.base_payload()
        payload["data"] = {
            "entities": [{"name": "Same"}, {"name": "Same"}]
        }
        with self.assertRaises(SchemaError) as ctx:
            validate_payload(self.schema.root, payload)
        self.assertIn("duplicate name", str(ctx.exception))

    def test_missing_id_is_allowed_at_validation_stage(self):
        # Phase 2 adds ingress generation for resources that omit an id.
        payload = self.base_payload()
        payload["requirements"] = [{"title": "No id yet"}]
        validate_payload(self.schema.root, payload)


if __name__ == "__main__":
    unittest.main()
