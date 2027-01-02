"""Index build, manifest validation, and search-index metadata provenance."""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from typing import Any

from rdflib import Literal, Namespace, RDF, RDFS, URIRef, XSD

from ..ids import new_ulid
from ..llm.provenance import (
    LLM,
    PROV,
    PROVENANCE_FILE,
    ProvenanceError,
    ProvenanceStore,
    _lit,
)
from . import engine
from .documents import (
    EMBEDDING_DIMENSION,
    FIELDS,
    FILTER_FIELDS,
    MODEL_NAME,
    MODEL_REVISION,
    SCHEMA_VERSION,
    collect_documents,
    source_fingerprint,
)
from .errors import SearchError

SEARCH = Namespace("https://schema.example.org/se/search#")
DEFAULT_INDEX_RELATIVE = Path(".se-design") / "search" / "ontology-index"
MANIFEST_FILE = "manifest.json"


def resolve_index_path(project_dir: Path, raw: str | Path | None = None) -> Path:
    if raw is None or str(raw).strip() == "":
        return (project_dir / DEFAULT_INDEX_RELATIVE).resolve()
    path = Path(raw)
    if not path.is_absolute():
        path = project_dir / path
    return path.resolve()


def manifest_summary(manifest: dict) -> dict:
    return {
        "schemaVersion": manifest.get("schemaVersion"),
        "ontologyDigest": manifest.get("ontologyDigest"),
        "embeddingModel": manifest.get("embeddingModel"),
        "embeddingModelRevision": manifest.get("embeddingModelRevision"),
        "embeddingDimension": manifest.get("embeddingDimension"),
        "fields": list(manifest.get("fields") or []),
        "filterFields": list(manifest.get("filterFields") or []),
        "counts": dict(manifest.get("counts") or {}),
        "indexedTermCount": manifest.get("indexedTermCount"),
        "fusion": dict(manifest.get("fusion") or {}),
    }


def _build_manifest(documents: list[dict], digest: str) -> dict:
    term_count = sum(1 for doc in documents if doc.get("termKind") != "section")
    section_count = len(documents) - term_count
    return {
        "schemaVersion": SCHEMA_VERSION,
        "ontologyDigest": digest,
        "embeddingModel": MODEL_NAME,
        "embeddingModelRevision": MODEL_REVISION,
        "embeddingDimension": EMBEDDING_DIMENSION,
        "fields": list(FIELDS),
        "filterFields": list(FILTER_FIELDS),
        "counts": {
            "documents": len(documents),
            "terms": term_count,
            "sections": section_count,
        },
        "indexedTermCount": len(documents),
        "fusion": {"method": "rrf", "k": 60.0},
        "sourceFingerprint": source_fingerprint(),
    }


