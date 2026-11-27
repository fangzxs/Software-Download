"""Persist active download tasks and completed-download history."""

from __future__ import annotations

import json
import time
from pathlib import Path

from core.utils import atomic_write_text


def load(path) -> tuple[list[dict], list[dict]]:
    """Load (active, completed); tolerate missing/old/corrupt state files."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return [], []
    if not isinstance(data, dict):
        return [], []

    def records(key):
        value = data.get(key)
        if not isinstance(value, list):
            return []
        return [row for row in value if isinstance(row, dict)]

    return records("active"), records("completed")


def save(path, active, completed) -> bool:
    """Atomically save state; return False if the state file could not be written."""
    payload = {
        "schema_version": 1,
        "saved_at": time.time(),
        "active": list(active),
        "completed": list(completed),
    }
    path = Path(path)
    serialized = json.dumps(payload, ensure_ascii=False, indent=2)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(path, serialized)
        # atomic_write_text intentionally swallows I/O errors; confirm replacement.
        saved = json.loads(path.read_text(encoding="utf-8"))
        return saved.get("saved_at") == payload["saved_at"]
    except (OSError, ValueError, TypeError):
        return False
    except Exception:
        # atomic_write_text may fail on filesystem-specific replacement errors.
        return False


def _is_json_value(value) -> bool:
    if value is None or isinstance(value, (str, int, float, bool)):
        return True
    if isinstance(value, list):
        return all(_is_json_value(item) for item in value)
    if isinstance(value, dict):
        return all(isinstance(key, str) and _is_json_value(item) for key, item in value.items())
    return False


def active_record(task, item_name=None) -> dict:
    """Serialize the resumable facts, excluding in-memory module objects.

    ``item_name`` is the script folder name. It must be stored because scripts
    often return a product name ("WPS Office") that differs from the folder
    ("WPS"); restoring by product name alone silently drops the task.
    """
    info = {
        key: value
        for key, value in (task.info or {}).items()
        if key != "_module"
        and _is_json_value(value)
    }
    return {
        "name": task.name,
        "item_name": item_name or task.name,
        "idx": int(task.idx),
        "info": info,
        "url": task.url,
        "filename": task.filename,
        "out_dir": str(task.out_dir),
        "done_bytes": int(task.done_bytes or 0),
        "total_bytes": int(task.total_bytes or 0),
        "part": str(task.tmp) if task.tmp else "",
        "dest": str(task.dest) if task.dest else "",
        "saved_at": time.time(),
    }


def completed_record(task, item_name=None) -> dict:
    """Serialize a finished task for the completed filter after restart."""
    path = task.result_path or task.dest
    size = 0
    try:
        if path and Path(path).is_file():
            size = Path(path).stat().st_size
    except OSError:
        pass
    info = task.info or {}
    return {
        "name": task.name,
        "item_name": item_name or task.name,
        "idx": int(task.idx),
        "version": str(info.get("version") or ""),
        "filename": str(info.get("filename") or task.filename or ""),
        "path": str(path) if path else "",
        "size": int(size or task.total_bytes or 0),
        "finished_at": time.time(),
    }


def prune_completed(records) -> list[dict]:
    """Discard completed history whose target file has been deleted."""
    kept = []
    for row in records:
        path = row.get("path")
        try:
            if path and Path(path).is_file():
                kept.append(row)
        except (OSError, ValueError, TypeError):
            continue
    return kept


def has_valid_part(record) -> bool:
    """Check that the saved partial file and its sidecar are resumable.

    Range mode preallocates the whole file, so validate completed ranges from
    the sidecar. Stream mode uses a contiguous byte count.
    """
    part = record.get("part")
    try:
        path = Path(part) if part else None
        if path is None or not path.is_file():
            return False
        total = int(record.get("total_bytes") or 0)
        size = path.stat().st_size
        if size <= 0 or (total > 0 and size > total):
            return False
        meta_path = path.with_name(path.name + ".json")
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if not isinstance(meta, dict) or int(meta.get("total") or 0) != total:
            return False
        if meta.get("url") != record.get("url"):
            return False
        mode = meta.get("mode")
        if mode == "stream":
            done = int(meta.get("done") or 0)
            return 0 < done <= size and (total <= 0 or done <= total)
        if mode == "ranges":
            ranges = meta.get("done")
            if not isinstance(ranges, list) or not ranges:
                return False
            for pair in ranges:
                if not isinstance(pair, (list, tuple)) or len(pair) != 2:
                    return False
                start, end = int(pair[0]), int(pair[1])
                if start < 0 or end < start or (total > 0 and end >= total):
                    return False
            return True
        return False
    except (OSError, ValueError, TypeError):
        return False


__all__ = [
    "active_record",
    "completed_record",
    "has_valid_part",
    "load",
    "prune_completed",
    "save",
]
