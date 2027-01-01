"""Integrity checks for RDF/OWL modules, SKOS scheme, and SHACL example instances."""
from __future__ import annotations

import re
from collections import defaultdict, deque
from pathlib import Path

from rdflib import Graph, Namespace, RDF, RDFS, OWL, SKOS, DCTERMS, URIRef, BNode

BASE = "https://schema.example.org/se/"
SCHEME_BASE = "https://schema.example.org/se/scheme#"
SH = Namespace("http://www.w3.org/ns/shacl#")
EXTERNAL_PREFIX_IRIS = (
    "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "http://www.w3.org/2000/01/rdf-schema#",
    "http://www.w3.org/2002/07/owl#",
    "http://www.w3.org/2001/XMLSchema#",
    "http://www.w3.org/2004/02/skos/core#",
    "http://www.w3.org/ns/prov#",
    "http://www.w3.org/ns/shacl#",
    "http://purl.org/dc/terms/",
    "http://www.w3.org/ns/odrl/2/",
    "http://www.w3.org/ns/dqv#",
    "http://www.w3.org/ns/dcat#",
)
EXPECTED_RDF_FILES = [
    "ontology.ttl",
    "classes.ttl",
    "object-properties.ttl",
    "datatype-properties.ttl",
    "generated-properties.ttl",
    "individuals.ttl",
    "classes.shapes.ttl",
    "object-properties.shapes.ttl",
    "datatype-properties.shapes.ttl",
    "generated-properties.shapes.ttl",
    "individuals.shapes.ttl",
]
ENTITY_TYPES = {
    OWL.Class,
    OWL.ObjectProperty,
    OWL.DatatypeProperty,
    OWL.NamedIndividual,
    RDF.Property,
    OWL.AnnotationProperty,
}


def _root(root=None) -> Path:
    return Path(root).resolve() if root else Path(__file__).resolve().parents[1]


def discover_modules(root=".") -> list[str]:
    rdf_dir = _root(root) / "rdf"
    if not rdf_dir.is_dir():
        return []
    return sorted(p.name for p in rdf_dir.iterdir() if p.is_dir() and (p / "ontology.ttl").exists())


def _rdf_data_files(root, module=None):
    rdf_dir = _root(root) / "rdf"
    files = []
    for mod in discover_modules(root):
        if module and mod != module:
            continue
        for f in sorted((rdf_dir / mod).glob("*.ttl")):
            if ".shapes." in f.name:
                continue
            files.append((mod, f))
    return files


def _rdf_shape_files(root, module=None):
    rdf_dir = _root(root) / "rdf"
    files = []
    for mod in discover_modules(root):
        if module and mod != module:
            continue
        for f in sorted((rdf_dir / mod).glob("*.shapes.ttl")):
            files.append((mod, f))
    return files


def _example_files(root, module=None):
    ex_dir = _root(root) / "examples"
    files = []
    for mod in discover_modules(root):
        if module and mod != module:
            continue
        p = ex_dir / mod / "instances.ttl"
        if p.exists():
            files.append((mod, p))
    return files


def load_data_graph(root=".", include_individuals=True):
    """Load all ontology RDF/OWL data files (shapes excluded)."""
    g = Graph()
    errors = []
    for mod, f in _rdf_data_files(root):
        if not include_individuals and f.name == "individuals.ttl":
            continue
        try:
            g.parse(f, format="turtle")
        except Exception as exc:  # pragma: no cover - parse error reporting
            errors.append(f"cannot parse {f}: {exc}")
    if errors:
        raise ValueError("; ".join(errors))
    return g


def load_shapes_graph(root=".", module=None):
    g = Graph()
    for mod, f in _rdf_shape_files(root, module):
        g.parse(f, format="turtle")
    return g


def load_examples_graph(root=".", module=None):
    g = Graph()
    for mod, f in _example_files(root, module):
        g.parse(f, format="turtle")
    return g