def _write_manifest(index_dir: Path, manifest: dict) -> None:
    path = index_dir / MANIFEST_FILE
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(
        json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    os.replace(tmp, path)


def validate_manifest(index_dir: str | Path, expected_count: int | None = None) -> dict:
    """Validate an index directory and return its manifest or raise SearchError."""
    directory = Path(index_dir)
    manifest_path = directory / MANIFEST_FILE
    if not manifest_path.is_file():
        raise SearchError(f"missing search index manifest {manifest_path}")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise SearchError(f"cannot read search index manifest {manifest_path}: {exc}") from exc
    if not isinstance(manifest, dict):
        raise SearchError("search index manifest must be a JSON object")
    required = (
        "schemaVersion",
        "ontologyDigest",
        "embeddingModel",
        "embeddingDimension",
        "fields",
        "filterFields",
        "counts",
        "indexedTermCount",
    )
    for key in required:
        if key not in manifest:
            raise SearchError(f"search index manifest is missing {key!r}")
    if manifest.get("schemaVersion") != SCHEMA_VERSION:
        raise SearchError(
            f"search index schema version {manifest.get('schemaVersion')!r} "
            f"does not match {SCHEMA_VERSION!r}"
        )
    if manifest.get("embeddingModel") != MODEL_NAME:
        raise SearchError(
            f"search index embedding model {manifest.get('embeddingModel')!r} "
            f"does not match {MODEL_NAME!r}"
        )
    if manifest.get("embeddingDimension") != EMBEDDING_DIMENSION:
        raise SearchError(
            f"search index embedding dimension {manifest.get('embeddingDimension')!r} "
            f"does not match {EMBEDDING_DIMENSION!r}"
        )
    if list(manifest.get("fields") or []) != list(FIELDS):
        raise SearchError("search index fields do not match the current schema")
    if list(manifest.get("filterFields") or []) != list(FILTER_FIELDS):
        raise SearchError("search index filter fields do not match the current schema")
    counts = manifest.get("counts")
    if not isinstance(counts, dict):
        raise SearchError("search index manifest counts must be an object")
    documents = counts.get("documents")
    if not isinstance(documents, int) or documents < 0:
        raise SearchError("search index manifest counts.documents must be a non-negative integer")
    indexed = manifest.get("indexedTermCount")
    if not isinstance(indexed, int) or indexed != documents:
        raise SearchError("search index manifest indexedTermCount must match counts.documents")
    if expected_count is not None and documents != expected_count:
        raise SearchError(
            f"search index manifest says {documents} documents; expected {expected_count}"
        )
    if not (directory / "schema.toml").is_file():
        raise SearchError(f"search index is missing {directory / 'schema.toml'}")
    if not (directory / "store").is_dir():
        raise SearchError(f"search index is missing {directory / 'store'}")
    return manifest


def read_manifest(index_dir: str | Path) -> dict:
    return validate_manifest(index_dir)


def _index_iri(config: dict) -> URIRef:
    return URIRef(config["baseIri"] + "search-index")


def _field_iri(config: dict, field: str) -> URIRef:
    return URIRef(config["baseIri"] + "search-field-" + field)


def _index_metadata_triples(config: dict, manifest: dict) -> list[tuple]:
    index = _index_iri(config)
    triples: list[tuple] = [
        (index, RDF.type, SEARCH.SearchIndex),
        (index, RDF.type, PROV.Entity),
        (index, LLM.ontologyDigest, _lit(str(manifest["ontologyDigest"]))),
        (index, LLM.embeddingModel, _lit(str(manifest["embeddingModel"]))),
        (index, LLM.embeddingDimension, _lit(int(manifest["embeddingDimension"]))),
        (index, LLM.indexedTermCount, _lit(int(manifest["indexedTermCount"]))),
        (index, SEARCH.indexType, _lit("hybrid")),
    ]
    revision = manifest.get("embeddingModelRevision")
    if revision:
        triples.append((index, LLM.embeddingModelRevision, _lit(str(revision))))
    fusion = manifest.get("fusion") or {}
    if fusion:
        triples.append(
            (index, LLM.fusionMethod, _lit(f"{fusion.get('method')}(k={fusion.get('k')})"))
        )
    for field in manifest.get("filterFields") or []:
        triples.append((index, LLM.filterField, _lit(str(field))))
    for field in manifest.get("fields") or []:
        field_iri = _field_iri(config, str(field))
        triples.append((index, SEARCH.hasIndexedField, field_iri))
        triples.append((field_iri, RDF.type, SEARCH.IndexedField))
        triples.append((field_iri, RDFS.label, _lit(str(field))))
        if field in manifest.get("filterFields") or []:
            triples.append((field_iri, LLM.filterField, _lit(str(field))))
    return triples


def record_index_metadata(
    store: ProvenanceStore, config: dict, manifest: dict
) -> None:
    """Replace search-index metadata in the search named graph."""
    graph = store.graph("search")
    index = _index_iri(config)
    for subject in [index] + [
        URIRef(str(obj)) for obj in graph.objects(index, SEARCH.hasIndexedField)
    ]:
        for triple in list(graph.triples((subject, None, None))):
            graph.remove(triple)
    for triple in _index_metadata_triples(config, manifest):
        graph.add(triple)


def _load_store(project_dir: Path) -> ProvenanceStore:
    path = project_dir / PROVENANCE_FILE
    try:
        store = ProvenanceStore.load(path)
    except ProvenanceError as exc:
        raise SearchError(str(exc)) from exc
    return store


def _save_store(project_dir: Path, store: ProvenanceStore) -> None:
    path = project_dir / PROVENANCE_FILE
    try:
        store.validate()
    except ProvenanceError as exc:
        raise SearchError(str(exc)) from exc
    try:
        store.save(path)
    except Exception as exc:
        raise SearchError(f"cannot save provenance: {exc}") from exc


def _stale_reason(manifest: dict, digest: str, fingerprint: str) -> str | None:
    if manifest.get("ontologyDigest") != digest:
        return "ontology digest changed"
    if manifest.get("sourceFingerprint") and manifest.get("sourceFingerprint") != fingerprint:
        return "ontology sources changed"
    if manifest.get("embeddingModel") != MODEL_NAME:
        return "embedding model changed"
    if manifest.get("embeddingDimension") != EMBEDDING_DIMENSION:
        return "embedding dimension changed"
    return None


def _swap_directory(target: Path, temp: Path) -> tuple[Path | None, bool]:
    existed = target.exists()
    backup = None
    if existed:
        backup = target.parent / f".ontology-index.old-{new_ulid()}"
        os.replace(target, backup)
    try:
        os.replace(temp, target)
    except Exception:
        if backup is not None and backup.exists():
            os.replace(backup, target)
        raise
    return backup, existed


def _rollback_swap(target: Path, backup: Path | None, existed: bool) -> None:
    try:
        if target.exists():
            shutil.rmtree(target)
        if backup is not None and backup.exists():
            os.replace(backup, target)
    except Exception:
        pass


def build_index(
    project_dir: Path,
    config: dict,
    *,
    schema=None,
    rebuild: bool = False,
    index_path: str | Path | None = None,
    backend: Any = None,
) -> dict:
    """Build or refresh the ontology index atomically. Return a report."""
    target = resolve_index_path(project_dir, index_path)
    documents, digest = collect_documents(schema)
    fingerprint = source_fingerprint()
    existing = None
    if target.exists() and not rebuild:
        try:
            existing = validate_manifest(target, expected_count=len(documents))
        except SearchError:
            existing = None
        if existing is not None:
            reason = _stale_reason(existing, digest, fingerprint)
            if reason is None:
                return {
                    "action": "ontology index",
                    "ok": True,
                    "rebuilt": False,
                    "reason": "up-to-date",
                    "index": str(target),
                    "relativeIndex": _relative(target, project_dir),
                    "manifest": manifest_summary(existing),
                }
    backend = backend or engine.get_backend()
    manifest = _build_manifest(documents, digest)
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.parent / f".ontology-index.tmp-{new_ulid()}"
    if temp.exists():
        shutil.rmtree(temp)
    temp.mkdir(parents=True)
    backup = None
    existed = False
    try:
        count = backend.create_index(temp, documents)
        if count is not None and int(count) != len(documents):
            raise SearchError(
                f"search backend indexed {count} documents; expected {len(documents)}"
            )
        _write_manifest(temp, manifest)
        validate_manifest(temp, expected_count=len(documents))
        store = _load_store(project_dir)
        record_index_metadata(store, config, manifest)
        try:
            store.validate()
        except ProvenanceError as exc:
            raise SearchError(str(exc)) from exc
        backup, existed = _swap_directory(target, temp)
        try:
            _save_store(project_dir, store)
        except SearchError:
            _rollback_swap(target, backup, existed)
            raise
        if backup is not None and backup.exists():
            shutil.rmtree(backup)
        return {
            "action": "ontology index",
            "ok": True,
            "rebuilt": True,
            "reason": "rebuild" if rebuild else "built",
            "index": str(target),
            "relativeIndex": _relative(target, project_dir),
            "documents": len(documents),
            "manifest": manifest_summary(manifest),
        }
    except Exception:
        if temp.exists():
            shutil.rmtree(temp, ignore_errors=True)
        raise
    finally:
        if temp.exists():
            shutil.rmtree(temp, ignore_errors=True)


def _relative(path: Path, project_dir: Path) -> str | None:
    try:
        return path.resolve().relative_to(project_dir.resolve()).as_posix()
    except ValueError:
        return None


def ensure_index(
    project_dir: Path,
    config: dict,
    *,
    schema=None,
    index_path: str | Path | None = None,
    backend: Any = None,
) -> tuple[dict, Path]:
    """Load a valid current index or build it, returning (manifest, index_path)."""
    target = resolve_index_path(project_dir, index_path)
    documents, digest = collect_documents(schema)
    fingerprint = source_fingerprint()
    manifest = None
    if target.exists():
        try:
            manifest = validate_manifest(target, expected_count=len(documents))
        except SearchError:
            manifest = None
    if manifest is not None and _stale_reason(manifest, digest, fingerprint) is None:
        return manifest, target
    report = build_index(
        project_dir,
        config,
        schema=schema,
        rebuild=True,
        index_path=index_path,
        backend=backend,
    )
    return load_manifest(target), target


def load_manifest(index_dir: str | Path) -> dict:
    return validate_manifest(index_dir)
