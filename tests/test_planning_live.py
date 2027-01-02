"""Live LLM tests for plan generation and deterministic plan extraction.

The tests load OPENAI_BASE_URL, OPENAI_API_KEY, and OPENAI_MODEL from the
repository .env file through python-dotenv. They call the real configured model
through the project Agno adapter. Missing configuration skips the live class;
the golden master extraction tests remain offline.
"""

import contextlib
import io
import json
import os
import re
import socket
import tempfile
import unittest
import urllib.parse
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from dotenv import load_dotenv
from rdflib import Dataset, URIRef

from se_design.cli import main
from se_design.ids import is_ulid
from se_design.llm import agno_adapter
from se_design.llm.provenance import PROV
from se_design.planning.markdown import (
    PlanMarkdownError,
    decode_plan_markdown,
    render_plan_markdown,
)
from se_design.planning.operations import decode_plan, generate_plan, render_plan

ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = ROOT / ".env"
load_dotenv(ENV_FILE, override=True)

REQUIRED_ENV = ("OPENAI_BASE_URL", "OPENAI_API_KEY", "OPENAI_MODEL")
MISSING_ENV = [name for name in REQUIRED_ENV if not os.environ.get(name, "").strip()]
LIVE_ATTEMPTS = max(1, int(os.environ.get("SE_DESIGN_LIVE_ATTEMPTS", "3")))
LIVE_TIMEOUT = float(os.environ.get("SE_DESIGN_LIVE_TIMEOUT", "180"))


def endpoint_problem() -> str | None:
    if MISSING_ENV:
        return f"missing .env values: {', '.join(MISSING_ENV)}"
    parsed = urllib.parse.urlparse(os.environ["OPENAI_BASE_URL"])
    host = parsed.hostname
    if not host:
        return f"invalid OPENAI_BASE_URL: {os.environ['OPENAI_BASE_URL']!r}"
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    try:
        with socket.create_connection((host, port), timeout=3):
            pass
    except OSError as exc:
        return f"LLM endpoint {host}:{port} is not reachable: {exc}"
    return None


ENDPOINT_PROBLEM = endpoint_problem()

PLAN_KINDS = {"phase", "section", "step", "milestone"}
PLAN_NODE_FIELDS = (
    "description",
    "purpose",
    "owner",
    "status",
    "dependsOn",
    "addresses",
    "produces",
    "entryCriteria",
    "exitCriteria",
    "mapsTo",
    "note",
)


def run_cli(*args):
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(args))
    return code, out.getvalue(), err.getvalue()


def live_model():
    from agno.models.openai import OpenAIChat

    return OpenAIChat(
        id=os.environ["OPENAI_MODEL"],
        api_key=os.environ["OPENAI_API_KEY"],
        base_url=os.environ["OPENAI_BASE_URL"],
        timeout=LIVE_TIMEOUT,
        temperature=0,
    )


CANONICAL_HEADING_RULE = (
    " Every plan node heading must start with the exact prefix 'Phase:', "
    "'Section:', 'Step:', or 'Milestone:' after the # marks, for example "
    "'## Phase: Discovery' and '#### Step: Do work'. Do not use plain "
    "headings without a prefix."
)


def generate_canonical_plan(project, *, constraints=None, attempts=None, **kwargs):
    last_error = None
    attempts = attempts or LIVE_ATTEMPTS
    base_constraints = constraints or ""
    for attempt in range(attempts):
        constraint_text = base_constraints
        if attempt:
            constraint_text = (base_constraints + CANONICAL_HEADING_RULE).strip()
        report = generate_plan(project, constraints=constraint_text, **kwargs)
        path = Path(report["output"]["file"])
        markdown = path.read_text(encoding="utf-8")
        try:
            decoded = decode_plan_markdown(
                markdown, plan_id="01m00000000000000000000000"
            )
            if decoded["plan"].get("items"):
                return report, markdown
            last_error = "plan has no items"
        except PlanMarkdownError as exc:
            last_error = str(exc)
    raise AssertionError(
        f"live LLM did not produce a parseable canonical plan after "
        f"{attempts} attempts: {last_error}"
    )


