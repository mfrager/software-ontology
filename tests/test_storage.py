import io
import json
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from rdflib import Namespace, URIRef

from se_design.cli import main
from se_design.ids import new_ulid
from se_design.project import load_project
from se_design.schema import load_scheme
from se_design.storage import (
    PROJECT_SHARD,
    StorageError,
    merge_shards,
    read_shard_graph,
    read_sharded_graph,
    split_graph_into_shards,
)

PS = Namespace("https://schema.example.org/se/project-spec#")


def run_cli(*args):
    out = io.StringIO()
    err = io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(list(args))
    return code, out.getvalue(), err.getvalue()


class ShardedStorageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.project = self.root / "project"
        code, _, err = run_cli("init", str(self.project), "--name", "Shards")
        self.assertEqual(code, 0, err)
        self.entity_id = new_ulid()
        self.module_id = new_ulid()
        self.payload = {
            "project": {"name": "Shards", "description": "Storage test."},
            "requirements": [
                {"title": "First requirement"},
                {"title": "Second requirement"},
            ],
            "modules": [
                {
                    "id": self.module_id,
                    "name": "Core",
                    "ownedData": [self.entity_id],
                }
            ],
            "elements": [{"name": "Root", "children": [{"name": "Child"}]}],
            "data": {"entities": [{"id": self.entity_id, "name": "Item"}]},
        }
        code, _, err = run_cli(
            "import", "--project", str(self.project),
            "--json", json.dumps(self.payload),
        )
        self.assertEqual(code, 0, err)

    def export_data(self):
        code, out, err = run_cli("export", "--project", str(self.project))
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def test_split_and_merge_graph_use_section_properties(self):
        project_dir, config, schema, graph, _ = load_project(str(self.project))
        project_iri = URIRef(config["projectIri"])
        shards = split_graph_into_shards(graph, project_iri, schema)
        self.assertIn(PROJECT_SHARD, shards)
        self.assertIn("requirements", shards)
        self.assertIn("modules", shards)
        self.assertIn("elements", shards)
        self.assertIn("data", shards)

        merged = merge_shards(shards)
        self.assertEqual(set(merged), set(graph))

        predicates = {
            child.key: child.rdf_property
            for child in schema.root.children
            if child.key and child.key != "project"
        }
        req_shard = shards["requirements"]
        self.assertIn((project_iri, predicates["requirements"], None), req_shard)
        self.assertNotIn((project_iri, predicates["modules"], None), req_shard)
        self.assertEqual(len(list(req_shard.triples((project_iri, predicates["requirements"], None)))), 1)
        project_shard = shards[PROJECT_SHARD]
        self.assertIn((project_iri, None, None), project_shard)
        self.assertNotIn((project_iri, predicates["requirements"], None), project_shard)

    def test_shard_unshard_roundtrip_and_manifest(self):
        before = self.export_data()
        code, out, err = run_cli("shard", "--project", str(self.project))
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        self.assertTrue(report["ok"])
        self.assertEqual(report["storage"], "sharded")
        self.assertIn("requirements", report["sections"])
        self.assertIn("modules", report["sections"])
        self.assertIn("elements", report["sections"])
        self.assertIn("data", report["sections"])

        config = json.loads((self.project / "project.json").read_text(encoding="utf-8"))
        self.assertEqual(config["storage"], "sharded")
        self.assertFalse((self.project / "instances.ttl").exists())
        shard_dir = self.project / "shards"
        self.assertTrue((shard_dir / "manifest.json").is_file())
        for name in ("project.ttl", "requirements.ttl", "modules.ttl", "elements.ttl", "data.ttl"):
            self.assertTrue((shard_dir / name).is_file())

        manifest = json.loads((shard_dir / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["storage"], "sharded")
        self.assertEqual(manifest["sections"]["requirements"]["property"], str(PS.hasRequirements))
        self.assertEqual(manifest["sections"]["modules"]["property"], str(PS.hasModules))
        self.assertEqual(manifest["sections"]["elements"]["property"], str(PS.hasElements))
        self.assertEqual(manifest["sections"][PROJECT_SHARD]["file"], "project.ttl")

        self.assertEqual(self.export_data(), before)

        # Single-shard reads use only the requested file.
        project_dir, config, schema, full_graph, _ = load_project(str(self.project))
        req_graph = read_shard_graph(project_dir, config, "requirements")
        self.assertTrue(len(req_graph) > 0)
        self.assertNotIn((None, None, URIRef(str(PS.hasModules))), req_graph)
        self.assertEqual(set(read_sharded_graph(project_dir, config)), set(full_graph))

        code, out, err = run_cli("build", "--project", str(self.project), "--json")
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["stats"]["elements"], 2)

        code, out, err = run_cli("unshard", "--project", str(self.project))
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        self.assertEqual(report["storage"], "single")
        config = json.loads((self.project / "project.json").read_text(encoding="utf-8"))
        self.assertEqual(config["storage"], "single")
        self.assertNotIn("shardDir", config)
        self.assertTrue((self.project / "instances.ttl").is_file())
        self.assertFalse(shard_dir.exists())
        self.assertEqual(self.export_data(), before)

    def test_save_updates_only_changed_section_shard(self):
        code, _, err = run_cli("shard", "--project", str(self.project))
        self.assertEqual(code, 0, err)
        shard_dir = self.project / "shards"
        before = {
            name: ((shard_dir / name).read_bytes(), (shard_dir / name).stat().st_mtime_ns)
            for name in ("project.ttl", "requirements.ttl", "modules.ttl", "elements.ttl", "data.ttl")
        }
        time.sleep(0.01)
        data = self.export_data()
        req_id = data["requirements"][0]["id"]
        code, out, err = run_cli(
            "update", f"requirements/{req_id}", "--project", str(self.project),
            "--json", '{"title":"First requirement changed"}'
        )
        self.assertEqual(code, 0, err)

        for name in ("project.ttl", "modules.ttl", "elements.ttl", "data.ttl"):
            self.assertEqual((shard_dir / name).read_bytes(), before[name][0], name)
            self.assertEqual((shard_dir / name).stat().st_mtime_ns, before[name][1], name)
        self.assertNotEqual((shard_dir / "requirements.ttl").read_bytes(), before["requirements.ttl"][0])
        self.assertNotEqual((shard_dir / "requirements.ttl").stat().st_mtime_ns, before["requirements.ttl"][1])
        self.assertEqual(self.export_data()["requirements"][0]["title"], "First requirement changed")
        self.assertFalse(list(shard_dir.glob("*.tmp")))

    def test_sharded_layout_errors_are_data_errors(self):
        code, _, err = run_cli("shard", "--project", str(self.project))
        self.assertEqual(code, 0, err)
        manifest = self.project / "shards" / "manifest.json"
        manifest.write_text("{bad json", encoding="utf-8")
        code, out, err = run_cli("export", "--project", str(self.project))
        self.assertEqual(code, 2)
        self.assertIn("manifest", err)
        self.assertEqual(out, "")

        code, out, err = run_cli("unshard", "--project", str(self.project))
        self.assertEqual(code, 2)

    def test_manifest_rejects_escaping_file_path(self):
        code, _, err = run_cli("shard", "--project", str(self.project))
        self.assertEqual(code, 0, err)
        manifest_path = self.project / "shards" / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["sections"]["requirements"]["file"] = "../instances.ttl"
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaises(StorageError):
            read_sharded_graph(self.project, {"storage": "sharded", "shardDir": "shards"})
        with self.assertRaises(StorageError):
            read_shard_graph(self.project, {"storage": "sharded", "shardDir": "shards"}, "requirements")


if __name__ == "__main__":
    unittest.main()
