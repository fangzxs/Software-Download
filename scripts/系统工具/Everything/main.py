import sys
from pathlib import Path

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import get_text, pick, version_from

NAME = "Everything"
INDEX = "https://www.voidtools.com/downloads/"
HOST = "https://www.voidtools.com/"
# 下载页偶尔打不开，退回上一次确认可用的版本
FALLBACK_VERSION = "1.4.1.1032"


def fetch():
    try:
        html = get_text(INDEX, timeout=(4, 8))
        name = pick(html, [r"(Everything-[\d.]+x64\.zip)"])
    except Exception:  # noqa: BLE001
        name = None

    if not name:
        name = f"Everything-{FALLBACK_VERSION}.x64.zip"

    return {
        "name": NAME,
        "version": version_from(name, [r"Everything-([\d.]+)x64"]),
        "url": HOST + name,
        "filename": name,
    }


if __name__ == "__main__":
    print(fetch())