def walk_nodes(items):
    for node in items or []:
        yield node
        yield from walk_nodes(node.get("children") or [])


DEPENDENCY_WARNING_RE = re.compile(
    r"unresolved dependency '(.+?)' preserved as text$"
)


def assert_dependency_references_resolve(testcase, plan, report):
    references = set()
    for node in walk_nodes(plan["items"]):
        for key in ("id", "title"):
            value = node.get(key)
            if value:
                references.add(str(value))
    folded = {value.casefold() for value in references}
    problems = []
    for warning in report.get("warnings") or []:
        if "is not in this plan" in warning:
            problems.append(warning)
            continue
        match = DEPENDENCY_WARNING_RE.search(warning)
        if not match:
            continue
        raw = match.group(1).strip()
        normalized = re.sub(
            r"^(phase|section|step|milestone):\s*", "", raw, flags=re.I
        ).strip()
        if (
            raw in references
            or normalized in references
            or normalized.casefold() in folded
        ):
            continue
        problems.append(warning)
    testcase.assertEqual(problems, [])


def assert_valid_plan_tree(testcase, plan):
    testcase.assertTrue(plan.get("title"))
    testcase.assertTrue(plan.get("items"))
    node_ids = set()
    for node in walk_nodes(plan["items"]):
        testcase.assertIn(node.get("kind"), PLAN_KINDS)
        testcase.assertTrue(is_ulid(node.get("id")), node.get("id"))
        testcase.assertTrue(str(node.get("title") or "").strip())
        testcase.assertNotIn(node["id"], node_ids)
        node_ids.add(node["id"])
        for key in ("description", "purpose", "owner", "status", "mapsTo", "note"):
            if key in node:
                testcase.assertIsInstance(node[key], str, key)
        for key in (
            "dependsOn",
            "addresses",
            "produces",
            "entryCriteria",
            "exitCriteria",
        ):
            if key in node:
                testcase.assertIsInstance(node[key], list, key)
                for item in node[key]:
                    testcase.assertIsInstance(item, str, key)
        for child in node.get("children") or []:
            testcase.assertIn(child.get("kind"), PLAN_KINDS)


def find_plan_node(testcase, plan, kind, title):
    matches = [
        node
        for node in walk_nodes(plan["items"])
        if node.get("kind") == kind and node.get("title") == title
    ]
    testcase.assertEqual(len(matches), 1, f"expected one {kind}: {title}")
    return matches[0]


