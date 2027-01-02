import tempfile
import unittest
from pathlib import Path

from rdflib import Namespace, RDF, URIRef

from se_design.digest import canonical_json, content_iri
from se_design.llm.provenance import (
    GRAPH_IRIS,
    GRAPH_NAMES,
    LLM,
    PROV,
    ProvenanceError,
    ProvenanceStore,
    message_array_iri,
    message_iri,
    validate_provenance,
)


class ProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = ProvenanceStore()

    def test_equal_messages_reuse_nodes_and_changed_fields_create_new_nodes(self):
        first = self.store.ensure_message("system", text="You propose requirements.")
        second = self.store.ensure_message("system", text="You propose requirements.")
        self.assertEqual(first, second)
        changed_text = self.store.ensure_message("system", text="Different.")
        changed_role = self.store.ensure_message("user", text="You propose requirements.")
        self.assertNotEqual(first, changed_text)
        self.assertNotEqual(first, changed_role)
        self.assertEqual(
            str(first),
            message_iri("system", text="You propose requirements."),
        )
        self.assertIn("urn:se-design:llm:message:", str(first))

    def test_message_array_prefix_sharing_and_fork(self):
        system = self.store.ensure_message("system", text="sys")
        user = self.store.ensure_message("user", text="hello")
        tool = self.store.ensure_message("tool", text="result", tool_name="lookup")
        alt = self.store.ensure_message("tool", text="other", tool_name="lookup")
        root = self.store.ensure_message_array([system, user])
        child = self.store.ensure_message_array([system, user, tool])
        fork = self.store.ensure_message_array([system, user, alt])
        self.assertEqual(root, self.store.ensure_message_array([system, user]))
        self.assertEqual(self.store.flatten_message_array(root), [system, user])
        self.assertEqual(self.store.flatten_message_array(child), [system, user, tool])
        self.assertEqual(self.store.flatten_message_array(fork), [system, user, alt])
        prompts = self.store.graph("prompts")
        self.assertEqual(list(prompts.objects(child, LLM.parentArray)), [root])
        self.assertEqual(list(prompts.objects(fork, LLM.parentArray)), [root])
        self.assertNotEqual(child, fork)
        self.assertEqual(len(list(prompts.subjects(RDF.type, LLM.MessageArray))), 3)
        self.assertEqual(len(list(prompts.subjects(RDF.type, LLM.Message))), 4)
        self.store.validate()

    def test_serialization_writes_equal_resources_once_and_uses_named_graphs(self):
        first = self.store.ensure_message("user", text="repeat me")
        self.store.ensure_message("user", text="repeat me")
        array = self.store.ensure_message_array([first])
        self.store.ensure_text_output(
            "out",
            "text/markdown",
            URIRef("urn:test:run"),
            URIRef("urn:test:prompt"),
        )
        path = Path(self.tmp.name) / "provenance.ttl"
        self.store.save(path)
        text = path.read_text(encoding="utf-8")
        for name in GRAPH_NAMES:
            self.assertIn(f"<{GRAPH_IRIS[name]}>", text)
        self.assertEqual(text.count(f"<{first}> <{RDF.type}> <{LLM.Message}>"), 1)
        reloaded = ProvenanceStore.load(path)
        self.assertEqual(reloaded.flatten_message_array(array), [first])
        prompt_array = reloaded.graph("prompts")
        self.assertEqual(len(list(prompt_array.subjects(RDF.type, LLM.Message))), 1)
        self.assertEqual(len(list(prompt_array.subjects(RDF.type, LLM.MessageArray))), 1)
        expected = content_iri(
            "message",
            {"role": "user", "text": "repeat me"},
        )
        self.assertEqual(str(first), expected)

    def test_validation_rejects_cycles_bad_counts_and_changed_order(self):
        one = self.store.ensure_message("user", text="one")
        two = self.store.ensure_message("user", text="two")
        array = self.store.ensure_message_array([one, two])
        prompts = self.store.graph("prompts")

        # Bad count.
        prompts.remove((array, LLM.messageCount, None))
        prompts.add((array, LLM.messageCount, __import__("rdflib").Literal(1)))
        with self.assertRaises(ProvenanceError):
            validate_provenance(self.store)

        # Restore valid root array, then make a cycle via parentArray.
        self.store = ProvenanceStore()
        one = self.store.ensure_message("user", text="one")
        two = self.store.ensure_message("user", text="two")
        array = self.store.ensure_message_array([one, two])
        prompts = self.store.graph("prompts")
        fake_child = URIRef("urn:se-design:llm:array:" + "0" * 64)
        prompts.add((fake_child, RDF.type, LLM.MessageArray))
        prompts.add((fake_child, LLM.parentArray, array))
        prompts.add((fake_child, LLM.messageCount, __import__("rdflib").Literal(2)))
        prompts.add((array, LLM.parentArray, fake_child))
        with self.assertRaises(ProvenanceError):
            validate_provenance(self.store)

    def test_validation_rejects_reordered_list(self):
        one = self.store.ensure_message("user", text="one")
        two = self.store.ensure_message("user", text="two")
        array = self.store.ensure_message_array([one, two])
        prompts = self.store.graph("prompts")
        # Swap rdf:first values in the root list while keeping the old array IRI.
        head = next(prompts.objects(array, LLM.baseMessages))
        first_cell = head
        second_cell = next(prompts.objects(first_cell, RDF.rest))
        prompts.remove((first_cell, RDF.first, one))
        prompts.remove((second_cell, RDF.first, two))
        prompts.add((first_cell, RDF.first, two))
        prompts.add((second_cell, RDF.first, one))
        with self.assertRaises(ProvenanceError):
            validate_provenance(self.store)

    def test_array_iri_covers_parent_and_appended_messages(self):
        iri, payload, _ = message_array_iri("urn:parent", ["urn:a", "urn:b"])
        self.assertEqual(
            iri,
            content_iri("array", {"parentArray": "urn:parent", "appendedMessages": ["urn:a", "urn:b"]}),
        )
        self.assertEqual(payload["parentArray"], "urn:parent")


if __name__ == "__main__":
    unittest.main()
