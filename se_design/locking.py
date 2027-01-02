"""Cross-process and re-entrant project write lock."""
from __future__ import annotations

import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

try:  # pragma: no cover - platform dependent
    import fcntl
except ImportError:  # pragma: no cover
    fcntl = None

_STATE = threading.local()


def _held() -> dict:
    held = getattr(_STATE, "held", None)
    if held is None:
        held = {}
        _STATE.held = held
    return held


@contextmanager
def project_lock(project_dir: str | Path) -> Iterator[Path]:
    """Serialize project mutations across threads and processes.

    The lock is re-entrant for the same thread so helper functions can call
    guarded writers without deadlocking.
    """
    root = Path(project_dir).resolve()
    key = str(root)
    held = _held()
    if key in held:
        entry = held[key]
        entry[1] += 1
        try:
            yield root / ".lock"
        finally:
            entry[1] -= 1
        return
    lock_path = root / ".lock"
    if not root.is_dir():
        yield lock_path
        return
    handle = open(lock_path, "a+", encoding="utf-8")
    try:
        if fcntl is not None:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        held[key] = [handle, 1]
        yield lock_path
    finally:
        held.pop(key, None)
        try:
            if fcntl is not None:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        finally:
            handle.close()
