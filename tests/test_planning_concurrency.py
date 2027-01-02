"""Concurrency and crash-safety tests for project writes."""

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from se_design.cli import main
from se_design.ids import encode_ulid
from se_design.planning.model import validate_portable_model
from se_design.planning.operations import decode_plan

ROOT = Path(__file__).resolve().parents[1]


def ulid(n: int) -> str:
    return encode_ulid(1_700_000_000_000, n.to_bytes(10, "big"))


def run_cli(*args):
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(args))
    return code, out.getvalue(), err.getvalue()


def plan_markdown(title, phase_id, step_id, step_title):
    return (
        f"# {title}\n\n"
        "## Phase: Build\n"
        f"<!-- plan-node: {phase_id} -->\n\n"
        "#### Step: " + step_title + "\n"
        f"<!-- plan-node: {step_id} -->\n"
    )


class PlanConcurrencyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.project = self.root / "project"
        code, _out, err = run_cli("init", str(self.project), "--name", "Concurrent Project")
        self.assertEqual(code, 0, err)

    def export_data(self):
        code, out, err = run_cli("export", "--project", str(self.project))
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def test_leftover_temp_files_do_not_break_load_or_next_write(self):
        source = self.project / "first.md"
        source.write_text(plan_markdown("First", ulid(601), ulid(602), "Step one"), encoding="utf-8")
        decoded = decode_plan(str(self.project), input=str(source))
        self.assertTrue(decoded["ok"])

        (self.project / "instances.ttl.tmp").write_text("garbage", encoding="utf-8")
        (self.project / "provenance.ttl.tmp").write_text("garbage", encoding="utf-8")
        data = self.export_data()
        self.assertEqual(len(data["plans"]), 1)

        second = self.project / "second.md"
        second.write_text(plan_markdown("Second", ulid(603), ulid(604), "Step two"), encoding="utf-8")
        result = decode_plan(str(self.project), input=str(second))
        self.assertTrue(result["ok"])
        self.assertEqual(len(self.export_data()["plans"]), 2)

    def test_failed_atomic_replace_keeps_previous_project_intact(self):
        source = self.project / "first.md"
        source.write_text(plan_markdown("First", ulid(611), ulid(612), "Step one"), encoding="utf-8")
        decode_plan(str(self.project), input=str(source))
        instances_before = (self.project / "instances.ttl").read_bytes()
        provenance_path = self.project / "provenance.ttl"
        provenance_before = provenance_path.read_bytes() if provenance_path.exists() else None

        second = self.project / "second.md"
        second.write_text(plan_markdown("Second", ulid(613), ulid(614), "Step two"), encoding="utf-8")
        with mock.patch(
            "se_design.atomic.os.replace", side_effect=OSError("disk full")
        ):
            with self.assertRaises(OSError):
                decode_plan(str(self.project), input=str(second))

        self.assertEqual((self.project / "instances.ttl").read_bytes(), instances_before)
        if provenance_before is not None:
            self.assertEqual(provenance_path.read_bytes(), provenance_before)
        leftovers = list(self.project.glob(".*.tmp"))
        self.assertEqual(leftovers, [])
        # A later write succeeds and contains only the first plan.
        data = self.export_data()
        self.assertEqual([plan["title"] for plan in data["plans"]], ["First"])

    def test_corrupt_provenance_fails_cleanly_and_recovers(self):
        source = self.project / "first.md"
        source.write_text(plan_markdown("First", ulid(615), ulid(616), "Step one"), encoding="utf-8")
        decode_plan(str(self.project), input=str(source))
        provenance_path = self.project / "provenance.ttl"
        provenance_path.write_text("this is not turtle (((", encoding="utf-8")
        instances_before = (self.project / "instances.ttl").read_bytes()

        second = self.project / "second.md"
        second.write_text(plan_markdown("Second", ulid(617), ulid(618), "Step two"), encoding="utf-8")
        code, _out, err = run_cli(
            "plan", "decode", "--project", str(self.project), "--input", str(second)
        )
        self.assertEqual(code, 2)
        self.assertIn("provenance", err)
        self.assertEqual((self.project / "instances.ttl").read_bytes(), instances_before)

        # Removing the corrupt provenance lets the next write succeed.
        provenance_path.unlink()
        result = decode_plan(str(self.project), input=str(second))
        self.assertTrue(result["ok"])
        self.assertEqual([plan["title"] for plan in self.export_data()["plans"]], ["First", "Second"])

    def test_concurrent_cli_decodes_keep_all_plans_and_valid_store(self):
        inputs = []
        expected_titles = set()
        for index in range(4):
            title = f"Parallel Plan {index}"
            expected_titles.add(title)
            path = self.project / f"plan-{index}.md"
            path.write_text(
                plan_markdown(title, ulid(620 + index * 2), ulid(621 + index * 2), f"Step {index}"),
                encoding="utf-8",
            )
            inputs.append(path)

        processes = [
            subprocess.Popen(
                [
                    sys.executable, "-m", "se_design", "plan", "decode",
                    "--project", str(self.project), "--input", str(path),
                ],
                cwd=str(ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            for path in inputs
        ]
        for process in processes:
            out, err = process.communicate(timeout=60)
            self.assertEqual(process.returncode, 0, err)
            self.assertTrue(json.loads(out)["ok"])

        data = self.export_data()
        self.assertEqual({plan["title"] for plan in data["plans"]}, expected_titles)
        self.assertEqual(len(data["plans"]), 4)
        validate_portable_model(data)
        self.assertEqual(list(self.project.glob(".*.tmp")), [])

    def test_concurrent_replace_same_plan_stays_consistent(self):
        base = self.project / "base.md"
        base.write_text(plan_markdown("Base", ulid(641), ulid(642), "Base step"), encoding="utf-8")
        first = decode_plan(str(self.project), input=str(base))
        plan_id = first["planId"]

        variant_a = self.project / "a.md"
        variant_a.write_text(plan_markdown("Version A", ulid(641), ulid(642), "Step A"), encoding="utf-8")
        variant_b = self.project / "b.md"
        variant_b.write_text(plan_markdown("Version B", ulid(641), ulid(642), "Step B"), encoding="utf-8")

        processes = [
            subprocess.Popen(
                [
                    sys.executable, "-m", "se_design", "plan", "decode",
                    "--project", str(self.project), "--input", str(path), "--replace",
                ],
                cwd=str(ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            for path in (variant_a, variant_b)
        ]
        for process in processes:
            _out, err = process.communicate(timeout=60)
            self.assertEqual(process.returncode, 0, err)

        data = self.export_data()
        self.assertEqual(len(data["plans"]), 1)
        plan = data["plans"][0]
        self.assertEqual(plan["id"], plan_id)
        self.assertIn(plan["title"], {"Version A", "Version B"})
        step = plan["items"][0]["children"][0]
        if plan["title"] == "Version A":
            self.assertEqual(step["title"], "Step A")
        else:
            self.assertEqual(step["title"], "Step B")
        validate_portable_model(data)


if __name__ == "__main__":
    unittest.main()