def _internal_iri(uri, module_prefixes):
    if not isinstance(uri, URIRef):
        return False
    s = str(uri)
    if not s.startswith(BASE):
        return False
    rest = s[len(BASE):]
    if "#" not in rest:
        return False
    pref = rest.split("#", 1)[0]
    return pref in module_prefixes


def _defined_entities(g: Graph):
    defined = set()
    for s, o in g.subject_objects(RDF.type):
        if isinstance(s, URIRef) and o in ENTITY_TYPES:
            defined.add(s)
    return defined


def verify_rdf(root="."):
    """Verify structure, OWL metadata, descriptions, references, imports, and shape coverage."""
    root = _root(root)
    errors = []
    warnings = []
    modules = discover_modules(root)
    if not modules:
        return ["no module directories found under rdf/"]

    # 1. directory / file structure
    for mod in modules:
        mod_dir = root / "rdf" / mod
        for name in EXPECTED_RDF_FILES:
            if not (mod_dir / name).exists():
                errors.append(f"missing file rdf/{mod}/{name}")
        if not (root / "examples" / mod / "instances.ttl").exists():
            errors.append(f"missing examples file examples/{mod}/instances.ttl")
    if not (root / "rdf" / "ontology.ttl").exists():
        errors.append("missing root catalog rdf/ontology.ttl")
    if not (root / "skos" / "ontology-scheme.ttl").exists():
        errors.append("missing skos/ontology-scheme.ttl")

    module_set = set(modules)
    # 2. parse per module and check placement/duplicates
    merged = Graph()
    entity_files = defaultdict(set)
    per_module_entities = {}
    for mod in modules:
        mg = Graph()
        for _, f in _rdf_data_files(root, mod):
            try:
                mg.parse(f, format="turtle")
            except Exception as exc:
                errors.append(f"parse error in {f}: {exc}")
                continue
            fg = Graph()
            try:
                fg.parse(f, format="turtle")
            except Exception:
                continue
            for s, o in fg.subject_objects(RDF.type):
                if isinstance(s, URIRef) and o in ENTITY_TYPES:
                    entity_files[s].add(str(f.relative_to(root)))
        merged += mg
        per_module_entities[mod] = _defined_entities(mg)
        # entity namespace must match module directory
        for s in per_module_entities[mod]:
            s_str = str(s)
            expected_prefix = BASE + mod + "#"
            if not s_str.startswith(expected_prefix):
                errors.append(f"entity {s_str} defined in rdf/{mod} but outside {expected_prefix}")

    for iri, files in entity_files.items():
        if len(files) > 1:
            errors.append(f"entity {iri} defined in multiple files: {sorted(files)}")

    defined = _defined_entities(merged)
    defined_terms = {str(x) for x in defined}

    # 3. every entity must have label and description
    for iri in sorted(defined):
        labels = [o for o in merged.objects(iri, RDFS.label) if str(o).strip()]
        comments = [o for o in merged.objects(iri, RDFS.comment) if str(o).strip()]
        if not labels:
            errors.append(f"entity {iri} has no rdfs:label")
        if not comments:
            errors.append(f"entity {iri} has no rdfs:comment (short description)")
        elif all(len(str(c).strip()) > 500 for c in comments):
            warnings.append(f"entity {iri} has only a long comment")

    # 4. internal references must resolve to defined terms
    internal_term = re.compile(re.escape(BASE) + r"[a-z0-9]+#[A-Za-z0-9_]+$")
    for s, p, o in merged:
        if isinstance(o, URIRef) and internal_term.match(str(o)):
            if str(o) not in defined_terms:
                errors.append(f"unresolved internal reference: {s} {p.split('/')[-1]} {o}")
        # class union lists and other internal terms referenced as objects of list predicates
        if p == RDF.first and isinstance(o, URIRef) and internal_term.match(str(o)):
            if str(o) not in defined_terms:
                errors.append(f"unresolved internal reference in RDF list: {o}")

    # 5. ontology headers, imports, acyclicity
    ontology_iris = {URIRef(BASE + mod): mod for mod in modules}
    imports_map = {}
    for onti, mod in ontology_iris.items():
        g = Graph()
        g.parse(root / "rdf" / mod / "ontology.ttl", format="turtle")
        if (onti, RDF.type, OWL.Ontology) not in g:
            errors.append(f"ontology IRI {onti} missing owl:Ontology type in rdf/{mod}/ontology.ttl")
        for pred, name in ((DCTERMS.title, "dct:title"), (DCTERMS.description, "dct:description"), (OWL.versionInfo, "owl:versionInfo")):
            if not any(g.objects(onti, pred)):
                errors.append(f"ontology {onti} missing {name}")
        imps = [o for o in g.objects(onti, OWL.imports) if isinstance(o, URIRef)]
        imports_map[mod] = []
        for imp in imps:
            if imp not in ontology_iris:
                errors.append(f"ontology {onti} imports unknown ontology {imp}")
            else:
                if imp == onti:
                    errors.append(f"ontology {onti} imports itself")
                else:
                    imports_map[mod].append(ontology_iris[imp])
        if not any(o == URIRef(BASE + mod + "/1.0.0") for o in g.objects(onti, OWL.versionIRI)):
            errors.append(f"ontology {onti} missing owl:versionIRI {BASE + mod}/1.0.0")

    # import cycle detection
    color = {m: 0 for m in modules}

    def dfs(m, stack):
        color[m] = 1
        for dep in imports_map.get(m, []):
            if color.get(dep) == 1:
                errors.append(f"owl:imports cycle detected: {' -> '.join(stack + [m, dep])}")
            elif color.get(dep, 0) == 0:
                dfs(dep, stack + [m])
        color[m] = 2

    for m in modules:
        if color[m] == 0:
            dfs(m, [])

    root_onto = root / "rdf" / "ontology.ttl"
    if root_onto.exists():
        rg = Graph()
        rg.parse(root_onto, format="turtle")
        root_iri = URIRef(BASE + "ontology")
        if (root_iri, RDF.type, OWL.Ontology) not in rg:
            errors.append("rdf/ontology.ttl has no owl:Ontology typed root catalog")
        imported = {str(o) for o in rg.objects(root_iri, OWL.imports)}
        for mod in modules:
            if BASE + mod not in imported:
                errors.append(f"root catalog does not import module ontology {BASE + mod}")

    # 6. SHACL shape coverage and references
    shapes = Graph()
    for _, f in _rdf_shape_files(root):
        try:
            shapes.parse(f, format="turtle")
        except Exception as exc:
            errors.append(f"parse error in shape file {f}: {exc}")
    target_classes = set()
    target_subjects = set()
    for s in shapes.subjects(RDF.type, SH.NodeShape):
        target_classes.update(o for o in shapes.objects(s, SH.targetClass) if isinstance(o, URIRef))
        target_subjects.update(o for o in shapes.objects(s, SH.targetSubjectsOf) if isinstance(o, URIRef))
    classes = {s for s in defined if (s, RDF.type, OWL.Class) in merged}
    props = {s for s in defined if any((s, RDF.type, t) in merged for t in (OWL.ObjectProperty, OWL.DatatypeProperty, RDF.Property))}
    for c in sorted(classes, key=str):
        if c not in target_classes:
            errors.append(f"class {c} has no SHACL shape targeting it")
    for p in sorted(props, key=str):
        if p not in target_subjects:
            errors.append(f"property {p} has no SHACL shape targeting it")
    for s, p, o in shapes:
        if p in (SH.targetClass, SH["class"]) and isinstance(o, URIRef):
            if _internal_iri(o, module_set) and str(o) not in defined_terms:
                errors.append(f"SHACL shape references undefined class {o}")
        if p == SH.datatype and isinstance(o, URIRef):
            if _internal_iri(o, module_set) and str(o) not in defined_terms:
                errors.append(f"SHACL shape references undefined datatype {o}")
        if p == SH.path and isinstance(o, URIRef):
            if _internal_iri(o, module_set) and str(o) not in defined_terms:
                errors.append(f"SHACL shape references undefined path {o}")

    return errors, warnings, {
        "modules": len(modules),
        "entities": len(defined),
        "classes": len(classes),
        "properties": len(props),
        "individuals": len({s for s in defined if (s, RDF.type, OWL.NamedIndividual) in merged}),
        "shapes": len(list(shapes.subjects(RDF.type, SH.NodeShape))),
    }