@unittest.skipIf(ENDPOINT_PROBLEM, ENDPOINT_PROBLEM or "")
class PlanningLiveLLMTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.project = self.root / "project"
        code, _out, err = run_cli(
            "init", str(self.project), "--name", "Live Planning Project"
        )
        self.assertEqual(code, 0, err)

    def export_data(self):
        code, out, err = run_cli("export", "--project", str(self.project))
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def test_01_basic_live_plan_generation_and_extraction(self):
        title = "Basic Live Plan"
        goal = "Plan a small static web page that shows a list of three tasks."
        report, _generated_markdown = generate_canonical_plan(
            str(self.project),
            goal=goal,
            title=title,
            output="basic.md",
            model=live_model(),
            now="2027-01-01T00:00:00Z",
        )
        self.assertEqual(report["action"], "plan generate")
        self.assertTrue(report["ok"])
        self.assertTrue(report["output"]["iri"].startswith("urn:se-design:llm:"))
        self.assertEqual(report["model"], os.environ["OPENAI_MODEL"])
        markdown_path = Path(report["output"]["file"])
        self.assertTrue(markdown_path.is_file())
        markdown = markdown_path.read_text(encoding="utf-8")
        self.assertTrue(markdown.lstrip().startswith(f"# {title}"))
        self.assertNotIn("@prefix", markdown)
        self.assertNotIn("```turtle", markdown.lower())

        decoded = decode_plan(str(self.project), input=str(markdown_path))
        self.assertEqual(decoded["action"], "plan decode")
        self.assertTrue(decoded["ok"])
        self.assertEqual(decoded["title"], title)
        self.assertEqual(decoded["derivedFromOutput"], report["output"]["iri"])
        self.assertEqual(decoded["derivedFromRun"], report["output"]["runIri"])
        self.assertGreaterEqual(decoded["nodeCount"], 1)

        data = self.export_data()
        self.assertEqual(len(data["plans"]), 1)
        plan = data["plans"][0]
        self.assertEqual(plan["title"], title)
        assert_valid_plan_tree(self, plan)
        self.assertTrue(
            any(
                node.get(field)
                for node in walk_nodes(plan["items"])
                for field in PLAN_NODE_FIELDS
            )
        )

    def test_02_constrained_multiphase_live_plan_and_roundtrip(self):
        title = "Constrained Live Plan"
        report, markdown = generate_canonical_plan(
            str(self.project),
            goal="Plan a small command line tool that stores tasks in a JSON file.",
            title=title,
            constraints=(
                "Use exactly three phases in this exact order with these exact "
                "titles: Discovery, Build, Delivery. Under Discovery put a "
                "Section titled Requirements, and under Requirements put a "
                "Step titled Collect requirements with an Acceptance criterion. "
                "Under Build put a Section titled Implementation with a Step "
                "titled Build feature. Under Delivery put a Section titled "
                "Release with a Step titled Release product and a Milestone "
                "titled Released. Include at least one Depends on value on a "
                "Step. Every Depends on value must be only the exact title of "
                "another plan node in the same plan. Do not include Phase:, "
                "Section:, Step:, or Milestone: before the title."
            ),
            depth="Use phase, section, step, and milestone nodes where useful.",
            output="constrained.md",
            model=live_model(),
            now="2027-01-01T00:00:10Z",
        )
        markdown_path = Path(report["output"]["file"])
        self.assertTrue(markdown.lstrip().startswith(f"# {title}"))
        self.assertIn("Phase:", markdown)
        self.assertTrue("Step:" in markdown or "Milestone:" in markdown)

        decoded = decode_plan(str(self.project), input=str(markdown_path))
        self.assertEqual(decoded["title"], title)
        data = self.export_data()
        plan = data["plans"][0]
        assert_valid_plan_tree(self, plan)
        assert_dependency_references_resolve(self, plan, decoded)
        phase_titles = [
            node["title"]
            for node in plan["items"]
            if node["kind"] == "phase"
        ]
        self.assertEqual(phase_titles, ["Discovery", "Build", "Delivery"])
        discovery = find_plan_node(self, plan, "phase", "Discovery")
        requirements = find_plan_node(self, plan, "section", "Requirements")
        collect = find_plan_node(self, plan, "step", "Collect requirements")
        build = find_plan_node(self, plan, "phase", "Build")
        implementation = find_plan_node(self, plan, "section", "Implementation")
        find_plan_node(self, plan, "step", "Build feature")
        delivery = find_plan_node(self, plan, "phase", "Delivery")
        release = find_plan_node(self, plan, "section", "Release")
        find_plan_node(self, plan, "step", "Release product")
        find_plan_node(self, plan, "milestone", "Released")
        for parent, child in (
            (discovery, requirements),
            (requirements, collect),
            (build, implementation),
            (delivery, release),
        ):
            descendants = list(walk_nodes(parent.get("children") or []))
            self.assertIn(child, descendants)
        self.assertTrue(collect.get("exitCriteria"))
        nodes = list(walk_nodes(plan["items"]))
        self.assertTrue(any(node.get("dependsOn") for node in nodes))

        direct = decode_plan_markdown(markdown, plan_id=plan["id"])["plan"]
        rendered = render_plan_markdown(direct)
        self.assertIn("<!-- plan-node:", rendered)
        self.assertEqual(
            decode_plan_markdown(rendered, plan_id=plan["id"])["plan"], direct
        )
        rendered_report = render_plan(str(self.project), plan_id=plan["id"])
        self.assertEqual(rendered_report["title"], title)
        self.assertIn("<!-- plan-node:", rendered_report["markdown"])
        self.assertEqual(
            decode_plan_markdown(
                rendered_report["markdown"], plan_id=plan["id"]
            )["plan"],
            plan,
        )

    def test_03_contextual_live_plan_revision_and_build(self):
        source_text = (
            "The tool must let one user add a task with a title and a due date.\n\n"
            "The tool must list open tasks and mark a task as done.\n"
        )
        code, out, err = run_cli(
            "require",
            "--project",
            str(self.project),
            "--scope",
            "project",
            "--title",
            "Task tool requirements",
            "--text",
            source_text,
            "--split",
            "paragraphs",
        )
        self.assertEqual(code, 0, err)
        requirement_report = json.loads(out)
        self.assertEqual(requirement_report["count"], 2)

        first, first_markdown = generate_canonical_plan(
            str(self.project),
            goal=(
                "Deliver a task tracking command line tool for one user, "
                "using the stored requirement inputs."
            ),
            title="Task Tool Plan",
            constraints=(
                "Keep scope to task entry, task listing, and task completion. "
                "Use at most three phases."
            ),
            depth="Use phase, section, step, and milestone nodes where useful.",
            output="v1.md",
            model=live_model(),
            now="2027-01-01T00:01:00Z",
        )
        first_path = Path(first["output"]["file"])
        self.assertTrue(first_markdown.lstrip().startswith("# Task Tool Plan"))

        second, second_markdown = generate_canonical_plan(
            str(self.project),
            goal=(
                "Revise the plan to add an explicit verification step and "
                "acceptance criteria for task completion."
            ),
            title="Task Tool Plan Revised",
            constraints="Keep the existing phases and add verification work.",
            revise=str(first_path),
            output="v2.md",
            model=live_model(),
            now="2027-01-01T00:02:00Z",
        )
        self.assertEqual(second["derivedFrom"], first["output"]["iri"])
        second_path = Path(second["output"]["file"])
        self.assertTrue(second_path.is_file())
        self.assertTrue(
            second_markdown.lstrip().startswith("# Task Tool Plan Revised")
        )
        self.assertNotEqual(second_markdown, first_markdown)

        decoded = decode_plan(str(self.project), input=str(second_path))
        self.assertEqual(decoded["title"], "Task Tool Plan Revised")
        self.assertEqual(decoded["derivedFromOutput"], second["output"]["iri"])
        self.assertEqual(decoded["derivedFromRun"], second["output"]["runIri"])
        data = self.export_data()
        self.assertEqual(len(data["plans"]), 1)
        plan = data["plans"][0]
        assert_valid_plan_tree(self, plan)
        self.assertGreaterEqual(len(list(walk_nodes(plan["items"]))), 3)
        self.assertTrue(
            any(node.get("exitCriteria") for node in walk_nodes(plan["items"]))
        )

        # Provenance keeps both live runs, links the revision, and redacts the key.
        provenance_text = (self.project / "provenance.ttl").read_text(encoding="utf-8")
        self.assertNotIn(os.environ["OPENAI_API_KEY"], provenance_text)
        dataset = Dataset()
        dataset.parse(self.project / "provenance.ttl", format="trig")
        outputs = dataset.graph(URIRef("urn:se-design:graph:outputs"))
        runs = dataset.graph(URIRef("urn:se-design:graph:runs"))
        self.assertIn(
            (URIRef(second["output"]["iri"]), PROV.wasDerivedFrom,
             URIRef(first["output"]["iri"])),
            outputs,
        )
        self.assertIn(
            (URIRef(second["output"]["runIri"]), PROV.generated,
             URIRef(second["output"]["iri"])),
            runs,
        )
        self.assertIn(
            (URIRef(second["output"]["iri"]), PROV.wasGeneratedBy,
             URIRef(second["output"]["runIri"])),
            outputs,
        )

        code, trace_out, err = run_cli(
            "llm", "trace", "--project", str(self.project), "--json"
        )
        self.assertEqual(code, 0, err)
        trace = json.loads(trace_out)
        self.assertGreaterEqual(trace["counts"]["runs"], 2)
        self.assertGreaterEqual(trace["counts"]["outputs"], 2)

        # Deterministic build renders the extracted plan without an LLM call.
        code, _out, err = run_cli("build", "--project", str(self.project))
        self.assertEqual(code, 0, err)
        spec = (self.project / "design" / "design-spec.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("## Plans", spec)
        self.assertIn("Task Tool Plan Revised", spec)

    def test_04_rich_context_replace_revision_and_dependency_checks(self):
        payload = {
            "project": {
                "name": "Rich Planning Project",
                "label": "Rich Planning Project",
                "summary": "A small task service.",
            },
            "requirements": [
                {
                    "title": "Add tasks",
                    "description": "One user can add a task with title and due date.",
                },
                {
                    "title": "Complete tasks",
                    "description": "One user can mark a task done.",
                },
            ],
            "goals": [
                {
                    "title": "Ship usable v1",
                    "description": "Deliver the three core commands.",
                }
            ],
            "modules": [
                {
                    "name": "Task Core",
                    "responsibility": "Stores and validates tasks.",
                },
                {
                    "name": "Task CLI",
                    "responsibility": "Parses commands and prints output.",
                },
            ],
        }
        code, _out, err = run_cli(
            "import", "--project", str(self.project), "--json", json.dumps(payload)
        )
        self.assertEqual(code, 0, err)
        code, out, err = run_cli(
            "require",
            "--project",
            str(self.project),
            "--title",
            "Task service input",
            "--text",
            "The tool must let one user add, list, and complete tasks.",
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["count"], 1)

        constraints = (
            "Use exactly three phases with these exact titles in order: "
            "Discovery, Build, Delivery. Put at least one Section under each "
            "phase. Include at least one Step with explicit Acceptance "
            "criteria and at least one Milestone. Every Depends on value must "
            "be only the exact title of another plan node in the same plan. Do "
            "not include Phase:, Section:, Step:, or Milestone: before the title."
        )
        title = "Rich Context Plan"
        first, _first_markdown = generate_canonical_plan(
            str(self.project),
            goal=(
                "Deliver the task service described by the stored requirements, "
                "goal, modules, and requirement input."
            ),
            title=title,
            constraints=constraints,
            depth="Use phase, section, step, and milestone nodes.",
            output="rich-v1.md",
            model=live_model(),
            now="2027-01-01T00:03:00Z",
        )
        first_path = Path(first["output"]["file"])
        first_decoded = decode_plan(str(self.project), input=str(first_path))
        first_plan = self.export_data()["plans"][0]
        first_plan_id = first_plan["id"]
        assert_valid_plan_tree(self, first_plan)
        assert_dependency_references_resolve(self, first_plan, first_decoded)
        self.assertEqual(
            [
                node["title"]
                for node in first_plan["items"]
                if node["kind"] == "phase"
            ],
            ["Discovery", "Build", "Delivery"],
        )
        first_nodes = list(walk_nodes(first_plan["items"]))
        self.assertTrue(any(node.get("dependsOn") for node in first_nodes))
        self.assertTrue(any(node.get("exitCriteria") for node in first_nodes))
        self.assertTrue(any(node["kind"] == "milestone" for node in first_nodes))

        second, second_markdown = generate_canonical_plan(
            str(self.project),
            goal=(
                "Revise the plan to add a release verification step with "
                "explicit acceptance criteria. Keep the three phase titles and "
                "add one more Step."
            ),
            title=title,
            constraints=constraints,
            revise=str(first_path),
            output="rich-v2.md",
            model=live_model(),
            now="2027-01-01T00:04:00Z",
        )
        self.assertEqual(second["derivedFrom"], first["output"]["iri"])
        second_path = Path(second["output"]["file"])
        self.assertTrue(second_markdown.lstrip().startswith(f"# {title}"))
        self.assertTrue("Step:" in second_markdown)

        second_decoded = decode_plan(
            str(self.project), input=str(second_path), replace=True
        )
        self.assertTrue(second_decoded["replaced"])
        self.assertEqual(second_decoded["planId"], first_plan_id)
        self.assertEqual(
            second_decoded["derivedFromOutput"], second["output"]["iri"]
        )
        data = self.export_data()
        self.assertEqual(len(data["plans"]), 1)
        revised_plan = data["plans"][0]
        self.assertEqual(revised_plan["id"], first_plan_id)
        self.assertEqual(revised_plan["title"], title)
        assert_valid_plan_tree(self, revised_plan)
        assert_dependency_references_resolve(self, revised_plan, second_decoded)
        revised_nodes = list(walk_nodes(revised_plan["items"]))
        self.assertGreaterEqual(len(revised_nodes), len(first_nodes))
        self.assertEqual(
            [
                node["title"]
                for node in revised_plan["items"]
                if node["kind"] == "phase"
            ],
            ["Discovery", "Build", "Delivery"],
        )
        self.assertTrue(
            any(node.get("exitCriteria") for node in revised_nodes)
        )
        self.assertTrue(any(node.get("dependsOn") for node in revised_nodes))
        rendered = render_plan(str(self.project), plan_id=revised_plan["id"])
        self.assertEqual(
            decode_plan_markdown(
                rendered["markdown"], plan_id=revised_plan["id"]
            )["plan"],
            revised_plan,
        )

    def test_05_two_live_plans_isolation_and_selective_replace(self):
        alpha_constraints = (
            "Use exactly two phases titled Discovery and Delivery in order. "
            "Under Discovery put a Section titled Plan with a Step titled "
            "Draft plan. Under Delivery put a Milestone titled Done. Include "
            "a Depends on value on one Step using only another node title."
        )
        alpha_report, alpha_markdown = generate_canonical_plan(
            str(self.project),
            goal="Plan a small library catalog command line tool.",
            title="Alpha Plan",
            constraints=alpha_constraints,
            depth="Use phase, section, step, and milestone nodes.",
            output="alpha.md",
            model=live_model(),
            now="2027-01-01T00:05:00Z",
        )
        alpha_path = Path(alpha_report["output"]["file"])
        alpha_decoded = decode_plan(str(self.project), input=str(alpha_path))
        self.assertFalse(alpha_decoded["replaced"])

        beta_report, beta_markdown = generate_canonical_plan(
            str(self.project),
            goal="Plan a small weather report command line tool.",
            title="Beta Plan",
            constraints=(
                "Use exactly two phases titled Prepare and Publish in order. "
                "Under Prepare put a Section titled Inputs with a Step titled "
                "Read inputs. Under Publish put a Section titled Output with a "
                "Milestone titled Published. Include a Depends on value on one "
                "Step using only another node title."
            ),
            depth="Use phase, section, step, and milestone nodes.",
            output="beta.md",
            model=live_model(),
            now="2027-01-01T00:06:00Z",
        )
        beta_path = Path(beta_report["output"]["file"])
        beta_decoded = decode_plan(str(self.project), input=str(beta_path))
        self.assertFalse(beta_decoded["replaced"])

        data = self.export_data()
        self.assertEqual(len(data["plans"]), 2)
        plans = {plan["title"]: plan for plan in data["plans"]}
        self.assertEqual(set(plans), {"Alpha Plan", "Beta Plan"})
        alpha = plans["Alpha Plan"]
        beta = plans["Beta Plan"]
        self.assertNotEqual(alpha["id"], beta["id"])
        assert_valid_plan_tree(self, alpha)
        assert_valid_plan_tree(self, beta)
        assert_dependency_references_resolve(self, alpha, alpha_decoded)
        assert_dependency_references_resolve(self, beta, beta_decoded)
        self.assertEqual(
            [node["title"] for node in alpha["items"]],
            ["Discovery", "Delivery"],
        )
        self.assertEqual(
            [node["title"] for node in beta["items"]],
            ["Prepare", "Publish"],
        )
        find_plan_node(self, alpha, "section", "Plan")
        find_plan_node(self, alpha, "step", "Draft plan")
        find_plan_node(self, alpha, "milestone", "Done")
        find_plan_node(self, beta, "section", "Inputs")
        find_plan_node(self, beta, "step", "Read inputs")
        find_plan_node(self, beta, "section", "Output")
        find_plan_node(self, beta, "milestone", "Published")
        alpha_ids = {node["id"] for node in walk_nodes(alpha["items"])}
        beta_ids = {node["id"] for node in walk_nodes(beta["items"])}
        self.assertFalse(alpha_ids & beta_ids)
        self.assertTrue("Discovery" in alpha_markdown and "Prepare" in beta_markdown)

        # Replacing Alpha by title must leave Beta and Alpha IDs unchanged.
        replaced = decode_plan(
            str(self.project), input=str(alpha_path), replace=True
        )
        self.assertTrue(replaced["replaced"])
        self.assertEqual(replaced["planId"], alpha["id"])
        after = self.export_data()
        self.assertEqual(len(after["plans"]), 2)
        after_plans = {plan["title"]: plan for plan in after["plans"]}
        self.assertEqual(after_plans["Alpha Plan"]["id"], alpha["id"])
        self.assertEqual(after_plans["Beta Plan"], beta)

        for plan in (after_plans["Alpha Plan"], after_plans["Beta Plan"]):
            rendered = render_plan(str(self.project), plan_id=plan["id"])
            self.assertEqual(
                decode_plan_markdown(
                    rendered["markdown"], plan_id=plan["id"]
                )["plan"],
                plan,
            )
        code, _out, err = run_cli("build", "--project", str(self.project))
        self.assertEqual(code, 0, err)
        spec = (self.project / "design" / "design-spec.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("Alpha Plan", spec)
        self.assertIn("Beta Plan", spec)


class LiveContractFakeAgent:
    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    def run(self, messages, **kwargs):
        self.calls.append((messages, kwargs))
        content = self.replies.pop(0)
        return SimpleNamespace(
            content=content,
            metrics=SimpleNamespace(input_tokens=1, output_tokens=1, total_tokens=2),
            messages=[],
            tools=[],
            model="fake-model",
            model_provider="fake-provider",
            model_provider_data={"finish_reason": "stop", "request_id": "req"},
        )


def patch_live_agent(agent):
    real = agno_adapter.AgnoAdapter

    def patched(project=None, **kwargs):
        kwargs["model"] = "fake"
        kwargs["agent_factory"] = lambda **agent_kwargs: agent
        return real(project, **kwargs)

    return mock.patch.object(agno_adapter, "AgnoAdapter", patched)


class PlanningLiveContractTests(unittest.TestCase):
    """Offline tests for the live retry and constraint contract."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.project = self.root / "project"
        code, _out, err = run_cli(
            "init", str(self.project), "--name", "Offline Contract Project"
        )
        self.assertEqual(code, 0, err)

    def test_retry_adds_canonical_heading_rule_after_bad_output(self):
        malformed = "# Retry Plan\n\n## Discovery\n"
        valid = "# Retry Plan\n\n## Phase: Discovery\n\n#### Step: Work\n"
        agent = LiveContractFakeAgent([malformed, valid])
        with patch_live_agent(agent):
            report, markdown = generate_canonical_plan(
                str(self.project),
                goal="Plan a small tool.",
                title="Retry Plan",
                constraints="Keep it small.",
                output="retry.md",
                model="fake",
                now="2027-01-01T00:00:00Z",
            )
        self.assertEqual(markdown, valid)
        self.assertEqual(len(agent.calls), 2)
        first_prompt = agent.calls[0][0][1]["content"]
        second_prompt = agent.calls[1][0][1]["content"]
        self.assertNotIn(CANONICAL_HEADING_RULE.strip(), first_prompt)
        self.assertIn(CANONICAL_HEADING_RULE.strip(), second_prompt)
        self.assertIn("Keep it small.", second_prompt)
        output_path = Path(report["output"]["file"])
        self.assertEqual(output_path.read_text(encoding="utf-8"), valid)
        decoded = decode_plan(str(self.project), input=str(output_path))
        self.assertEqual(decoded["title"], "Retry Plan")
        self.assertEqual(decoded["derivedFromOutput"], report["output"]["iri"])

    def test_retry_exhaustion_reports_attempt_count_and_last_error(self):
        malformed = "# Retry Plan\n\n## Discovery\n"
        agent = LiveContractFakeAgent([malformed, malformed])
        with patch_live_agent(agent):
            with self.assertRaises(AssertionError) as caught:
                generate_canonical_plan(
                    str(self.project),
                    goal="Plan a small tool.",
                    title="Retry Plan",
                    output="retry-fail.md",
                    model="fake",
                    attempts=2,
                    now="2027-01-01T00:00:00Z",
                )
        message = str(caught.exception)
        self.assertIn("after 2 attempts", message)
        self.assertIn("plan node heading must use", message)
        self.assertEqual(len(agent.calls), 2)


if __name__ == "__main__":
    unittest.main()
