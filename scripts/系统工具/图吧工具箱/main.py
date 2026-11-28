import re
import sys
from pathlib import Path
from urllib.parse import quote, unquote

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import get_text, pick

NAME = "图吧工具箱"
INDEX = "https://www.tbtool.cn/download/"
CDN = "https://apac.tualatin.club/"
# 下载页打不开时退回上一次确认可用的版本
FALLBACK_VERSION = "2026.08"


def _filename_for(version):
    """2026.08 -> 图吧工具箱202608安装包.exe"""
    compact = version.replace(".", "")
    return f"图吧工具箱{compact}安装包.exe"


def _normalize_version(version):
    """把 202608 这类紧凑写法转成 2026.08。"""
    text = str(version or "").strip()
    if re.fullmatch(r"\d{6}", text):
        return f"{text[:4]}.{text[4:]}"
    return text


def fetch():
    version = ""
    url = ""
    try:
        html = get_text(INDEX, timeout=(4, 10))
        version = pick(html, [r"最新版本[:：]\s*([\d.]+)"]) or ""
        url = pick(html, [r'href="(https://[^"]+?\.exe)"']) or ""
    except Exception:  # noqa: BLE001 - 页面异常时走固定版本
        pass

    if url:
        filename = unquote(url.rsplit("/", 1)[-1])
        version = version or pick(filename, [r"(\d{6})"])
    else:
        version = version or FALLBACK_VERSION
        filename = _filename_for(version)
        url = CDN + quote(filename)

    version = _normalize_version(version) or FALLBACK_VERSION
    return {
        "name": NAME,
        "version": version,
        "url": url,
        "filename": filename,
        "range_size": 8 * 1024 * 1024,
        "segment_workers": 3,
    }


if __name__ == "__main__":
    print(fetch())