def verify_skos(root="."):
    root = _root(root)
    errors = []
    path = root / "skos" / "ontology-scheme.ttl"
    if not path.exists():
        return ["missing skos/ontology-scheme.ttl"]
    g = Graph()
    try:
        g.parse(path, format="turtle")
    except Exception as exc:
        return [f"cannot parse {path}: {exc}"]
    root_iri = URIRef(SCHEME_BASE + "OntologyScheme")
    if (root_iri, RDF.type, SKOS.ConceptScheme) not in g:
        errors.append("root concept scheme missing or not typed skos:ConceptScheme")
    top = list(g.objects(root_iri, SKOS.hasTopConcept))
    if not top:
        errors.append("root scheme has no skos:hasTopConcept")
    concepts = set(g.subjects(RDF.type, SKOS.Concept))
    if not concepts:
        errors.append("SKOS scheme has no skos:Concept instances")
    for c in concepts:
        if (c, SKOS.inScheme, root_iri) not in g:
            errors.append(f"concept {c} not in root scheme via skos:inScheme")
        if not list(g.objects(c, RDFS.label)) and not list(g.objects(c, SKOS.prefLabel)):
            errors.append(f"concept {c} has no label")
        if not list(g.objects(c, SKOS.definition)):
            errors.append(f"concept {c} has no skos:definition")
        for broader in g.objects(c, SKOS.broader):
            if (broader, SKOS.narrower, c) not in g:
                errors.append(f"SKOS broader/narrower inverse missing: {c} -> {broader}")
        for narrower in g.objects(c, SKOS.narrower):
            if (narrower, SKOS.broader, c) not in g:
                errors.append(f"SKOS narrower/broader inverse missing: {c} -> {narrower}")
    # cycle check on broader
    state = {}

    def visit(c, stack):
        state[c] = 1
        for b in g.objects(c, SKOS.broader):
            if isinstance(b, URIRef):
                if state.get(b) == 1:
                    errors.append(f"SKOS broader cycle detected at {b}")
                elif state.get(b, 0) == 0:
                    visit(b, stack + [b])
        state[c] = 2

    for c in concepts:
        if state.get(c, 0) == 0:
            visit(c, [c])
    # module coverage and term coverage
    modules = discover_modules(root)
    module_concepts = {str(o) for o in g.objects(root_iri, SKOS.hasTopConcept)}
    # module concepts are identified by scheme:module-<pref>
    for mod in modules:
        mc = URIRef(SCHEME_BASE + "module-" + mod)
        if (mc, RDF.type, SKOS.Concept) not in g:
            errors.append(f"module {mod} has no SKOS module concept")
        elif not list(g.objects(mc, SKOS.broader)):
            errors.append(f"module concept for {mod} has no broader category")
        elif (root / "rdf" / mod / "ontology.ttl").exists():
            onto = URIRef(BASE + mod)
            if not any(onto == o for o in g.objects(mc, RDFS.seeAlso)):
                errors.append(f"SKOS module concept for {mod} does not reference ontology {onto}")
    # every ontology term has a SKOS concept pointing at it
    data = load_data_graph(root)
    defined = {str(s) for s in _defined_entities(data)}
    covered = {str(o) for o in g.objects(None, RDFS.seeAlso) if isinstance(o, URIRef)}
    missing_terms = sorted(defined - covered)
    if missing_terms:
        errors.append(f"{len(missing_terms)} ontology terms missing from SKOS scheme, e.g. {missing_terms[:3]}")
    return errors, {"concepts": len(concepts), "top_concepts": len(top), "terms_covered": len(defined & covered)}


