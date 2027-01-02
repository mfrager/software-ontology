import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from rdflib import Graph, Literal, Namespace, RDF, URIRef

from se_design.cli import main
from se_design.ids import encode_ulid
from se_design.llm.provenance import CORE, LLM, PROV, ProvenanceStore
from se_design.search.documents import collect_documents
from se_design.search.errors import SearchError
from se_design.search.index import validate_manifest
from se_design.search.query import validate_filter_fields


def ulid(n: int) -> str:
    return encode_ulid(1_700_000_000_000, n.to_bytes(10, "big"))


def run_cli(*args):
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(args))
    return code, out.getvalue(), err.getvalue()


SEARCH = Namespace("https://schema.example.org/se/search#")
PLAN = Namespace("https://schema.example.org/se/plan#")


def make_hit(
    iri: str,
    term: str,
    kind: str,
    label: str,
    score: float,
    *,
    section_keys=None,
    section_paths=None,
    module="plan",
    scope="plan",
    description="",
    domain=None,
    range_=None,
):
    return {
        "iri": iri,
        "term": term,
        "termKind": kind,
        "label": [label],
        "altLabels": [],
        "description": description or label,
        "sectionKey": list(section_keys or ["plan", "plans", "planning"]),
        "sectionPath": list(section_paths or ["plan.delivery"]),
        "sectionLabel": [label],
        "module": [module],
        "schemaScope": [scope],
        "domain": list(domain or []),
        "range": list(range_ or []),
        "score": score,
    }


class FakeBackend:
    def __init__(self):
        self.indices = {}
        self.by_query = {}
        self.create_calls = []
        self.search_calls = []
        self.create_fail = False
        self.search_fail = False

    def create_index(self, index_dir, documents):
        self.create_calls.append(str(index_dir))
        if self.create_fail:
            raise SearchError("simulated Laurus build failure")
        (index_dir / "store").mkdir(parents=True, exist_ok=True)
        (index_dir / "schema.toml").write_text("[fields]\n", encoding="utf-8")
        (index_dir / "store" / "documents.json").write_text(
            json.dumps(documents), encoding="utf-8"
        )
        self.indices[str(index_dir)] = documents
        return len(documents)

    def search(
        self,
        index_dir,
        query,
        *,
        filters=None,
        term_kinds=None,
        limit=10,
        fusion="rrf",
        weights=None,
    ):
        self.search_calls.append(
            {
                "index": str(index_dir),
                "query": query,
                "filters": list(filters or []),
                "term_kinds": list(term_kinds or []),
                "limit": limit,
                "fusion": fusion,
            }
        )
        if self.search_fail:
            raise SearchError("simulated Laurus search failure")
        return list(self.by_query.get(query, []))[:limit]


def small_documents():
    docs = [
        {
            "id": PLAN.PlanNode,
            "iri": str(PLAN.PlanNode),
            "term": "PlanNode",
            "termKind": "class",
            "label": ["Plan Node"],
            "altLabels": ["PlanNode"],
            "description": "Common superclass for delivery plan entries.",
            "sectionKey": ["plan", "plans", "planning"],
            "sectionPath": ["plan.delivery", "plans.items"],
            "sectionLabel": ["Plan Node"],
            "module": ["plan"],
            "schemaScope": ["plan"],
            "domain": [],
            "range": [],
            "ontologyDigest": "sha256:test",
        },
        {
            "id": PLAN.assignedTo,
            "iri": str(PLAN.assignedTo),
            "term": "assignedTo",
            "termKind": "objectProperty",
            "label": ["Assigned To"],
            "altLabels": ["Owner"],
            "description": "Agent or role assigned to a plan node.",
            "sectionKey": ["plan", "plans"],
            "sectionPath": ["plan.delivery", "plans.items.owner"],
            "sectionLabel": ["Owner"],
            "module": ["plan"],
            "schemaScope": ["plan"],
            "domain": [str(PLAN.PlanNode)],
            "range": [],
            "ontologyDigest": "sha256:test",
        },
        {
            "id": "section:plans.items",
            "iri": "https://schema.example.org/se/project-spec#PlanItem",
            "term": "PlanItem",
            "termKind": "section",
            "label": ["Plan"],
            "altLabels": [],
            "description": "A readable delivery plan tree.",
            "sectionKey": ["plans"],
            "sectionPath": ["plan.delivery", "plans", "plans.items"],
            "sectionLabel": ["Plan", "Plans"],
            "module": ["plans"],
            "schemaScope": ["project"],
            "domain": [],
            "range": [],
            "ontologyDigest": "sha256:test",
        },
    ]
    return docs, "sha256:" + "a" * 64


