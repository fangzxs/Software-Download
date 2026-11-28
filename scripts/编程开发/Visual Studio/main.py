import re
import sys
from pathlib import Path

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import get_text, resolve

NAME = "Visual Studio 2026"
INDEX = "https://visualstudio.microsoft.com/downloads/"
# 官网的 aka.ms/vs/18 短链目前跳到 bing，这里直接用引导程序下载地址
URL = (
    "https://c2rsetup.officeapps.live.com/c2r/downloadVS.aspx"
    "?sku=community&channel=Release&version=VS2026&source=VSLandingPage"
)
FALLBACK_VERSION = "18.12.1"


def _latest_version(page: str) -> str:
    """页面同时列了 LTSC 与当前版本，取最大号。"""
    found = []
    for text in re.findall(r"Version (\d+\.\d+\.\d+)", page):
        try:
            found.append((tuple(int(p) for p in text.split(".")), text))
        except ValueError:
            continue
    return max(found)[1] if found else ""


def fetch():
    version = ""
    try:
        version = _latest_version(get_text(INDEX, timeout=(6, 15)))
    except Exception:  # noqa: BLE001 - 页面异常时用固定版本
        pass
    if not version:
        version = FALLBACK_VERSION

    resolve(URL)
    return {
        "name": NAME,
        "version": version,
        "url": URL,
        "filename": "VisualStudioSetup.exe",
    }


if __name__ == "__main__":
    print(fetch())