def verify_examples(root=".", module=None):
    """Validate example instance graphs with SHACL. Uses ontology TBox as schema."""
    import pyshacl

    root = _root(root)
    errors = []
    modules = discover_modules(root)
    if module:
        modules = [m for m in modules if m == module]
        if not modules:
            return {"conforms": False, "violations": 1, "errors": [f"unknown module {module}"]}
    # TBox/data class hierarchy without ontology individuals
    data_g = load_data_graph(root, include_individuals=False)
    # root schema ontology
    root_onto = root / "rdf" / "ontology.ttl"
    if root_onto.exists():
        data_g.parse(root_onto, format="turtle")
    ex_g = Graph()
    missing_examples = []
    for mod in modules:
        p = root / "examples" / mod / "instances.ttl"
        if not p.exists():
            missing_examples.append(mod)
            continue
        try:
            ex_g.parse(p, format="turtle")
        except Exception as exc:
            errors.append(f"cannot parse {p}: {exc}")
    for mod in missing_examples:
        errors.append(f"missing examples/{mod}/instances.ttl")
    if len(ex_g) == 0:
        errors.append("no example triples found")
        return {"conforms": False, "violations": 0, "errors": errors}
    shapes_g = load_shapes_graph(root)
    conforms, _, results_text = pyshacl.validate(
        data_g + ex_g,
        shacl_graph=shapes_g,
        inference="none",
        advanced=False,
        abort_on_first=False,
    )
    violations = 0
    details = []
    if not conforms:
        # count and collect concise details from pyshacl text
        lines = results_text.splitlines()
        violations = sum(1 for l in lines if "Constraint Violation" in l)
        details = lines[:60]
        if module:
            errors.append(f"SHACL validation failed for module {module}: {violations} violations")
        else:
            errors.append(f"SHACL validation failed: {violations} violations in example instances")
    return {
        "conforms": bool(conforms),
        "violations": violations,
        "errors": errors,
        "details": details,
        "examples": len(list(ex_g.subjects(RDF.type, None))),
        "triples": len(ex_g),
        "report": results_text if not conforms else "",
    }