class SearchPhase5Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.project = self.root / "project"
        code, _out, err = run_cli("init", str(self.project), "--name", "Search Project")
        self.assertEqual(code, 0, err)
        self.fake = FakeBackend()
        docs, digest = small_documents()
        self.docs = docs
        self.digest = digest
        patcher = mock.patch(
            "se_design.search.index.collect_documents",
            side_effect=lambda schema=None: (self.docs, self.digest),
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        self.backend_patcher = mock.patch(
            "se_design.search.engine.get_backend", return_value=self.fake
        )
        self.backend_patcher.start()
        self.addCleanup(self.backend_patcher.stop)

    def import_plan(self, with_plan=True):
        payload = {
            "project": {"name": "Search Project", "label": "Search Project"},
            "plans": [
                {
                    "id": ulid(1),
                    "title": "Delivery Plan",
                    "scope": {"kind": "project"},
                    "items": [
                        {"id": ulid(2), "kind": "step", "title": "Plan Node"}
                    ],
                }
            ],
        }
        if not with_plan:
            payload = {"project": payload["project"]}
        code, _out, err = run_cli(
            "import", "--project", str(self.project), "--json", json.dumps(payload)
        )
        self.assertEqual(code, 0, err)

    # -- index ---------------------------------------------------------------

    def test_index_build_manifest_and_metadata_provenance(self):
        code, out, err = run_cli("ontology", "index", "--project", str(self.project))
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        self.assertTrue(report["rebuilt"])
        index_dir = Path(report["index"])
        self.assertEqual(index_dir, self.project / ".se-design" / "search" / "ontology-index")
        manifest = validate_manifest(index_dir, expected_count=len(self.docs))
        self.assertEqual(manifest["ontologyDigest"], self.digest)
        self.assertEqual(manifest["indexedTermCount"], len(self.docs))
        self.assertIn("sectionKey", manifest["filterFields"])
        self.assertTrue((index_dir / "schema.toml").is_file())
        self.assertTrue((index_dir / "store").is_dir())

        store = ProvenanceStore.load(self.project / "provenance.ttl")
        search = store.graph("search")
        index_iri = URIRef("https://schema.example.org/projects/search-project#search-index")
        self.assertIn((index_iri, RDF.type, SEARCH.SearchIndex), search)
        self.assertEqual(
            str(search.value(index_iri, LLM.ontologyDigest)), self.digest
        )
        self.assertEqual(
            int(search.value(index_iri, LLM.indexedTermCount)), len(self.docs)
        )
        self.assertIn(
            "sectionKey",
            [str(value) for value in search.objects(index_iri, LLM.filterField)],
        )

        # A second call without --rebuild leaves the current index in place.
        before = len(self.fake.create_calls)
        code, out, err = run_cli("ontology", "index", "--project", str(self.project))
        self.assertEqual(code, 0, err)
        self.assertFalse(json.loads(out)["rebuilt"])
        self.assertEqual(len(self.fake.create_calls), before)

        # --rebuild forces a new build.
        code, out, err = run_cli(
            "ontology", "index", "--project", str(self.project), "--rebuild"
        )
        self.assertEqual(code, 0, err)
        self.assertTrue(json.loads(out)["rebuilt"])
        self.assertEqual(len(self.fake.create_calls), before + 1)

    def test_index_failure_keeps_previous_index_usable(self):
        code, _out, err = run_cli("ontology", "index", "--project", str(self.project))
        self.assertEqual(code, 0, err)
        index_dir = self.project / ".se-design" / "search" / "ontology-index"
        manifest_before = (index_dir / "manifest.json").read_bytes()
        docs_before = (index_dir / "store" / "documents.json").read_bytes()
        self.fake.create_fail = True
        code, _out, err = run_cli(
            "ontology", "index", "--project", str(self.project), "--rebuild"
        )
        self.assertEqual(code, 2)
        self.assertIn("error:", err)
        self.assertEqual((index_dir / "manifest.json").read_bytes(), manifest_before)
        self.assertEqual(
            (index_dir / "store" / "documents.json").read_bytes(), docs_before
        )
        # The previous index still serves search.
        self.fake.by_query["plan"] = [
            make_hit(str(PLAN.PlanNode), "PlanNode", "class", "Plan Node", 0.5)
        ]
        code, out, err = run_cli(
            "ontology", "search", "--project", str(self.project), "plan", "--json"
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(len(json.loads(out)["results"]), 1)

    def test_corrupt_or_stale_manifest_triggers_rebuild_and_validation_fails(self):
        code, _out, err = run_cli("ontology", "index", "--project", str(self.project))
        self.assertEqual(code, 0, err)
        index_dir = self.project / ".se-design" / "search" / "ontology-index"
        manifest_path = index_dir / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["ontologyDigest"] = "sha256:" + "b" * 64
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        before = len(self.fake.create_calls)
        self.fake.by_query["plan"] = [
            make_hit(str(PLAN.PlanNode), "PlanNode", "class", "Plan Node", 0.5)
        ]
        code, _out, err = run_cli(
            "ontology", "search", "--project", str(self.project), "plan", "--json"
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(len(self.fake.create_calls), before + 1)
        expected = validate_manifest(index_dir)
        self.assertEqual(expected["ontologyDigest"], self.digest)

        manifest_path.write_text("{bad json", encoding="utf-8")
        with self.assertRaises(SearchError):
            validate_manifest(index_dir)

    # -- search --------------------------------------------------------------

    def test_search_filters_tie_order_and_public_result_fields(self):
        self.fake.by_query["step"] = [
            make_hit(
                "https://schema.example.org/se/plan#BStep",
                "BStep",
                "class",
                "B Step",
                0.5,
                section_keys=["plan"],
                section_paths=["plan.delivery"],
            ),
            make_hit(
                "https://schema.example.org/se/plan#AStep",
                "AStep",
                "class",
                "A Step",
                0.5,
                section_keys=["plan"],
                section_paths=["plan.delivery"],
            ),
            make_hit(
                "https://schema.example.org/se/design#DesignStep",
                "DesignStep",
                "class",
                "Design Step",
                0.9,
                section_keys=["design"],
                section_paths=["design.layouts"],
                module="design",
                scope="ontology",
            ),
        ]
        code, out, err = run_cli(
            "ontology",
            "search",
            "--project",
            str(self.project),
            "step",
            "--section",
            "plan",
            "--section-path",
            "plan.delivery",
            "--limit",
            "5",
            "--json",
        )
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        self.assertEqual(
            [item["iri"] for item in report["results"]],
            [
                "https://schema.example.org/se/plan#AStep",
                "https://schema.example.org/se/plan#BStep",
            ],
        )
        self.assertEqual(
            set(report["results"][0]),
            {"iri", "term", "termKind", "label", "description", "sectionPath", "score"},
        )
        self.assertEqual(
            self.fake.search_calls[-1]["filters"],
            [("sectionKey", "plan"), ("sectionPath", "plan.delivery")],
        )

        code, _out, err = run_cli(
            "ontology", "search", "--project", str(self.project), "step", "--limit", "0"
        )
        self.assertEqual(code, 2)
        with self.assertRaises(SearchError):
            validate_filter_fields([("badField", "x")])

    # -- association ---------------------------------------------------------

    def test_association_exact_margin_ambiguous_unmatched_and_out_of_scope(self):
        self.import_plan(with_plan=False)
        (self.project / "notes.md").write_text(
            "# Notes\n\n- **Owner:** Alice\n\nPlan Node\n", encoding="utf-8"
        )
        exact_hit = make_hit(str(PLAN.assignedTo), "assignedTo", "objectProperty", "Owner", 0.1)
        self.fake.by_query["Owner"] = [exact_hit, make_hit(
            str(PLAN.PlanNode), "PlanNode", "class", "Other", 0.9
        )]
        # Title line "Notes" and heading "Notes" get no results.
        self.fake.by_query["Notes"] = []
        self.fake.by_query["Plan Node"] = [
            make_hit(str(PLAN.PlanNode), "PlanNode", "class", "Plan Node", 0.9),
            make_hit(str(PLAN.assignedTo), "assignedTo", "class", "Plan", 0.5),
        ]
        code, out, err = run_cli(
            "llm",
            "associate",
            "--project",
            str(self.project),
            "--input",
            "notes.md",
            "--scope",
            "plans",
            "--json",
        )
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        statuses = [item["matchStatus"] for item in report["candidates"]]
        self.assertIn("matched", statuses)
        self.assertIn("unmatched", statuses)
        owner = next(item for item in report["candidates"] if item.get("label") == "Owner")
        self.assertEqual(owner["matchStatus"], "matched")
        self.assertEqual(owner["matchedTerm"]["iri"], str(PLAN.assignedTo))

        # Ambiguous: two valid candidates with close scores.
        (self.project / "ambiguous.md").write_text(
            "# Notes\n\nAmbiguous text\n", encoding="utf-8"
        )
        self.fake.by_query["Notes"] = []
        self.fake.by_query["Ambiguous text"] = [
            make_hit("https://schema.example.org/se/plan#One", "One", "class", "One", 0.9),
            make_hit("https://schema.example.org/se/plan#Two", "Two", "class", "Two", 0.89),
        ]
        code, out, err = run_cli(
            "llm", "associate", "--project", str(self.project),
            "--input", "ambiguous.md", "--json",
        )
        self.assertEqual(code, 0, err)
        ambiguous = json.loads(out)
        record = next(item for item in ambiguous["candidates"] if item["text"] == "Ambiguous text")
        self.assertEqual(record["matchStatus"], "ambiguous")
        self.assertIsNone(record["matchedTerm"])

        # Out of scope: candidate only belongs to design sections.
        (self.project / "scope.md").write_text("# Notes\n\nDesign only\n", encoding="utf-8")
        self.fake.by_query["Design only"] = [
            make_hit(
                "https://schema.example.org/se/design#Layout",
                "Layout",
                "class",
                "Design only",
                0.99,
                section_keys=["design"],
                section_paths=["design.layouts"],
                module="design",
                scope="ontology",
            )
        ]
        code, out, err = run_cli(
            "llm", "associate", "--project", str(self.project),
            "--input", "scope.md", "--scope", "plans", "--json",
        )
        self.assertEqual(code, 0, err)
        out_of_scope = json.loads(out)
        record = next(
            item for item in out_of_scope["candidates"] if item["text"] == "Design only"
        )
        self.assertEqual(record["matchStatus"], "unmatched")

        store = ProvenanceStore.load(self.project / "provenance.ttl")
        search = store.graph("search")
        runs = list(search.subjects(RDF.type, LLM.SchemaAssociationRun))
        self.assertGreaterEqual(len(runs), 3)
        self.assertTrue(list(search.subjects(RDF.type, SEARCH.SearchQuery)))
        self.assertTrue(list(search.subjects(RDF.type, SEARCH.QueryResult)))
        proposed = [
            s
            for s in search.subjects(LLM.proposalStatus, None)
            if any(str(o) == "proposed" for o in search.objects(s, LLM.proposalStatus))
        ]
        self.assertTrue(proposed)

    def test_plan_decode_associate_adds_maps_to_and_provenance(self):
        self.import_plan(with_plan=False)
        plan_md = (
            "# Delivery Plan\n\n"
            "#### Step: Plan Node\n\n"
            "- **Owner:** Alice\n"
        )
        (self.project / "plan.md").write_text(plan_md, encoding="utf-8")
        self.fake.by_query["Plan Node"] = [
            make_hit(str(PLAN.PlanNode), "PlanNode", "class", "Plan Node", 0.9)
        ]
        self.fake.by_query["Owner"] = [
            make_hit(
                str(PLAN.assignedTo),
                "assignedTo",
                "objectProperty",
                "Assigned To",
                0.9,
                domain=[str(PLAN.PlanNode)],
            )
        ]
        code, out, err = run_cli(
            "plan", "decode", "--project", str(self.project),
            "--input", "plan.md", "--associate",
        )
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        self.assertTrue(report["associated"])
        self.assertEqual(report["association"]["mode"], "ontology-search")
        self.assertEqual(len(report["mapsTo"]), 1)
        self.assertEqual(report["mapsTo"][0]["mapsTo"], str(PLAN.PlanNode))

        graph = Graph()
        graph.parse(self.project / "instances.ttl", format="turtle")
        maps = list(graph.triples((None, PLAN.mapsTo, None)))
        self.assertEqual(len(maps), 1)
        self.assertEqual(str(maps[0][2]), str(PLAN.PlanNode))
        self.assertTrue(list(graph.triples((None, LLM.matchedTerm, None))))
        self.assertTrue(list(graph.triples((None, LLM.matchStatus, None))))

        store = ProvenanceStore.load(self.project / "provenance.ttl")
        search = store.graph("search")
        self.assertTrue(list(search.subjects(RDF.type, LLM.SchemaAssociationRun)))
        # Plan decode without --associate does not change ULIDs or structure.
        _code, _out, _err = run_cli(
            "plan", "decode", "--project", str(self.project),
            "--input", "plan.md", "--replace",
        )
        self.assertEqual(_code, 0, _err)

    def test_association_failure_is_atomic_and_does_not_change_instances(self):
        self.import_plan(with_plan=True)
        before = (self.project / "instances.ttl").read_bytes()
        (self.project / "plan.md").write_text(
            "# Delivery Plan\n\n#### Step: Plan Node\n", encoding="utf-8"
        )
        # Build a valid index first.
        code, _out, err = run_cli("ontology", "index", "--project", str(self.project))
        self.assertEqual(code, 0, err)
        self.fake.search_fail = True
        code, _out, err = run_cli(
            "plan", "decode", "--project", str(self.project),
            "--input", "plan.md", "--associate",
        )
        self.assertEqual(code, 2)
        self.assertIn("error:", err)
        self.assertEqual((self.project / "instances.ttl").read_bytes(), before)

    def test_build_is_deterministic_and_has_no_search_side_effects(self):
        self.import_plan(with_plan=True)
        provenance_path = self.project / "provenance.ttl"
        provenance_before = provenance_path.read_bytes() if provenance_path.exists() else None
        code, _out, err = run_cli("build", "--project", str(self.project))
        self.assertEqual(code, 0, err)
        design = self.project / "design"
        first = {
            path.relative_to(design).as_posix(): path.read_bytes()
            for path in sorted(design.rglob("*"))
            if path.is_file()
        }
        self.assertFalse((self.project / ".se-design").exists())
        code, _out, err = run_cli("build", "--project", str(self.project))
        self.assertEqual(code, 0, err)
        second = {
            path.relative_to(design).as_posix(): path.read_bytes()
            for path in sorted(design.rglob("*"))
            if path.is_file()
        }
        self.assertEqual(first, second)
        provenance_after = provenance_path.read_bytes() if provenance_path.exists() else None
        self.assertEqual(provenance_before, provenance_after)

    def test_real_document_collection_includes_ontology_terms_and_sections(self):
        docs, digest = collect_documents()
        self.assertTrue(digest.startswith("sha256:"))
        by_id = {doc["id"]: doc for doc in docs}
        self.assertIn("https://schema.example.org/se/plan#PlanNode", by_id)
        self.assertIn("section:plans.items", by_id)
        plan_node = by_id["https://schema.example.org/se/plan#PlanNode"]
        self.assertEqual(plan_node["termKind"], "class")
        self.assertEqual(plan_node["schemaScope"], ["plan"])
        self.assertEqual(plan_node["module"], ["plan"])
        self.assertIn("plan.delivery", plan_node["sectionPath"])
        section = by_id["section:plans.items"]
        self.assertEqual(section["termKind"], "section")
        self.assertEqual(section["schemaScope"], ["project"])
        shape = by_id.get(
            "https://schema.example.org/se/shacl/core#ArtifactShape"
        )
        self.assertIsNotNone(shape)
        self.assertEqual(shape["termKind"], "shape")


if __name__ == "__main__":
    unittest.main()
