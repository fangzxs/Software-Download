"""用户设置的读写与保存目录校验。"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from core.utils import atomic_write_text

DEFAULT_OUT_DIR = Path.home() / "Downloads" / "SoftwareDownloader"

DEFAULT_SETTINGS = {
    "out_dir": str(DEFAULT_OUT_DIR),
    "max_concurrent": 2,
    "notify_done": True,
    "open_after_done": False,
    "auto_fetch": True,
    "use_system_proxy": True,
}


def sanitize_out_dir(raw) -> str:
    """保存目录落在临时目录且已不存在时退回默认目录。"""
    default = str(DEFAULT_OUT_DIR)
    if not raw:
        return default
    try:
        resolved = Path(str(raw)).expanduser().resolve()
        temp_root = Path(tempfile.gettempdir()).resolve()
    except OSError:
        return str(raw)
    try:
        resolved.relative_to(temp_root)
    except ValueError:
        return str(resolved)
    # 临时目录仍然存在时保留（例如自检），不存在才回退
    return str(resolved) if resolved.is_dir() else default


def load(path) -> dict:
    """读取设置；缺失或损坏时使用默认值。"""
    data = {}
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            data = raw
    except (OSError, ValueError, TypeError):
        data = {}

    out_dir = str(data.get("out_dir") or DEFAULT_SETTINGS["out_dir"])
    try:
        max_concurrent = int(data.get("max_concurrent", DEFAULT_SETTINGS["max_concurrent"]))
    except (TypeError, ValueError):
        max_concurrent = DEFAULT_SETTINGS["max_concurrent"]
    return {
        "out_dir": out_dir,
        "max_concurrent": max(1, min(8, max_concurrent)),
        "notify_done": bool(data.get("notify_done", True)),
        "open_after_done": bool(data.get("open_after_done", False)),
        "auto_fetch": bool(data.get("auto_fetch", True)),
        "use_system_proxy": bool(data.get("use_system_proxy", True)),
    }


def save(path, settings: dict) -> None:
    atomic_write_text(
        path, json.dumps(settings, ensure_ascii=False, indent=2)
    )
