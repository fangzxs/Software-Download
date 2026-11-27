"""断点 sidecar：``<文件>.part.json`` 的路径、读写与区间校验。"""

from __future__ import annotations

import json
import os
from pathlib import Path


def meta_path(tmp: Path) -> Path:
    return tmp.with_name(tmp.name + ".json")


def part_files(task) -> list[Path]:
    tmp = getattr(task, "tmp", None)
    if not tmp:
        return []
    return [tmp, meta_path(tmp)]


def read(tmp: Path) -> dict:
    try:
        data = json.loads(meta_path(tmp).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {}
    return data if isinstance(data, dict) else {}


def load(tmp: Path, url: str, total: int) -> dict:
    """只接受同一 URL、同一总大小的断点信息。"""
    data = read(tmp)
    if not data:
        return {}
    try:
        saved_total = int(data.get("total") or 0)
    except (TypeError, ValueError):
        return {}
    if data.get("url") != url or saved_total != total:
        return {}
    return data


def save(tmp: Path, url: str, total: int, done) -> None:
    """原子写入断点：done 为区间列表（分段）或已下载字节数（单流）。"""
    payload = {
        "url": url,
        "total": total,
        "done": done,
        "mode": "stream" if isinstance(done, int) else "ranges",
    }
    path = meta_path(tmp)
    temp = path.with_name(path.name + ".tmp")
    try:
        temp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        os.replace(temp, path)
    except OSError:
        try:
            temp.unlink(missing_ok=True)
        except OSError:
            pass


def reset(tmp: Path, total: int) -> None:
    """重建预分配的 .part 并删除旧 sidecar。"""
    with open(tmp, "wb") as handle:
        handle.truncate(total)
    try:
        meta_path(tmp).unlink(missing_ok=True)
    except OSError:
        pass


def completed_ranges(meta: dict, segments) -> set:
    """把 sidecar 中仍然匹配当前分段布局的区间取出来。"""
    completed = set()
    for item in meta.get("done") or []:
        try:
            start, end = int(item[0]), int(item[1])
        except (TypeError, ValueError, IndexError):
            continue
        if (start, end) in segments:
            completed.add((start, end))
    return completed


def valid(record: dict) -> bool:
    """校验一条持久化任务记录的 .part 与 sidecar 是否可续传。"""
    part = record.get("part")
    try:
        path = Path(part) if part else None
        if path is None or not path.is_file():
            return False
        total = int(record.get("total_bytes") or 0)
        size = path.stat().st_size
        if size <= 0 or (total > 0 and size > total):
            return False
        meta = read(path)
        if not meta or int(meta.get("total") or 0) != total:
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
