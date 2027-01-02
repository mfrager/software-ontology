"""Laurus adapter with lazy imports and a stub-friendly backend interface."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .documents import EMBEDDING_DIMENSION, MODEL_NAME, MODEL_REVISION
from .errors import SearchError

DEFAULT_FUSION = "rrf(k=60.0)"


def _import_laurus():
    try:
        import laurus  # type: ignore

        return laurus
    except Exception as exc:  # pragma: no cover - depends on optional package
        raise SearchError(
            "Laurus is required for ontology search; install the optional 'search' extra "
            "(pip install 'se-design[search]'): "
            f"{exc}"
        ) from exc


def _laurus_schema(laurus):
    schema = laurus.Schema()
    schema.add_text_field("iri", analyzer="keyword", stored=True)
    schema.add_text_field("term", analyzer="keyword")
    schema.add_text_field("termKind", analyzer="keyword", multi_valued=True)
    schema.add_text_field("label", multi_valued=True)
    schema.add_text_field("altLabels", multi_valued=True)
    schema.add_text_field("description")
    schema.add_text_field("sectionKey", analyzer="keyword", multi_valued=True)
    schema.add_text_field("sectionPath", analyzer="keyword", multi_valued=True)
    schema.add_text_field("sectionLabel", analyzer="keyword", multi_valued=True)
    schema.add_text_field("module", analyzer="keyword", multi_valued=True)
    schema.add_text_field("schemaScope", analyzer="keyword", multi_valued=True)
    schema.add_text_field("domain", analyzer="keyword", multi_valued=True)
    schema.add_text_field("range", analyzer="keyword", multi_valued=True)
    schema.add_text_field("ontologyDigest", analyzer="keyword", stored=True)
    config = {"type": "candle_bert", "model": MODEL_NAME}
    if MODEL_REVISION:
        config["revision"] = MODEL_REVISION
    schema.add_embedder("description_embedder", config)
    schema.add_hnsw_field(
        "description_vec",
        dimension=EMBEDDING_DIMENSION,
        distance="cosine",
        embedder="description_embedder",
    )
    try:
        schema.set_default_fields(["label", "altLabels", "term", "description", "sectionLabel"])
    except Exception:
        pass
    return schema


def _document_payload(doc: dict) -> dict:
    payload = {
        key: value
        for key, value in doc.items()
        if key not in ("id", "description_vec") and value not in (None, [], "")
    }
    payload["description_vec"] = doc.get("description") or doc.get("label") or doc.get("iri") or ""
    return payload


def _as_list(value: Any) -> list:
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return list(value)
    return [value]


def _as_text(value: Any) -> str:
    if isinstance(value, (list, tuple)):
        return str(value[0]) if value else ""
    return "" if value is None else str(value)


def _escape_dsl(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


class LaurusBackend:
    """Real Laurus backend. Every Laurus import stays inside a method."""

    name = "laurus"

    def create_index(self, index_dir: Path, documents: list[dict]) -> int:
        laurus = _import_laurus()
        try:
            schema = _laurus_schema(laurus)
            index = laurus.Index(path=str(index_dir), schema=schema)
            for doc in documents:
                index.put_document(str(doc["id"]), _document_payload(doc))
            index.commit()
            stats = index.stats() if hasattr(index, "stats") else {}
            count = stats.get("document_count") if isinstance(stats, dict) else None
            return int(count) if isinstance(count, (int, float)) else len(documents)
        except SearchError:
            raise
        except Exception as exc:
            raise SearchError(
                "cannot build the Laurus ontology index: "
                f"{exc}. Check that the Laurus candle_bert embedder and model {MODEL_NAME} "
                "are available."
            ) from exc

    def search(
        self,
        index_dir: Path,
        query: str,
        *,
        filters: list[tuple[str, str]] | None = None,
        term_kinds: list[str] | None = None,
        limit: int = 10,
        fusion: str = DEFAULT_FUSION,
        weights: tuple[float, float] | None = None,
    ) -> list[dict]:
        laurus = _import_laurus()
        escaped = _escape_dsl(query)
        lexical = " OR ".join(
            [
                f'label:"{escaped}"^3',
                f'term:"{escaped}"^3',
                f'altLabels:"{escaped}"^2',
                f'description:"{escaped}"^1',
                f'sectionLabel:"{escaped}"^2',
            ]
        )
        try:
            filter_query = None
            if filters or term_kinds:
                filter_query = laurus.BooleanQuery()
                for field, value in filters or []:
                    filter_query.must(laurus.TermQuery(field, value))
                if term_kinds:
                    kind_query = laurus.BooleanQuery()
                    for kind in term_kinds:
                        kind_query.should(laurus.TermQuery("termKind", kind))
                    filter_query.must(kind_query)
            if fusion == "weighted-sum" and weights is not None:
                fusion_value = laurus.WeightedSum(
                    lexical_weight=weights[0], vector_weight=weights[1]
                )
            else:
                fusion_value = laurus.RRF(k=60.0)
            request = laurus.SearchRequest(
                query=lexical,
                vector_query=laurus.VectorTextQuery("description_vec", query),
                filter_query=filter_query,
                fusion=fusion_value,
                limit=limit,
            )
            index = laurus.Index(path=str(index_dir))
            response = index.search(request)
        except SearchError:
            raise
        except Exception as exc:
            raise SearchError(
                "Laurus ontology search failed: "
                f"{exc}. Check that the Laurus candle_bert embedder and model {MODEL_NAME} "
                "are available and that the index is valid."
            ) from exc
        hits: list[dict] = []
        for result in getattr(response, "results", response or []):
            document = dict(getattr(result, "document", None) or {})
            document["id"] = getattr(result, "id", document.get("id"))
            document["iri"] = _as_text(document.get("iri")) or str(document.get("id") or "")
            document["term"] = _as_text(document.get("term"))
            document["termKind"] = _as_text(document.get("termKind"))
            document["label"] = _as_list(document.get("label"))
            document["altLabels"] = _as_list(document.get("altLabels"))
            document["description"] = _as_text(document.get("description"))
            for key in (
                "sectionKey",
                "sectionPath",
                "sectionLabel",
                "module",
                "schemaScope",
                "domain",
                "range",
            ):
                document[key] = _as_list(document.get(key))
            document["score"] = float(getattr(result, "score", 0.0) or 0.0)
            hits.append(document)
        return hits


def get_backend():
    """Return the default search backend. Tests can replace this function."""
    return LaurusBackend()
