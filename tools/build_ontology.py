#!/usr/bin/env python3
"""Build RDF/OWL, SHACL, example instances, and a SKOS scheme from design/ontology/*.md.

Run from the repository root:
    python3 tools/build_ontology.py
"""
from __future__ import annotations

import re
import shutil
from collections import defaultdict, OrderedDict
from pathlib import Path

from rdflib import BNode, Graph, Literal, Namespace, RDF, RDFS, OWL, XSD, SKOS, DCTERMS, URIRef
from rdflib.collection import Collection

ROOT = Path(__file__).resolve().parents[1]
SPEC_DIR = ROOT / "design" / "ontology"
RDF_DIR = ROOT / "rdf"
SHACL_DIR = ROOT / "rdf"  # shapes live beside module RDF files
EXAMPLES_DIR = ROOT / "examples"
SKOS_DIR = ROOT / "skos"

BASE = "https://schema.example.org/se/"
SCHEME_BASE = "https://schema.example.org/se/scheme#"
SHAPES_BASE = "https://schema.example.org/se/shacl/"

PREFIX_IRI = {
    "rdf": str(RDF),
    "rdfs": str(RDFS),
    "owl": str(OWL),
    "xsd": str(XSD),
    "skos": str(SKOS),
    "dct": str(DCTERMS),
    "sh": "http://www.w3.org/ns/shacl#",
    "prov": "http://www.w3.org/ns/prov#",
    "odrl": "http://www.w3.org/ns/odrl/2/",
    "dqv": "http://www.w3.org/ns/dqv#",
    "dcat": "http://www.w3.org/ns/dcat#",
}
EXTERNAL_PREFIXES = set(PREFIX_IRI.keys())
RDF_NS = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
SH = Namespace(PREFIX_IRI["sh"])

MODULE_FILE_NUMS = {
    "core": ["01"], "knowledge": ["02"], "source": ["03"], "taxonomy": ["04"],
    "requirement": ["05"], "domain": ["06"], "architecture": ["07"], "artifact": ["08"],
    "contract": ["09"], "composition": ["10"], "technology": ["11"], "code": ["12"],
    "data": ["13"], "auth": ["14"], "security": ["15"], "bi": ["16"], "api": ["17"],
    "event": ["18"], "ui": ["19", "20"], "interaction": ["21"], "design": ["22"],
    "accessibility": ["23"], "quality": ["24"], "test": ["25"], "deploy": ["26"],
    "runtime": ["27"], "observe": ["28"], "governance": ["29"], "license": ["30"],
    "i18n": ["31"], "lineage": ["32"], "documentation": ["33"], "human": ["34"],
    "provenance": ["35"], "agent": ["36"], "context": ["37"], "evolution": ["38"],
    "ai": ["48"], "privacy": ["49"], "identity": ["50"], "tenancy": ["51"],
    "experiment": ["52"], "reliability": ["53"], "performance": ["54"], "time": ["55"],
    "measure": ["56"], "geo": ["57"], "form": ["58"], "file": ["59"], "comm": ["60"],
    "collab": ["61"], "search": ["62"], "decision": ["63"], "formal": ["64"],
    "meta": ["65"], "delivery": ["66"], "support": ["67"], "extensibility": ["68"],
    "commerce": ["69"], "finops": ["70"], "hardware": ["71"], "os": ["72"],
    "network": ["73"], "package": ["74"], "devops": ["75"], "ops": ["76"],
    "plan": ["77"], "llm": ["78"],
}

# Resolve references where the design text used a non-canonical or missing class name.
ALIASES = {
    "artifact:Dependency": "core:Dependency",
    "artifact:Template": "core:Template",
    "bi:Entity": "data:Entity",
    "code:Artifact": "core:Artifact",
    "core:BusinessRule": "domain:BusinessRule",
    "core:Concept": "knowledge:Concept",
    "core:Rule": "knowledge:Rule",
    "data:Store": "data:DataStore",
    "design:Animation": "interaction:Animation",
    "ui:Animation": "interaction:Animation",
    "evolution:EvolutionProposal": "governance:EvolutionProposal",
    "knowledge:KnowledgeObject": "core:KnowledgeObject",
    "security:Attestation": "security:ArtifactAttestation",
}

# Classes referenced by properties or subclasses but not present in any specification table.
STUB_CLASSES = {
    "artifact:BinaryArtifact": ("core:Artifact", "Built binary artifact."),
    "code:Module": ("core:KnowledgeObject", "Code module or package unit."),
    "data:Cardinality": ("skos:Concept", "Cardinality of a relationship."),
    "data:Query": ("core:KnowledgeObject", "Query over data."),
    "domain:BusinessTransition": ("core:KnowledgeObject", "Allowed transition in a business lifecycle."),
    "ops:ServiceCatalog": ("core:KnowledgeObject", "Catalog of services offered."),
    "runtime:CircuitBreaker": ("core:KnowledgeObject", "Circuit breaker protecting a runtime call."),
    "time:ProperInterval": ("time:Interval", "Interval with distinct start and end points."),
    "ui:ComponentEvent": ("core:KnowledgeObject", "Event emitted by a UI component."),
}

DESIGN_PRIMITIVES = OrderedDict([
    ("Color", "Color definition."),
    ("ColorRole", "Semantic role for a color."),
    ("FontFamily", "Font family."),
    ("FontWeight", "Font weight."),
    ("FontSize", "Font size."),
    ("LineHeight", "Line height."),
    ("LetterSpacing", "Letter spacing."),
    ("TypographyRole", "Typography role."),
    ("Spacing", "Spacing value or token."),
    ("Border", "Border definition."),
    ("Radius", "Corner radius."),
    ("Shadow", "Shadow definition."),
    ("Elevation", "Elevation level."),
    ("Opacity", "Opacity value."),
    ("Sizing", "Sizing definition."),
    ("ZIndex", "Stacking order."),
    ("Iconography", "Iconography convention."),
    ("MotionDuration", "Motion duration."),
    ("Easing", "Easing function."),
    ("Breakpoint", "Design breakpoint."),
])

PREFIX_RE = r"([a-z][a-z0-9]*):([A-Za-z0-9_]+)"


def humanize(local: str) -> str:
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", local)
    s = s.replace("_", " ").replace("-", " ")
    return s[:1].upper() + s[1:] if s else local


def qn_iri(qn: str) -> URIRef:
    pref, local = qn.split(":", 1)
    if pref in PREFIX_IRI:
        return URIRef(PREFIX_IRI[pref] + local)
    return URIRef(BASE + pref + "#" + local)


