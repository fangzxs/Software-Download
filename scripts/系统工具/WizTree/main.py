import sys
from pathlib import Path

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

import re

from _net import get_text

NAME = "WizTree"
INDEX = "https://diskanalyzer.com/download"
# 官网偶发连不上，退回官方 CDN 上最近一次确认可用的版本
FALLBACK_VERSION = "4_34"
CDN = "https://antibodysoftware-17031.kxcdn.com/files/{}"


def _key(version):
    return [int(part) for part in version.replace("_", ".").split(".") if part.isdigit()]


def _fallback():
    filename = f"wiztree_{FALLBACK_VERSION}_setup.exe"
    return {
        "name": NAME,
        "version": FALLBACK_VERSION.replace("_", "."),
        "url": CDN.format(filename),
        "filename": filename,
    }


def fetch():
    # 官网偶发连不上：只试一次、用较短超时，失败立即走 CDN 兜底
    try:
        html = get_text(INDEX, timeout=(5, 8))
    except Exception:  # noqa: BLE001
        return _fallback()

    versions = re.findall(r"files/wiztree_([\d_]+)_setup\.exe", html)
    if not versions:
        return _fallback()

    version = max(set(versions), key=lambda raw: _key(raw.replace("_", ".")))
    filename = f"wiztree_{version}_setup.exe"
    return {
        "name": NAME,
        "version": version.replace("_", "."),
        "url": "https://diskanalyzer.com/files/" + filename,
        "filename": filename,
    }


if __name__ == "__main__":
    print(fetch())