def verify(root=".", module=None, run_shacl=True, json_output=False):
    """Run all integrity checks and return a report dictionary."""
    root = _root(root)
    report = {"ok": True, "errors": [], "warnings": [], "stats": {}, "checks": {}}

    rdf_errors, warnings, stats = verify_rdf(root)
    report["errors"].extend(rdf_errors)
    report["warnings"].extend(warnings)
    report["stats"]["rdf"] = stats
    report["checks"]["rdf_structure_and_owl"] = not rdf_errors

    skos_errors, skos_stats = verify_skos(root)
    report["errors"].extend(skos_errors)
    report["stats"]["skos"] = skos_stats
    report["checks"]["skos_scheme"] = not skos_errors

    if run_shacl:
        shacl_result = verify_examples(root, module=module)
        report["errors"].extend(shacl_result["errors"])
        report["stats"]["examples"] = {
            "conforms": shacl_result["conforms"],
            "violations": shacl_result["violations"],
            "resources": shacl_result.get("examples", 0),
            "triples": shacl_result.get("triples", 0),
        }
        report["checks"]["examples_shacl"] = shacl_result["conforms"] and not shacl_result["errors"]
        if shacl_result.get("details"):
            report["shacl_details"] = shacl_result["details"]

    report["ok"] = not report["errors"]
    return report
