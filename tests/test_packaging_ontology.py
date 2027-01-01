import unittest
from pathlib import Path

from rdflib import Graph, Namespace, RDF, RDFS, URIRef

from se_design.ids import is_ulid
from se_design.schema import default_scheme_path, load_scheme
from se_ontology_lib import load_data_graph

ROOT = Path(__file__).resolve().parents[1]
PS = Namespace("https://schema.example.org/se/project-spec#")
CORE = Namespace("https://schema.example.org/se/core#")
ARCH = Namespace("https://schema.example.org/se/architecture#")
DELIVERY = Namespace("https://schema.example.org/se/delivery#")
DEVOPS = Namespace("https://schema.example.org/se/devops#")


class PackagingAndOntologyTests(unittest.TestCase):
    def test_package_scheme_copy_matches_repo_scheme(self):
        repo_scheme = ROOT / "skos" / "project-spec-scheme.ttl"
        packaged_scheme = ROOT / "se_design" / "data" / "project-spec-scheme.ttl"
        self.assertTrue(repo_scheme.is_file())
        self.assertTrue(packaged_scheme.is_file())
        self.assertEqual(packaged_scheme.read_bytes(), repo_scheme.read_bytes())
        self.assertEqual(default_scheme_path().resolve(), repo_scheme.resolve())

    def test_project_scheme_references_resolve(self):
        graph = Graph()
        graph.parse(ROOT / "skos" / "project-spec-scheme.ttl", format="turtle")
        ontology = load_data_graph(str(ROOT)) + graph
        missing = []
        for predicate in (PS.rdfClass, PS.rdfProperty):
            for _, obj in graph.subject_objects(predicate):
                if not any(
                    (obj, RDF.type, kind) in ontology
                    for kind in (
                        URIRef("http://www.w3.org/2002/07/owl#Class"),
                        URIRef("http://www.w3.org/2002/07/owl#ObjectProperty"),
                        URIRef("http://www.w3.org/2002/07/owl#DatatypeProperty"),
                        URIRef("http://www.w3.org/2002/07/owl#AnnotationProperty"),
                        URIRef("http://www.w3.org/2002/07/owl#NamedIndividual"),
                    )
                ):
                    missing.append(str(obj))
        self.assertEqual(missing, [])

    def test_new_terms_have_metadata_shapes_and_examples(self):
        terms = [
            ARCH.publicInterface,
            ARCH.dependsOnModule,
            ARCH.ownedData,
            DELIVERY.DesignElement,
            DELIVERY.ElementDetail,
            DELIVERY.elementKind,
            DELIVERY.elementStatus,
            DELIVERY.elementPriority,
            DELIVERY.elementOwner,
            DELIVERY.elementTag,
            DELIVERY.elementReference,
            DELIVERY.hasElementDetail,
            DELIVERY.hasChildElement,
            DELIVERY.ProjectBootstrap,
            DELIVERY.BootstrapStep,
            DELIVERY.hasBootstrap,
            DELIVERY.hasBootstrapStep,
            DELIVERY.bootstrapOrder,
            DELIVERY.bootstrapCommand,
            DELIVERY.bootstrapPrerequisite,
            DELIVERY.bootstrapVerification,
            DELIVERY.DesignSpecification,
            DELIVERY.hasDesignSpecification,
            DELIVERY.specFormat,
            DELIVERY.specOutputPath,
            DEVOPS.SpecBuild,
            DEVOPS.hasSpecBuild,
        ]
        ontology = Graph()
        for path in (ROOT / "rdf").rglob("*.ttl"):
            if ".shapes." not in path.name and path.name != "individuals.ttl":
                ontology.parse(path, format="turtle")
        shapes = Graph()
        for path in (ROOT / "rdf").rglob("*.shapes.ttl"):
            shapes.parse(path, format="turtle")
        examples = Graph()
        for path in (ROOT / "examples").rglob("*.ttl"):
            examples.parse(path, format="turtle")

        for term in terms:
            with self.subTest(term=str(term)):
                self.assertTrue(list(ontology.objects(term, RDFS.label)))
                self.assertTrue(list(ontology.objects(term, RDFS.comment)))
                kind = ontology.value(term, RDF.type)
                self.assertIsNotNone(kind)
                if kind in (
                    URIRef("http://www.w3.org/2002/07/owl#ObjectProperty"),
                    URIRef("http://www.w3.org/2002/07/owl#DatatypeProperty"),
                ):
                    self.assertTrue(list(ontology.objects(term, RDFS.domain)))
                    self.assertTrue(list(ontology.objects(term, RDFS.range)))
                self.assertTrue(list(shapes.triples((None, None, term))))
                used = (
                    any(examples.triples((term, None, None)))
                    or any(examples.triples((None, term, None)))
                    or any(examples.triples((None, RDF.type, term)))
                )
                self.assertTrue(used)

    def test_ontology_example_core_id_is_lowercase_ulid(self):
        graph = Graph()
        graph.parse(ROOT / "examples" / "core" / "instances.ttl", format="turtle")
        values = [str(value) for value in graph.objects(None, CORE.id)]
        self.assertTrue(values)
        for value in values:
            self.assertTrue(is_ulid(value), value)


if __name__ == "__main__":
    unittest.main()
