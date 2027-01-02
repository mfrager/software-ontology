"""Atomic file writes that cannot collide between concurrent writers."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path


def _replace(path: Path, writer) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent)
    )
    try:
        with os.fdopen(fd, writer["mode"], encoding=writer.get("encoding")) as handle:
            handle.write(writer["data"])
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def atomic_write_text(path: str | Path, text: str, encoding: str = "utf-8") -> None:
    _replace(Path(path), {"data": text, "mode": "w", "encoding": encoding})


def atomic_write_bytes(path: str | Path, data: bytes) -> None:
    _replace(Path(path), {"data": data, "mode": "wb"})
