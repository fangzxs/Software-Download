"""获取链接结果的缓存（按脚本名保存，带有效期）。"""

from __future__ import annotations

import json
import time
from pathlib import Path

from core.utils import atomic_write_text

TTL_SECONDS = 600


def is_fresh(saved_at, now=None) -> bool:
    try:
        stamp = float(saved_at)
    except (TypeError, ValueError):
        return False
    if stamp <= 0:
        return False
    age = (time.time() if now is None else now) - stamp
    return 0 <= age < TTL_SECONDS


def load(path) -> tuple[dict, float]:
    """返回 (按脚本名索引的结果, 保存时间)；过期或损坏返回空。"""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {}, 0.0
    if not isinstance(data, dict):
        return {}, 0.0
    saved_at = data.get("saved_at")
    items = data.get("items")
    if isinstance(saved_at, bool) or not isinstance(saved_at, (int, float)):
        return {}, 0.0
    if not isinstance(items, dict) or not is_fresh(saved_at):
        return {}, 0.0
    return items, float(saved_at)


def save(path, items: dict) -> None:
    payload = {"saved_at": time.time(), "items": items}
    atomic_write_text(
        path, json.dumps(payload, ensure_ascii=False, indent=2)
    )


def strip_internal(info: dict) -> dict:
    """去掉运行时字段（模块对象），只保留可序列化内容。"""
    return {key: value for key, value in info.items() if key != "_module"}
