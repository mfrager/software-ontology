"""Integrity verification library for the Software Engineering Knowledge Ontology.

Public API:
    verify(root=".") -> report dict
    verify_rdf(root=".") -> list of errors
    verify_skos(root=".") -> list of errors
    verify_examples(root=".") -> dict with SHACL conformance and violations
    load_data_graph(root=".", include_individuals=True) -> rdflib.Graph
    load_shapes_graph(root=".") -> rdflib.Graph
"""
from .verify import (
    verify,
    verify_rdf,
    verify_skos,
    verify_examples,
    load_data_graph,
    load_shapes_graph,
    load_examples_graph,
)

__all__ = [
    "verify",
    "verify_rdf",
    "verify_skos",
    "verify_examples",
    "load_data_graph",
    "load_shapes_graph",
    "load_examples_graph",
]
