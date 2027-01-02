"""Deterministic ordered RDF list helpers shared by project and provenance code."""
from __future__ import annotations

from typing import Callable, Iterable

from rdflib import BNode, Graph, RDF, URIRef
from rdflib.term import Node


class RdfListError(ValueError):
    """Raised when an RDF list is malformed."""


def add_ordered_list(
    graph: Graph,
    parent: Node,
    predicate: URIRef,
    items: Iterable[Node],
    node_factory: Callable[[int], Node] | None = None,
) -> Node:
    """Add an ordered RDF list and return its head (or ``rdf:nil``).

    When ``node_factory`` is given it must return the list cell for index ``i``.
    Project conversion uses deterministic named list cells; other code can use
    the default blank nodes.
    """
    entries = list(items)
    if not entries:
        graph.add((parent, predicate, RDF.nil))
        return RDF.nil
    cells: list[Node] = []
    for index in range(len(entries)):
        cell = node_factory(index) if node_factory is not None else BNode()
        cells.append(cell)
    for index, (cell, item) in enumerate(zip(cells, entries)):
        graph.add((cell, RDF.first, item))
        next_cell = cells[index + 1] if index + 1 < len(cells) else RDF.nil
        graph.add((cell, RDF.rest, next_cell))
    graph.add((parent, predicate, cells[0]))
    return cells[0]


def _single_object(graph: Graph, subject: Node, predicate: URIRef) -> Node | None:
    values = sorted(
        graph.objects(subject, predicate),
        key=lambda value: (not isinstance(value, URIRef), str(value)),
    )
    return values[0] if values else None


def read_ordered_list(
    graph: Graph,
    head: Node,
    item_reader: Callable[[Node], object] | None = None,
    max_items: int = 100000,
) -> list:
    """Read an ordered RDF list, rejecting cycles and malformed cells."""
    items: list = []
    current = head
    seen: set[Node] = set()
    while current is not None and current != RDF.nil:
        if current in seen:
            raise RdfListError("cycle in RDF list")
        seen.add(current)
        first = _single_object(graph, current, RDF.first)
        if first is None:
            raise RdfListError("RDF list is missing rdf:first")
        if item_reader is not None:
            items.append(item_reader(first))
        else:
            items.append(first)
        if len(items) > max_items:
            raise RdfListError("RDF list is too long")
        current = _single_object(graph, current, RDF.rest)
        if current is None:
            raise RdfListError("RDF list is missing rdf:rest")
    return items
