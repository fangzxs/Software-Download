"""通用小工具。"""

import os
import re
from pathlib import Path


def safe_name(name: str) -> str:
    return re.sub(r'[\\/:*?"<>|]', "_", name).strip() or "download.exe"


def unique_path(p: Path) -> Path:
    if not p.exists():
        return p
    n = 1
    while True:
        new_p = p.with_stem(f"{p.stem} ({n})")
        if not new_p.exists():
            return new_p
        n += 1


def fmt_size(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            if unit == "B":
                return f"{int(n)}{unit}"
            return f"{n:.1f}{unit}"
        n /= 1024


def fmt_speed(value: float) -> str:
    return f"{fmt_size(value)}/s" if value and value > 0 else "-"


def fmt_eta(seconds: int) -> str:
    if not seconds or seconds <= 0:
        return "-"
    seconds = int(seconds)
    if seconds < 60:
        return f"{seconds} 秒"
    minutes, seconds = divmod(seconds, 60)
    if minutes < 60:
        return f"{minutes} 分 {seconds} 秒"
    hours, minutes = divmod(minutes, 60)
    return f"{hours} 小时 {minutes} 分"


def atomic_write_text(path, text: str) -> None:
    """先写临时文件再替换，避免程序异常退出留下半个 JSON。"""
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
    except OSError:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass


_VERSION_RE = re.compile(r"\d+(?:\.\d+){1,3}")


def _version_key(value: str):
    return [int(part) for part in re.findall(r"\d+", value)]


def local_version_state(filename: str, version: str) -> str:
    """比较本地文件名里的版本与远端版本。

    返回 match / older / unknown：
    - match：文件名含相同版本，或无法判断
    - older：文件名里能识别出比远端更旧的版本
    """
    text = str(filename or "")
    target = str(version or "").strip().lstrip("vV")
    if not text or not target:
        return "unknown"
    if target.lower() in ("latest", "unknown"):
        return "unknown"
    if not _version_key(target):
        return "unknown"
    if target in text:
        return "match"

    tokens = [token for token in _VERSION_RE.findall(text) if _version_key(token)]
    if not tokens:
        return "unknown"

    newest = max(tokens, key=_version_key)
    if _version_key(newest) < _version_key(target):
        return "older"
    return "match"



def filename_without_version(filename: str, version: str) -> str:
    """下载页展示用：去掉文件名中的版本号，保留实际文件名主体。

    例如 WeChatWin_4.2.1.exe + 4.2.1 -> WeChatWin.exe。
    只影响展示，不影响真实保存路径。
    """
    if not filename or not version:
        return filename
    # 版本号后面可能还跟着构建号，例如 3.1.43.205627
    cleaned = re.sub(
        re.escape(str(version)) + r"(?:\.\d+)*",
        "",
        filename,
    )
    cleaned = re.sub(r"[_\-\s]{2,}", "_", cleaned)
    cleaned = re.sub(r"[_\-\s]+(?=\.)", "", cleaned)
    return cleaned.lstrip("_- .")