def canon(qn: str, default_prefix: str | None = None) -> str:
    if ":" not in qn and default_prefix:
        qn = f"{default_prefix}:{qn}"
    return ALIASES.get(qn, qn)


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def split_row(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def backticked_terms(cell: str) -> list[str]:
    out = []
    for tok in re.findall(r"`([^`]+)`", cell):
        tok = tok.strip()
        for m in re.finditer(PREFIX_RE, tok):
            out.append(f"{m.group(1)}:{m.group(2)}")
    return out


def plain_terms_in_side(cell: str) -> list[str]:
    """Extract prefixed terms from a domain/range side (backticked or not)."""
    out = []
    for m in re.finditer(r"`([^`]+)`", cell):
        out.extend(f"{x.group(1)}:{x.group(2)}" for x in re.finditer(PREFIX_RE, m.group(1)))
    # backticked terms are the norm; also catch bare prefixed tokens outside backticks
    stripped = re.sub(r"`[^`]+`", "", cell)
    out.extend(f"{m.group(1)}:{m.group(2)}" for m in re.finditer(PREFIX_RE, stripped))
    return out


def unique(seq):
    seen = set()
    out = []
    for x in seq:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


class Model:
    def __init__(self):
        self.entities: dict[str, dict] = {}
        self.conflicts: list[str] = []
        self.missing_desc: list[str] = []

    def add(self, qn: str, kind: str, desc: str = "", details: dict | None = None, source: str = ""):
        qn = canon(qn)
        e = self.entities.get(qn)
        if e is None:
            e = {
                "qn": qn,
                "prefix": qn.split(":", 1)[0],
                "local": qn.split(":", 1)[1],
                "kind": kind,
                "description": (desc or "").strip(),
                "superclasses": [],
                "domains": [],
                "ranges": [],
                "types": [],
                "inverses": [],
                "subproperties": [],
                "symmetric": False,
                "source": source,
                "example_generated": False,
            }
            self.entities[qn] = e
        else:
            if e["kind"] != kind:
                # same term may appear in a secondary table; keep class > property > individual preference
                priority = {"class": 3, "object": 2, "datatype": 2, "property": 2, "individual": 1}
                if priority.get(kind, 0) > priority.get(e["kind"], 0):
                    e["kind"] = kind
                self.conflicts.append(f"kind conflict for {qn}: {e['kind']} vs {kind} ({source})")
            if not e["description"] and desc:
                e["description"] = desc.strip()
        if details:
            for key in ("superclasses", "domains", "ranges", "types", "inverses", "subproperties"):
                vals = details.get(key, [])
                e[key] = unique(e[key] + [canon(v) for v in vals])
            if details.get("symmetric"):
                e["symmetric"] = True
        return e


def parse_notes(notes: str, module_prefix: str):
    inverses, subprops = [], []
    # owl:inverseOf core:refines
    for m in re.finditer(r"owl:inverseOf\s+([a-z][a-z0-9]*):([A-Za-z0-9_]+)", notes):
        inverses.append(f"{m.group(1)}:{m.group(2)}")
    # Inverse `core:realizes` / inverse of `implementedBy`
    for m in re.finditer(r"inverse(?:\s+of)?\s+`((?:[a-z][a-z0-9]*:)?[A-Za-z0-9_]+)`", notes, re.I):
        inverses.append(canon(m.group(1), module_prefix))
    # Subproperty of `core:composedOf` / rdfs:subPropertyOf prov:wasDerivedFrom
    for m in re.finditer(r"(?:subproperty\s+of|subPropertyOf)\s+`?((?:[a-z][a-z0-9]*:)?[A-Za-z0-9_]+)`?", notes, re.I):
        subprops.append(canon(m.group(1), module_prefix))
    return unique(inverses), unique(subprops)


def parse_tables(path: Path):
    lines = read_text(path).split("\n")
    section = ""
    tables = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("#"):
            section = line.lstrip("#").strip()
        if line.startswith("|") and i + 1 < len(lines) and re.match(r"^\|\s*-", lines[i + 1]):
            header = split_row(line)
            rows = []
            j = i + 2
            while j < len(lines) and lines[j].startswith("|"):
                rows.append(split_row(lines[j]))
                j += 1
            tables.append((section, header, rows))
            i = j
            continue
        i += 1
    return tables


def line_terms_after(path: Path, needle: str, default_prefix: str) -> list[str]:
    lines = read_text(path).split("\n")
    for idx, line in enumerate(lines):
        if needle.lower() in line.lower():
            # search current line then subsequent non-empty lines
            candidates = [line] + [l for l in lines[idx + 1: idx + 6] if l.strip()]
            for cand in candidates:
                if "`" in cand:
                    toks = re.findall(r"`([^`]+)`", cand)
                    terms = []
                    for tok in toks:
                        tok = re.sub(r"\s*\([^)]*\)", "", tok.strip())
                        m = re.match(r"^(?:([a-z][a-z0-9]*):)?([A-Za-z][A-Za-z0-9_]*)$", tok)
                        if m:
                            pref = m.group(1) or default_prefix
                            terms.append(f"{pref}:{m.group(2)}")
                    if terms:
                        return terms
    return []


def bullet_groups_after(path: Path, needle: str, default_prefix: str) -> list[tuple[str, list[str]]]:
    lines = read_text(path).split("\n")
    start = None
    for idx, line in enumerate(lines):
        if needle.lower() in line.lower():
            start = idx
            break
    if start is None:
        return []
    groups = []
    for line in lines[start + 1:]:
        m = re.match(r"^- \*\*([^*]+):\*\*\s*(.*)$", line.strip())
        if m:
            group = m.group(1).strip()
            terms = []
            for tok in re.findall(r"`([^`]+)`", m.group(2)):
                tm = re.match(r"^(?:([a-z][a-z0-9]*):)?([A-Za-z][A-Za-z0-9_]*)$", tok.strip())
                if tm:
                    pref = tm.group(1) or default_prefix
                    terms.append(f"{pref}:{tm.group(2)}")
            groups.append((group, terms))
        elif line.startswith("#"):
            break
        elif line.startswith("-"):
            continue
        elif line.strip() == "":
            continue
        elif groups:
            break
    return groups


def parse_spec():
    model = Model()

    # File -> default module prefix (for property tables without a Type column)
    file_prefix = {}
    for prefix, nums in MODULE_FILE_NUMS.items():
        for num in nums:
            matches = sorted(SPEC_DIR.glob(f"{num}-*.md"))
            assert matches, f"missing spec file for {prefix} {num}"
            file_prefix[matches[0].name] = prefix

    # parse tables in all module files
    for fn in sorted(file_prefix):
        prefix = file_prefix[fn]
        path = SPEC_DIR / fn
        for section, header, rows in parse_tables(path):
            h0 = header[0] if header else ""
            # Class tables
            if h0 == "Term" and "Subclass of" in header:
                sup_i = header.index("Subclass of")
                desc_i = header.index("Description") if "Description" in header else len(header) - 1
                for r in rows:
                    if len(r) <= max(0, sup_i, desc_i):
                        continue
                    terms = re.findall(r"`([a-z][a-z0-9]*:[A-Za-z0-9_]+)`", r[0])
                    if not terms:
                        continue
                    supers = [canon(x, prefix) for x in backticked_terms(r[sup_i])]
                    model.add(terms[0], "class", r[desc_i], {"superclasses": supers}, f"{fn}:{section}")
                continue
            if h0 == "Category" and len(header) > 1 and header[1] == "Term":
                sup_i = header.index("Subclass of")
                desc_i = header.index("Description")
                for r in rows:
                    if len(r) <= max(1, sup_i, desc_i):
                        continue
                    m = re.search(r"`([a-z][a-z0-9]*:[A-Za-z0-9_]+)`", r[1])
                    if not m:
                        continue
                    supers = [canon(x, prefix) for x in backticked_terms(r[sup_i])]
                    model.add(m.group(1), "class", r[desc_i], {"superclasses": supers}, f"{fn}:{section}")
                continue

            # Property tables with Type column
            if h0 == "Term" and "Type" in header and any("Domain" in h for h in header):
                type_i = header.index("Type")
                dr_i = next(i for i, h in enumerate(header) if "Domain" in h)
                desc_i = len(header) - 1
                for r in rows:
                    if len(r) <= max(1, type_i, dr_i, desc_i):
                        continue
                    m = re.search(r"`([a-z][a-z0-9]*:[A-Za-z0-9_]+)`", r[0])
                    if not m:
                        continue
                    qn = m.group(1)
                    tval = r[type_i].strip()
                    tl = tval.lower()
                    dr = r[dr_i]
                    desc = r[desc_i].strip()
                    if "→" in dr:
                        left, right = dr.split("→", 1)
                        domains = [canon(x, prefix) for x in plain_terms_in_side(left)]
                        ranges = [canon(x, prefix) for x in plain_terms_in_side(right)]
                    else:
                        domains, ranges = [], []
                    if tl == "class":
                        supers = domains or [canon(x, prefix) for x in plain_terms_in_side(dr)]
                        model.add(qn, "class", desc, {"superclasses": supers}, f"{fn}:{section}")
                        continue
                    if "symmetric" in tl:
                        kind, symmetric = "object", True
                    elif tl.startswith("datatype") and "object" in tl:
                        kind, symmetric = "property", False
                    elif tl.startswith("datatype"):
                        kind, symmetric = "datatype", False
                    else:
                        kind, symmetric = "object" if "object" in tl or tl == "" else "property", False
                    inverses, subprops = parse_notes(desc if "notes" in header[-1].lower() else "", prefix)
                    if not ("notes" in header[-1].lower()):
                        inverses += []
                    # also parse inverse/subproperty notes from the description cell for all tables
                    inv2, sub2 = parse_notes(desc, prefix)
                    inverses = unique(inverses + inv2)
                    subprops = unique(subprops + sub2)
                    model.add(qn, kind, desc, {
                        "domains": domains, "ranges": ranges, "inverses": inverses,
                        "subproperties": subprops, "symmetric": symmetric,
                    }, f"{fn}:{section}")
                continue

            # Property tables without Type column
            if h0 == "Term" and any("Domain" in h for h in header) and len(header) >= 3:
                dr_i = next(i for i, h in enumerate(header) if "Domain" in h)
                desc_i = len(header) - 1
                kind = "datatype" if "datatype" in section.lower() else "object"
                for r in rows:
                    if len(r) <= max(dr_i, desc_i):
                        continue
                    m = re.search(r"`([a-z][a-z0-9]*:[A-Za-z0-9_]+)`", r[0])
                    if not m:
                        continue
                    qn = m.group(1)
                    dr = r[dr_i]
                    if "→" in dr:
                        left, right = dr.split("→", 1)
                        domains = [canon(x, prefix) for x in plain_terms_in_side(left)]
                        ranges = [canon(x, prefix) for x in plain_terms_in_side(right)]
                    else:
                        domains, ranges = [], []
                    desc = r[desc_i].strip()
                    inverses, subprops = parse_notes(desc, prefix)
                    model.add(qn, kind, desc, {
                        "domains": domains, "ranges": ranges, "inverses": inverses,
                        "subproperties": subprops,
                    }, f"{fn}:{section}")
                continue

            # Individual tables
            if h0 in ("Individual", "Dimension individual"):
                if "Dimension" in h0:
                    types = ["skos:Concept"]
                elif "Example measurement" in " ".join(header):
                    types = ["quality:QualityAttribute"]
                elif "Maturity" in section:
                    types = ["governance:MaturityLevel"]
                elif "Abstraction" in section:
                    types = ["core:AbstractionLevel"]
                else:
                    types = ["skos:Concept"]
                for r in rows:
                    if len(r) < 2:
                        continue
                    m = re.search(r"`([a-z][a-z0-9]*:[A-Za-z0-9_]+)`", r[0])
                    if not m:
                        continue
                    model.add(m.group(1), "individual", r[-1], {"types": types}, f"{fn}:{section}")
                continue

            # Taxonomy scheme individuals
            if h0 == "Scheme IRI":
                for r in rows:
                    if len(r) < 2:
                        continue
                    m = re.search(r"`([a-z][a-z0-9]*:[A-Za-z0-9_]+)`", r[0])
                    if not m:
                        continue
                    model.add(m.group(1), "individual", r[1], {"types": ["taxonomy:ConceptScheme"]}, f"{fn}:{section}")
                continue

            # Temporal data table (Term | Type | Meaning)
            if h0 == "Term" and "Type" in header and "Domain" not in header and "Meaning" in header:
                for r in rows:
                    if len(r) < 3:
                        continue
                    m = re.search(r"`([a-z][a-z0-9]*:[A-Za-z0-9_]+)`", r[0])
                    if not m:
                        continue
                    qn, typ, desc = m.group(1), r[1].strip(), r[2].strip()
                    tl = typ.lower()
                    if tl == "class" or qn.endswith(":changeEvent"):
                        model.add(qn, "class", desc, {"superclasses": ["core:KnowledgeObject"]}, f"{fn}:{section}")
                    elif tl == "class/property":
                        model.add(qn, "object", desc, {
                            "domains": ["data:Entity"], "ranges": ["data:HistoryRecord"],
                        }, f"{fn}:{section}")
                    else:
                        local = qn.split(":")[1]
                        if local in ("validTime", "transactionTime"):
                            model.add(qn, "object", desc, {
                                "domains": ["data:Entity"], "ranges": ["time:Interval"],
                            }, f"{fn}:{section}")
                        else:
                            model.add(qn, "datatype", desc, {
                                "domains": ["data:Entity"], "ranges": ["xsd:dateTime"],
                            }, f"{fn}:{section}")
                continue

            # Design primitives table (Kind | Terms)
            if h0 == "Kind" and len(header) > 1 and header[1] == "Terms":
                continue
        # end tables

    # ---------- prose individuals ----------
    def add_prose(fn, needle, default_prefix, types, desc_template, only_prefix=None):
        terms = line_terms_after(SPEC_DIR / fn, needle, default_prefix)
        for qn in terms:
            if only_prefix and not qn.startswith(only_prefix + ":"):
                continue
            qn = canon(qn, default_prefix)
            existing = model.entities.get(qn)
            if existing and existing["kind"] != "individual":
                continue
            label = humanize(qn.split(":", 1)[1])
            desc = desc_template.format(label=label, qn=qn)
            model.add(qn, "individual", desc, {"types": types}, f"{fn}:prose")

    add_prose("03-source.md", "Source authority individuals", "source", ["source:SourceAuthority"],
              "Source authority category: {label}.")
    add_prose("04-taxonomy.md", "Engineering domain individuals include", "core", ["core:EngineeringDomain"],
              "Engineering domain: {label}.")
    add_prose("05-requirement.md", "Priority individuals include", "requirement", ["requirement:PriorityLevel"],
              "Requirement priority level: {label}.")
    add_prose("07-architecture.md", "Architecture pattern individuals", "architecture",
              ["architecture:ArchitecturePattern"], "Architecture pattern: {label}.")
    add_prose("13-data.md", "14.6 Cardinality and state individuals", "data", ["data:Cardinality"],
              "Data relationship cardinality: {label}.")
    add_prose("13-data.md", "Data classification individuals:", "data", ["skos:Concept"],
              "Data classification: {label}.")
    add_prose("15-security.md", "STRIDE individuals:", "security", ["security:StrideCategory"],
              "STRIDE threat category: {label}.")
    add_prose("17-api.md", "Schema evolution individuals:", "api", ["api:SchemaCompatibility"],
              "API schema compatibility kind: {label}.")
    add_prose("19-ui.md", "20.4 Navigation pattern individuals", "ui", ["skos:Concept"],
              "UI navigation pattern: {label}.")
    add_prose("21-interaction.md", "22.4 Example state machine", "interaction", [], "")  # no-op
    add_prose("22-design.md", "23.3 Semantic token roles", "design", ["skos:Concept"],
              "Semantic token role: {label}.")
    add_prose("22-design.md", "23.4 Visual states", "design", ["design:VisualState"],
              "Visual state: {label}.")
    add_prose("25-test.md", "Coverage kind individuals:", "test", ["test:CoverageKind"],
              "Test coverage kind: {label}.")
    add_prose("29-governance.md", "29.2 Lifecycle states", "governance", ["governance:LifecycleState"],
              "Lifecycle state: {label}.")
    add_prose("29-governance.md", "maturity dimensions:", "governance", ["governance:MaturityDimension"],
              "Maturity dimension: {label}.")
    add_prose("37-context.md", "37.4 Transcript operations", "context", ["skos:Concept"],
              "Transcript operation: {label}.")
    add_prose("74-package.md", "Package category individuals", "package", ["package:PackageCategory"],
              "Package category: {label}.")

    # Explicit properties stated in prose in 13-data §14.7
    data_prose_props = [
        ("data:dataClassification", "object", ["data:Entity", "data:Attribute"], ["skos:Concept"], "Data classification of an entity or attribute."),
        ("data:containsPII", "datatype", ["data:Entity", "data:Attribute"], ["xsd:boolean"], "Indicates that data contains personal information."),
        ("data:encryptionAtRestRequired", "datatype", ["data:Entity"], ["xsd:boolean"], "Encryption at rest requirement."),
        ("data:encryptionInTransitRequired", "datatype", ["data:Entity"], ["xsd:boolean"], "Encryption in transit requirement."),
        ("data:dataResidency", "property", ["data:Entity"], ["xsd:string", "i18n:Locale"], "Required data residency region."),
        ("data:retentionPeriod", "datatype", ["data:Entity"], ["xsd:duration"], "Retention period for data."),
        ("data:rowLevelSecurityPolicy", "object", ["data:Entity", "data:Table"], ["auth:Policy"], "Row-level security policy."),
        ("data:transactionIsolation", "datatype", ["data:DataStore"], ["xsd:string"], "Transaction isolation level."),
        ("data:auditEnabled", "datatype", ["data:Entity"], ["xsd:boolean"], "Audit history enabled flag."),
        ("data:owner", "object", ["data:Entity"], ["prov:Agent"], "Owner of a data entity."),
    ]
    for qn, kind, doms, rngs, desc in data_prose_props:
        if qn not in model.entities:
            model.add(qn, kind, desc, {"domains": doms, "ranges": rngs}, "13-data.md:14.7 prose")

    # UI component taxonomy bullets -> component classes by group
    component_groups = {
        "Primitive": "ui:PrimitiveComponent", "Input": "ui:InputComponent",
        "Collection": "ui:CollectionComponent", "Detail": "ui:DetailComponent",
        "Navigation": "ui:NavigationComponent", "Overlay": "ui:OverlayComponent",
        "Analytical": "ui:AnalyticalComponent", "Relationship": "ui:RelationshipComponent",
        "Real-time": "ui:RealTimeComponent",
    }
    for group, terms in bullet_groups_after(SPEC_DIR / "19-ui.md", "**Component taxonomy individuals**", "ui"):
        tcls = component_groups.get(group, "ui:Component")
        for qn in terms:
            label = humanize(qn.split(":", 1)[1])
            model.add(qn, "individual",
                      f"UI {group.lower()} component: {label}.",
                      {"types": [tcls]}, "19-ui.md:components")

    for group, terms in bullet_groups_after(SPEC_DIR / "19-ui.md", "20.3 View families", "ui"):
        for qn in terms:
            label = humanize(qn.split(":", 1)[1])
            model.add(qn, "individual",
                      f"UI view family ({group}): {label}.",
                      {"types": ["ui:ViewFamily"]}, "19-ui.md:view-families")

    for group, terms in bullet_groups_after(SPEC_DIR / "21-interaction.md", "22.2 Interaction pattern individuals", "interaction"):
        for qn in terms:
            label = humanize(qn.split(":", 1)[1])
            model.add(qn, "individual",
                      f"Interaction pattern ({group}): {label}.",
                      {"types": ["interaction:InteractionPattern"]}, "21-interaction.md:patterns")

    # Design primitives classes
    for local, desc in DESIGN_PRIMITIVES.items():
        qn = f"design:{local}"
        if qn not in model.entities:
            model.add(qn, "class", desc, {"superclasses": ["core:KnowledgeObject"]}, "22-design.md:primitives")

    # Stub classes for referenced concepts missing from the tables
    for qn, (sup, desc) in STUB_CLASSES.items():
        if qn not in model.entities:
            model.add(qn, "class", desc, {"superclasses": [sup]}, "inferred")

    # Ensure a description for every entity (short fallback)
    for qn, e in model.entities.items():
        if not e["description"]:
            e["description"] = f"{humanize(e['local'])}."
            model.missing_desc.append(qn)

    return model, file_prefix


def ancestors_closure(model: Model):
    cls_supers = {}
    for qn, e in model.entities.items():
        if e["kind"] == "class":
            cls_supers[qn] = [s for s in e["superclasses"] if s in model.entities and model.entities[s]["kind"] == "class"]
    cache = {}

    def get(qn):
        if qn in cache:
            return cache[qn]
        seen = set()
        stack = [qn]
        while stack:
            cur = stack.pop()
            if cur in seen:
                continue
            seen.add(cur)
            if cur in cls_supers:
                stack.extend(cls_supers[cur])
        cache[qn] = seen
        return seen
    return get


# ---------------- SHACL specification shapes (section 41) ----------------
SPEC_SHAPES = [
    ("ComponentTemplateShape", "artifact:ComponentTemplate", [
        ("core:hasInterface", "class", "core:Interface"),
        ("core:providesCapability", "class", "core:Capability"),
        ("artifact:hasImplementation", "class", "core:Implementation"),
    ]),
    ("ModuleTemplateShape", "artifact:ModuleTemplate", [
        ("core:hasDependency", "class", "core:Dependency"),
    ]),
    ("DataEntityShape", "data:Entity", [
        ("data:hasAttribute", "class", "data:Attribute"),
        ("core:name", "datatype", "xsd:string"),
    ]),
    ("RelationshipShape", "data:Relationship", [
        ("data:sourceEntity", "class", "data:Entity"),
        ("data:targetEntity", "class", "data:Entity"),
        ("data:cardinality", "class", "data:Cardinality"),
    ]),
    ("AuthorizationPolicyShape", "auth:Policy", [
        ("auth:appliesTo", "class", "auth:Resource"),
        ("auth:requiresPermission", "class", "auth:Permission"),
        ("auth:requiresCondition", "class", "auth:Condition"),
    ]),
    ("MetricShape", "bi:Metric", [
        ("bi:hasDefinition", "class", "bi:MetricDefinition"),
        ("bi:measures", "class", "data:Attribute"),
        ("bi:aggregation", "class", "bi:Aggregation"),
    ]),
    ("ViewTemplateShape", "ui:ViewTemplate", [
        ("ui:representsEntity", "class", "data:Entity"),
        ("ui:usesLayout", "class", "ui:Layout"),
    ]),
    ("ViewShape", "ui:View", [
        ("ui:representsEntity", "class", "data:Entity"),
        ("ui:usesLayout", "class", "ui:Layout"),
    ]),
    ("InteractionShape", "interaction:InteractionPattern", [
        ("interaction:hasInitialState", "class", "interaction:State"),
        ("interaction:hasState", "class", "interaction:State"),
        ("interaction:hasTransition", "class", "interaction:Transition"),
    ]),
    ("CompositionShape", "composition:Composition", [
        ("composition:hasConnection", "class", "composition:Connection"),
    ]),
    ("ConnectionEndpointShape", "composition:Connection", [
        ("composition:sourceComponent", "class", "core:Artifact"),
        ("composition:sourcePort", "class", "core:Port"),
        ("composition:targetComponent", "class", "core:Artifact"),
        ("composition:targetPort", "class", "core:Port"),
        ("composition:dataContract", "class", "contract:DataContract"),
    ]),
    ("VerifiedImplementationShape", "core:Implementation", [
        ("core:verifiedBy", "class", "test:VerificationEvidence"),
    ]),
    ("ContractShape", "contract:Contract", [
        ("contract:inputPort", "class", "contract:InputPort"),
        ("contract:outputPort", "class", "contract:OutputPort"),
        ("contract:contractVersion", "class", "core:Version"),
    ]),
    ("SourceShape", "source:Source", [
        ("source:sourceURL", "datatype", "xsd:anyURI"),
        ("source:authorityLevel", "class", "source:SourceAuthority"),
        ("source:retrievedAt", "datatype", "xsd:dateTime"),
    ]),
    ("RequirementShape", "requirement:Requirement", [
        ("requirement:hasAcceptanceCriterion", "class", "requirement:AcceptanceCriterion"),
        ("requirement:verificationMethod", "class", "test:VerificationMethod"),
    ]),
    ("RecipeShape", "composition:CompositionRecipe", [
        ("composition:hasRecipeStep", "class", "composition:CompositionStep"),
        ("composition:requiresArtifact", "class", "core:Artifact"),
        ("composition:requiresVerification", "class", "test:TestSuite"),
    ]),
    ("TestEvidenceShape", "test:VerificationEvidence", [
        ("test:artifactVersion", "class", "core:Version"),
        ("test:testedConfiguration", "class", "test:TestedConfiguration"),
        ("test:actualOutcome", "datatype", "rdf:langString"),
        ("test:timestamp", "datatype", "xsd:dateTime"),
    ]),
    ("DesignTokenShape", "design:DesignToken", [
        ("design:tokenValue", "datatype", "xsd:string"),
        ("design:tokenType", "datatype", "xsd:string"),
    ]),
    ("AccessibilityComponentShape", "ui:Component", [
        ("ui:hasAccessibilityContract", "class", "accessibility:AccessibilityRequirement"),
        ("accessibility:implementsSemanticRole", "class", "accessibility:SemanticRole"),
    ]),
    ("EventTypeShape", "event:EventType", [
        ("event:hasSchema", "class", "event:EventSchema"),
        ("event:producedBy", "class", "event:EventProducer"),
        ("event:eventVersion", "class", "core:Version"),
    ]),
    ("AgentRoleShape", "agent:Role", [
        ("agent:inputContract", "class", "agent:RoleContract"),
        ("agent:outputContract", "class", "agent:RoleContract"),
        ("agent:hasVersion", "class", "agent:RoleVersion"),
    ]),
    ("ContextPackageShape", "context:ContextPackage", [
        ("context:tokenBudget", "datatype", "xsd:integer"),
        ("context:targetRole", "class", "agent:Role"),
        ("context:sourceVersions", "class", "core:Version"),
        ("context:expiresAt", "datatype", "xsd:dateTime"),
    ]),
    ("SecurityRequirementShape", "security:SecurityRequirement", [
        ("requirement:verificationMethod", "class", "test:VerificationMethod"),
        ("requirement:acceptanceMethod", "datatype", "xsd:string"),
    ]),
    ("PlanningProblemShape", "plan:PlanningProblem", [
        ("plan:domain", "class", "plan:Domain"),
    ]),
    ("DurativeActionShape", "plan:DurativeAction", [
        ("plan:duration", "class", "plan:Expression"),
    ]),
    ("ConditionShape", "plan:Condition", [
        ("plan:expression", "class", "plan:Expression"),
    ]),
    ("EffectShape", "plan:Effect", [
        ("plan:expression", "class", "plan:Expression"),
    ]),
    ("MethodShape", "plan:Method", [
        ("plan:task", "class", "plan:Task"),
    ]),
    ("PlanResultShape", "plan:PlanResult", [
        ("plan:problem", "class", "plan:PlanningProblem"),
        ("plan:run", "class", "plan:PlanningRun"),
    ]),
    ("PlanActionShape", "plan:PlanAction", [
        ("plan:action", "class", "plan:Action"),
    ]),
    ("PlanShape", "plan:Plan", [
        ("plan:children", "class", "rdf:List"),
    ]),
]


DATATYPE_TOKENS = {"rdf:langString", "rdf:HTML", "rdf:XMLLiteral", "rdf:JSON", "rdfs:Literal"}


def is_datatype_token(qn: str) -> bool:
    return qn.startswith("xsd:") or qn in DATATYPE_TOKENS


def shape_branches_for_property(e: dict):
    """Return list of ('class'|'datatype', qname) branches for a property's range."""
    branches = []
    for r in e["ranges"]:
        if is_datatype_token(r):
            branches.append(("datatype", r))
        else:
            branches.append(("class", r))
    return branches


def literal_for(dt: str):
    if dt == "rdf:langString":
        return Literal("Example text", lang="en")
    mapping = {
        "xsd:string": Literal("example", datatype=XSD.string),
        "xsd:integer": Literal(1, datatype=XSD.integer),
        "xsd:decimal": Literal("0.5", datatype=XSD.decimal),
        "xsd:boolean": Literal(True),
        "xsd:dateTime": Literal("2026-01-01T00:00:00Z", datatype=XSD.dateTime),
        "xsd:date": Literal("2026-01-01", datatype=XSD.date),
        "xsd:anyURI": Literal("https://example.org/resource", datatype=XSD.anyURI),
        "xsd:duration": Literal("PT1H", datatype=XSD.duration),
    }
    if dt in mapping:
        return mapping[dt]
    if dt == "rdfs:Literal":
        return Literal("example")
    return Literal("example", datatype=XSD.string)


def bind_common(g: Graph, module_prefix: str | None = None):
    for pref, iri in PREFIX_IRI.items():
        g.bind(pref, Namespace(iri))
    if module_prefix:
        g.bind(module_prefix, Namespace(BASE + module_prefix + "#"))


def write_rdf(model: Model, registry):
    if RDF_DIR.exists():
        shutil.rmtree(RDF_DIR)
    if SHACL_DIR.exists():
        pass
    lines = []
    # order by registry
    order = list(registry.keys())
    for pref in order:
        mod_entities = [e for e in model.entities.values() if e["prefix"] == pref]
        classes = sorted([e for e in mod_entities if e["kind"] == "class"], key=lambda x: x["local"])
        objects = sorted([e for e in mod_entities if e["kind"] == "object"], key=lambda x: x["local"])
        datatypes = sorted([e for e in mod_entities if e["kind"] == "datatype"], key=lambda x: x["local"])
        generics = sorted([e for e in mod_entities if e["kind"] == "property"], key=lambda x: x["local"])
        individuals = sorted([e for e in mod_entities if e["kind"] == "individual"], key=lambda x: x["local"])
        mod_dir = RDF_DIR / pref
        mod_dir.mkdir(parents=True, exist_ok=True)
        onto_iri = URIRef(BASE + pref)

        # Determine imports from cross-module references
        imports = set()
        cur_idx = order.index(pref)
        for e in mod_entities:
            refs = list(e["superclasses"]) + list(e["domains"]) + list(e["ranges"]) + list(e["types"]) + list(e["inverses"]) + list(e["subproperties"])
            for r in refs:
                rp = r.split(":", 1)[0]
                # import only earlier modules so the OWL import graph stays acyclic
                if rp in order and rp != pref and order.index(rp) < cur_idx:
                    imports.add(rp)
        if pref != "core" and order.index("core") < cur_idx:
            imports.add("core")
        imports = sorted(imports, key=lambda p: order.index(p))

        # classes file
        g = Graph(); bind_common(g, pref)
        for e in classes:
            s = qn_iri(e["qn"])
            g.add((s, RDF.type, OWL.Class))
            g.add((s, RDFS.label, Literal(humanize(e["local"]), lang="en")))
            g.add((s, RDFS.comment, Literal(e["description"], lang="en")))
            g.add((s, RDFS.isDefinedBy, onto_iri))
            for sup in e["superclasses"]:
                g.add((s, RDFS.subClassOf, qn_iri(canon(sup))))
        g.serialize(destination=mod_dir / "classes.ttl", format="turtle")

        # object properties
        g = Graph(); bind_common(g, pref)
        for e in objects:
            s = qn_iri(e["qn"])
            g.add((s, RDF.type, OWL.ObjectProperty))
            if e["symmetric"]:
                g.add((s, RDF.type, OWL.SymmetricProperty))
            g.add((s, RDFS.label, Literal(humanize(e["local"]), lang="en")))
            g.add((s, RDFS.comment, Literal(e["description"], lang="en")))
            g.add((s, RDFS.isDefinedBy, onto_iri))
            _add_domain_range(g, s, e, pref, class_terms=True)
            for inv in e["inverses"]:
                g.add((s, OWL.inverseOf, qn_iri(canon(inv))))
            for sp in e["subproperties"]:
                g.add((s, RDFS.subPropertyOf, qn_iri(canon(sp))))
        g.serialize(destination=mod_dir / "object-properties.ttl", format="turtle")

        # datatype properties
        g = Graph(); bind_common(g, pref)
        for e in datatypes:
            s = qn_iri(e["qn"])
            g.add((s, RDF.type, OWL.DatatypeProperty))
            g.add((s, RDFS.label, Literal(humanize(e["local"]), lang="en")))
            g.add((s, RDFS.comment, Literal(e["description"], lang="en")))
            g.add((s, RDFS.isDefinedBy, onto_iri))
            _add_domain_range(g, s, e, pref, class_terms=False)
            for inv in e["inverses"]:
                g.add((s, OWL.inverseOf, qn_iri(canon(inv))))
            for sp in e["subproperties"]:
                g.add((s, RDFS.subPropertyOf, qn_iri(canon(sp))))
        g.serialize(destination=mod_dir / "datatype-properties.ttl", format="turtle")

        # generic/mixed properties
        g = Graph(); bind_common(g, pref)
        for e in generics:
            s = qn_iri(e["qn"])
            g.add((s, RDF.type, RDF.Property))
            g.add((s, RDFS.label, Literal(humanize(e["local"]), lang="en")))
            g.add((s, RDFS.comment, Literal(e["description"], lang="en")))
            g.add((s, RDFS.isDefinedBy, onto_iri))
            # domains are classes; ranges are mixed and intentionally not constrained in OWL
            if len(e["domains"]) == 1:
                g.add((s, RDFS.domain, qn_iri(canon(e["domains"][0]))))
            elif len(e["domains"]) > 1:
                b = BNode(); g.add((b, RDF.type, OWL.Class))
                Collection(g, b, [qn_iri(canon(d)) for d in e["domains"]])
                g.add((s, RDFS.domain, b))
            for inv in e["inverses"]:
                g.add((s, OWL.inverseOf, qn_iri(canon(inv))))
            for sp in e["subproperties"]:
                g.add((s, RDFS.subPropertyOf, qn_iri(canon(sp))))
        g.serialize(destination=mod_dir / "generated-properties.ttl", format="turtle")

        # individuals
        g = Graph(); bind_common(g, pref)
        for e in individuals:
            s = qn_iri(e["qn"])
            g.add((s, RDF.type, OWL.NamedIndividual))
            g.add((s, RDFS.label, Literal(humanize(e["local"]), lang="en")))
            g.add((s, RDFS.comment, Literal(e["description"], lang="en")))
            g.add((s, RDFS.isDefinedBy, onto_iri))
            for t in e["types"]:
                g.add((s, RDF.type, qn_iri(canon(t))))
        g.serialize(destination=mod_dir / "individuals.ttl", format="turtle")

        # ontology header
        title, responsibility, purpose = registry[pref]
        g = Graph(); bind_common(g, pref)
        onto = qn_iri(f"{pref}:Ontology") if False else onto_iri
        g.add((onto, RDF.type, OWL.Ontology))
        g.add((onto, DCTERMS.title, Literal(title, lang="en")))
        g.add((onto, DCTERMS.description, Literal(purpose, lang="en")))
        g.add((onto, RDFS.label, Literal(title, lang="en")))
        g.add((onto, RDFS.comment, Literal(purpose, lang="en")))
        g.add((onto, OWL.versionInfo, Literal("1.0.0")))
        g.add((onto, OWL.versionIRI, URIRef(BASE + pref + "/1.0.0")))
        for imp in imports:
            g.add((onto, OWL.imports, URIRef(BASE + imp)))
        g.serialize(destination=mod_dir / "ontology.ttl", format="turtle")

        # SHACL: classes
        shapes_ns = SHAPES_BASE + pref + "#"
        g = Graph(); bind_common(g, pref); g.bind("sh", Namespace(PREFIX_IRI["sh"])); g.bind("shape", Namespace(shapes_ns))
        for e in classes:
            shape = URIRef(shapes_ns + e["local"] + "Shape")
            g.add((shape, RDF.type, SH.NodeShape))
            g.add((shape, SH.targetClass, qn_iri(e["qn"])))
            g.add((shape, RDFS.label, Literal(f"{humanize(e['local'])} class shape", lang="en")))
            g.add((shape, RDFS.comment, Literal(f"Checks label and description on {e['qn']} instances.", lang="en")))
            for path in (RDFS.label, RDFS.comment):
                ps = BNode()
                g.add((shape, SH.property, ps))
                g.add((ps, SH.path, path))
                g.add((ps, SH.minCount, Literal(1)))
                g.add((ps, SH.nodeKind, SH.Literal))
                g.add((ps, SH.message, Literal(f"Every {e['qn']} instance needs a {path.split('#')[-1]}.", lang="en")))
        # spec shapes assigned to this module by target class prefix
        for name, target, constraints in SPEC_SHAPES:
            tp = target.split(":", 1)[0]
            if tp != pref:
                continue
            if target not in model.entities:
                continue
            shape = URIRef(shapes_ns + "Spec" + name)
            g.add((shape, RDF.type, SH.NodeShape))
            g.add((shape, SH.targetClass, qn_iri(target)))
            g.add((shape, RDFS.label, Literal(name, lang="en")))
            g.add((shape, RDFS.comment, Literal(f"Specification shape for {target}.", lang="en")))
            for pth, kind, tgt in constraints:
                ps = BNode()
                g.add((shape, SH.property, ps))
                g.add((ps, SH.path, qn_iri(pth)))
                g.add((ps, SH.minCount, Literal(1)))
                if kind == "class":
                    g.add((ps, SH["class"], qn_iri(tgt)))
                else:
                    g.add((ps, SH.datatype, qn_iri(tgt)))
                g.add((ps, SH.message, Literal(f"{target} requires {pth}.", lang="en")))
        g.serialize(destination=mod_dir / "classes.shapes.ttl", format="turtle")

        # SHACL: object properties
        g = Graph(); bind_common(g, pref); g.bind("sh", Namespace(PREFIX_IRI["sh"])); g.bind("shape", Namespace(shapes_ns))
        for e in objects:
            _write_property_shape(g, shapes_ns, e, "PropertyShape")
        g.serialize(destination=mod_dir / "object-properties.shapes.ttl", format="turtle")

        # SHACL: datatype properties
        g = Graph(); bind_common(g, pref); g.bind("sh", Namespace(PREFIX_IRI["sh"])); g.bind("shape", Namespace(shapes_ns))
        for e in datatypes:
            _write_property_shape(g, shapes_ns, e, "PropertyShape")
        g.serialize(destination=mod_dir / "datatype-properties.shapes.ttl", format="turtle")

        # SHACL: generic properties
        g = Graph(); bind_common(g, pref); g.bind("sh", Namespace(PREFIX_IRI["sh"])); g.bind("shape", Namespace(shapes_ns))
        for e in generics:
            _write_property_shape(g, shapes_ns, e, "PropertyShape")
        g.serialize(destination=mod_dir / "generated-properties.shapes.ttl", format="turtle")

        # SHACL: individuals (one shape per individual type)
        g = Graph(); bind_common(g, pref); g.bind("sh", Namespace(PREFIX_IRI["sh"])); g.bind("shape", Namespace(shapes_ns))
        ind_types = sorted({t for e in individuals for t in e["types"]})
        for t in ind_types:
            tq = canon(t)
            shape = URIRef(shapes_ns + tq.split(":", 1)[1] + "IndividualShape")
            g.add((shape, RDF.type, SH.NodeShape))
            g.add((shape, SH.targetClass, qn_iri(tq)))
            g.add((shape, RDFS.label, Literal(f"{humanize(tq.split(':')[1])} individual shape", lang="en")))
            g.add((shape, RDFS.comment, Literal(f"Checks label and description on {tq} individuals.", lang="en")))
            for path in (RDFS.label, RDFS.comment):
                ps = BNode()
                g.add((shape, SH.property, ps))
                g.add((ps, SH.path, path))
                g.add((ps, SH.minCount, Literal(1)))
                g.add((ps, SH.nodeKind, SH.Literal))
        g.serialize(destination=mod_dir / "individuals.shapes.ttl", format="turtle")

        lines.append(f"{pref}: {len(classes)} classes, {len(objects)} object props, {len(datatypes)} datatype props, {len(generics)} generic props, {len(individuals)} individuals")

    # Root ontology catalog
    g = Graph(); bind_common(g)
    root_onto = URIRef(BASE + "ontology")
    g.add((root_onto, RDF.type, OWL.Ontology))
    g.add((root_onto, DCTERMS.title, Literal("Software Engineering Knowledge Ontology", lang="en")))
    g.add((root_onto, RDFS.label, Literal("Software Engineering Knowledge Ontology", lang="en")))
    g.add((root_onto, RDFS.comment, Literal("Complete ontology assembled from all modules.", lang="en")))
    g.add((root_onto, DCTERMS.description, Literal("Complete ontology assembled from all modules.", lang="en")))
    g.add((root_onto, OWL.versionInfo, Literal("1.0.0")))
    g.add((root_onto, OWL.versionIRI, URIRef(BASE + "ontology/1.0.0")))
    for pref in order:
        g.add((root_onto, OWL.imports, URIRef(BASE + pref)))
    g.serialize(destination=RDF_DIR / "ontology.ttl", format="turtle")
    (RDF_DIR / "README.md").write_text(
        "# RDF/OWL ontology\n\n"
        "One directory per module. Each module directory contains:\n\n"
        "- `ontology.ttl` - ontology header and imports\n"
        "- `classes.ttl` - OWL classes\n"
        "- `object-properties.ttl` - OWL object properties\n"
        "- `datatype-properties.ttl` - OWL datatype properties\n"
        "- `generated-properties.ttl` - mixed RDF properties\n"
        "- `individuals.ttl` - named individuals\n"
        "- `*.shapes.ttl` - SHACL shapes for each group\n\n"
        "`ontology.ttl` in this directory imports all module ontologies.\n",
        encoding="utf-8",
    )
    return lines


def _add_domain_range(g: Graph, s, e: dict, pref: str, class_terms: bool):
    def add_classes(path, terms):
        terms = [canon(t) for t in terms]
        if not terms:
            return
        if len(terms) == 1:
            g.add((s, path, qn_iri(terms[0])))
        else:
            b = BNode(); g.add((b, RDF.type, OWL.Class))
            Collection(g, b, [qn_iri(t) for t in terms])
            g.add((s, path, b))

    def add_range(terms):
        terms = [canon(t) for t in terms]
        if not terms:
            return
        if len(terms) == 1:
            g.add((s, RDFS.range, qn_iri(terms[0])))
        elif class_terms:
            b = BNode(); g.add((b, RDF.type, OWL.Class))
            Collection(g, b, [qn_iri(t) for t in terms])
            g.add((s, RDFS.range, b))
        else:
            # multiple datatype ranges: fall back to rdfs:Literal
            if len(set(terms)) == 1:
                g.add((s, RDFS.range, qn_iri(terms[0])))
            else:
                g.add((s, RDFS.range, RDFS.Literal))

    add_classes(RDFS.domain, e["domains"])
    add_range(e["ranges"])


def _write_property_shape(g: Graph, shapes_ns: str, e: dict, suffix: str):
    shape = URIRef(shapes_ns + e["local"] + suffix)
    g.add((shape, RDF.type, SH.NodeShape))
    g.add((shape, SH.targetSubjectsOf, qn_iri(e["qn"])))
    g.add((shape, RDFS.label, Literal(f"{humanize(e['local'])} property shape", lang="en")))
    g.add((shape, RDFS.comment, Literal(f"Checks values of {e['qn']}. {e['description']}", lang="en")))
    branches = shape_branches_for_property(e)
    ps = BNode()
    g.add((shape, SH.property, ps))
    g.add((ps, SH.path, qn_iri(e["qn"])))
    if len(branches) == 1:
        kind, tgt = branches[0]
        if kind == "class":
            g.add((ps, SH["class"], qn_iri(tgt)))
        else:
            g.add((ps, SH.datatype, qn_iri(tgt)))
    elif len(branches) > 1:
        or_node = BNode()
        g.add((ps, SH["or"], or_node))
        items = []
        for kind, tgt in branches:
            b = BNode()
            if kind == "class":
                g.add((b, SH["class"], qn_iri(tgt)))
            else:
                g.add((b, SH.datatype, qn_iri(tgt)))
            items.append(b)
        Collection(g, or_node, items)
    elif e["kind"] == "object":
        g.add((ps, SH.nodeKind, SH.IRI))


# ---------------- example instances ----------------
def write_examples(model: Model, registry):
    if EXAMPLES_DIR.exists():
        shutil.rmtree(EXAMPLES_DIR)
    EXAMPLES_DIR.mkdir(parents=True)
    # class hierarchy inverse for strict shape ancestor checks
    super_of = {}
    for qn, e in model.entities.items():
        if e["kind"] == "class":
            super_of[qn] = [canon(s) for s in e["superclasses"] if canon(s) in model.entities]

    strict_by_class = defaultdict(list)
    for name, target, constraints in SPEC_SHAPES:
        strict_by_class[target].extend(constraints)

    def all_ancestors(qn):
        seen = set()
        stack = [qn]
        while stack:
            cur = stack.pop()
            if cur in seen:
                continue
            seen.add(cur)
            stack.extend(super_of.get(cur, []))
        return seen

    order = list(registry.keys())
    example_stats = []
    for pref in order:
        mod_entities = [e for e in model.entities.values() if e["prefix"] == pref]
        classes = sorted([e for e in mod_entities if e["kind"] == "class"], key=lambda x: x["local"])
        objects = sorted([e for e in mod_entities if e["kind"] == "object"], key=lambda x: x["local"])
        datatypes = sorted([e for e in mod_entities if e["kind"] == "datatype"], key=lambda x: x["local"])
        generics = sorted([e for e in mod_entities if e["kind"] == "property"], key=lambda x: x["local"])
        if not (classes or objects or datatypes or generics):
            continue
        ex_base = f"https://schema.example.org/examples/{pref}#"
        g = Graph(); bind_common(g, pref); g.bind("ex", Namespace(ex_base))
        counter = [0]
        class_instance: dict[str, URIRef] = {}
        made: set[str] = set()

        def new_resource(hint: str, rdf_type: str | None = None, label: str | None = None, comment: str | None = None) -> URIRef:
            counter[0] += 1
            safe = re.sub(r"[^A-Za-z0-9_]", "_", hint)
            iri = URIRef(ex_base + f"ex{counter[0]}_{safe}")
            made.add(str(iri))
            if rdf_type:
                g.add((iri, RDF.type, qn_iri(rdf_type)))
            g.add((iri, RDFS.label, Literal(label or f"Example {humanize(hint)}", lang="en")))
            g.add((iri, RDFS.comment, Literal(comment or f"Example instance for {rdf_type or 'example'}.", lang="en")))
            return iri

        def get_class_instance(cls: str) -> URIRef:
            cls = canon(cls)
            if cls in class_instance:
                return class_instance[cls]
            local = cls.split(":", 1)[1]
            iri = new_resource(local, cls, f"Example {humanize(local)}", f"Example instance of {cls}.")
            class_instance[cls] = iri
            return iri

        # one instance for every class in the module
        for e in classes:
            get_class_instance(e["qn"])

        # demonstrate every property with a valid subject/object or literal
        for e in objects + datatypes + generics:
            branches = shape_branches_for_property(e)
            domain = canon(e["domains"][0]) if e["domains"] else "core:KnowledgeObject"
            subj = get_class_instance(domain)
            if branches:
                # Prefer datatype branch for datatype properties; otherwise prefer class branch.
                if e["kind"] == "datatype":
                    picked = next((b for b in branches if b[0] == "datatype"), branches[0])
                else:
                    picked = next((b for b in branches if b[0] == "class"), branches[0])
                kind, tgt = picked
                if kind == "class":
                    obj = get_class_instance(tgt)
                elif e["qn"] == "core:id":
                    obj = Literal("01mb4pay0000014d2pf28aqkff", datatype=XSD.string)
                else:
                    obj = literal_for(tgt)
            else:
                if e["kind"] == "datatype":
                    obj = Literal("example", datatype=XSD.string)
                else:
                    obj = new_resource(e["local"] + "Target", "owl:Thing", f"Example target for {e['local']}", "Generic example resource.")
            g.add((subj, qn_iri(e["qn"]), obj))

        # satisfy strict specification shapes, including for subclasses
        changed = True
        rounds = 0
        while changed and rounds < 12:
            changed = False
            rounds += 1
            subjects = sorted({s for s, _, _ in g.triples((None, RDF.type, None))})
            for s in subjects:
                types = [str(o) for o in g.objects(s, RDF.type) if isinstance(o, URIRef)]
                required = []
                for t in types:
                    tqn = None
                    for qn, e in model.entities.items():
                        if e["kind"] == "class" and str(qn_iri(qn)) == t:
                            tqn = qn
                            break
                    if tqn is None:
                        continue
                    for anc in all_ancestors(tqn):
                        if anc in strict_by_class:
                            required.extend(strict_by_class[anc])
                for pth, kind, tgt in required:
                    p_iri = qn_iri(canon(pth))
                    if any(True for _ in g.objects(s, p_iri)):
                        continue
                    if kind == "class":
                        obj = get_class_instance(tgt)
                    else:
                        obj = literal_for(tgt)
                    g.add((s, p_iri, obj))
                    changed = True

        ex_dir = EXAMPLES_DIR / pref
        ex_dir.mkdir(parents=True, exist_ok=True)
        g.serialize(destination=ex_dir / "instances.ttl", format="turtle")
        example_stats.append(f"{pref}: {len(set(g.subjects(RDF.type, None)))} typed resources, {len(g)} triples")

    (EXAMPLES_DIR / "README.md").write_text(
        "# Example instances\n\n"
        "One directory per ontology module, matching the `rdf/` module layout. "
        "Each `instances.ttl` contains example instances demonstrating that module's classes and properties. "
        "Validate with `python -m se_ontology_lib verify`.\n",
        encoding="utf-8",
    )
    return example_stats


# ---------------- SKOS concept scheme ----------------
def parse_categories():
    text = read_text(SPEC_DIR / "index.md")
    current = None
    cats = OrderedDict()
    for line in text.split("\n"):
        m = re.match(r"^##\s+(.+)$", line.strip())
        if m:
            current = m.group(1).strip()
            continue
        if current is None:
            continue
        m = re.match(r"^\| \[[^\]]+\]\([^)]+\) \| `([a-z0-9]+):`", line.strip())
        if m:
            pref = m.group(1)
            cats.setdefault(current, [])
            if pref not in cats[current]:
                cats[current].append(pref)
    return cats


def write_skos(model: Model, registry):
    SKOS_DIR.mkdir(parents=True, exist_ok=True)
    cats = parse_categories()
    g = Graph()
    g.bind("skos", Namespace(str(SKOS)))
    g.bind("rdfs", Namespace(str(RDFS)))
    g.bind("rdf", Namespace(str(RDF)))
    g.bind("dct", Namespace(str(DCTERMS)))
    g.bind("scheme", Namespace(SCHEME_BASE))
    root = URIRef(SCHEME_BASE + "OntologyScheme")
    g.add((root, RDF.type, SKOS.ConceptScheme))
    g.add((root, RDFS.label, Literal("Software Engineering Knowledge Ontology Concept Scheme", lang="en")))
    g.add((root, SKOS.prefLabel, Literal("Software Engineering Knowledge Ontology", lang="en")))
    g.add((root, SKOS.definition, Literal("Top-level SKOS tree organizing categories, modules, and all ontology terms.", lang="en")))
    g.add((root, DCTERMS.title, Literal("SE Ontology Scheme", lang="en")))

    def concept(qn_local: str):
        return URIRef(SCHEME_BASE + qn_local)

    def add_labels(iri, label, definition, notation=None):
        g.add((iri, RDFS.label, Literal(label, lang="en")))
        g.add((iri, SKOS.prefLabel, Literal(label, lang="en")))
        g.add((iri, SKOS.definition, Literal(definition, lang="en")))
        if notation:
            g.add((iri, SKOS.notation, Literal(notation)))
        g.add((iri, SKOS.inScheme, root))

    order = list(registry.keys())
    for cat, prefixes in cats.items():
        cat_slug = re.sub(r"[^A-Za-z0-9]+", "-", cat).strip("-").lower()
        cat_iri = concept("category-" + cat_slug)
        g.add((cat_iri, RDF.type, SKOS.Concept))
        add_labels(cat_iri, cat, f"Top-level ontology category: {cat}.")
        g.add((root, SKOS.hasTopConcept, cat_iri))
        g.add((cat_iri, SKOS.topConceptOf, root))
        for pref in prefixes:
            if pref not in order:
                continue
            title = registry[pref][0]
            mod_iri = concept("module-" + pref)
            g.add((mod_iri, RDF.type, SKOS.Concept))
            add_labels(mod_iri, title, f"Ontology module {pref}: {title}.", pref + ":")
            g.add((mod_iri, SKOS.broader, cat_iri))
            g.add((cat_iri, SKOS.narrower, mod_iri))
            g.add((mod_iri, RDF.type, SKOS.ConceptScheme) if False else (mod_iri, RDFS.seeAlso, URIRef(BASE + pref)))
            # term concepts
            terms = sorted([e for e in model.entities.values() if e["prefix"] == pref], key=lambda x: (x["kind"], x["local"]))
            for e in terms:
                t_iri = concept(f"term-{pref}-{e['local']}")
                g.add((t_iri, RDF.type, SKOS.Concept))
                label = humanize(e["local"])
                kind_label = {"class": "Class", "object": "Object property", "datatype": "Datatype property",
                              "property": "Property", "individual": "Individual"}.get(e["kind"], e["kind"])
                add_labels(t_iri, label, e["description"], e["qn"])
                g.add((t_iri, SKOS.broader, mod_iri))
                g.add((mod_iri, SKOS.narrower, t_iri))
                g.add((t_iri, RDFS.seeAlso, qn_iri(e["qn"])))
    g.serialize(destination=SKOS_DIR / "ontology-scheme.ttl", format="turtle")
    (SKOS_DIR / "README.md").write_text(
        "# SKOS ConceptScheme\n\n`ontology-scheme.ttl` contains the root `scheme:OntologyScheme` concept scheme. "
        f"It has top concepts for each top-level category in the ontology index, narrower concepts for each of the {len(order)} modules, "
        "and narrower concepts for every ontology term.\n",
        encoding="utf-8",
    )


def load_registry():
    text = read_text(SPEC_DIR / "00-conventions.md")
    registry = OrderedDict()
    for line in text.split("\n"):
        m = re.match(r"^\|\s*\d+\s*\|\s*`([a-z0-9]+):`\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|", line)
        if m:
            pref, title, resp = m.group(1), m.group(2).strip(), m.group(3).strip()
            # purpose from primary file if present
            purpose = resp
            nums = MODULE_FILE_NUMS.get(pref, [])
            if nums:
                path = sorted(SPEC_DIR.glob(f"{nums[0]}-*.md"))[0]
                for ln in read_text(path).split("\n"):
                    pm = re.search(r"\*\*Purpose:\*\*\s*(.+)", ln)
                    if pm:
                        purpose = pm.group(1).strip()
                        break
            registry[pref] = (title, resp, purpose)
    return registry


def main():
    registry = load_registry()
    model, file_prefix = parse_spec()
    print(f"Parsed {len(model.entities)} entities across {len(registry)} modules")
    by_kind = defaultdict(int)
    for e in model.entities.values():
        by_kind[e["kind"]] += 1
    print("Kinds:", dict(by_kind))
    if model.conflicts:
        print("Conflicts:")
        for c in model.conflicts[:50]:
            print("  ", c)
    if model.missing_desc:
        print("Missing descriptions filled fallback:", len(model.missing_desc))
    # report unresolved internal references
    mods = set(registry)
    missing_refs = defaultdict(list)
    for qn, e in model.entities.items():
        for key in ("superclasses", "domains", "ranges", "types", "inverses", "subproperties"):
            for r in e[key]:
                rp = r.split(":", 1)[0]
                if rp in mods and r not in model.entities:
                    missing_refs[r].append(qn)
    print("Unresolved internal references:", len(missing_refs))
    for r in sorted(missing_refs)[:80]:
        print("  ", r, "<-", missing_refs[r][:3])

    rdf_lines = write_rdf(model, registry)
    ex_lines = write_examples(model, registry)
    write_skos(model, registry)
    print("RDF:", len(rdf_lines), "modules")
    print("Examples:", len(ex_lines), "modules")
    print("SKOS written")


if __name__ == "__main__":
    main()
