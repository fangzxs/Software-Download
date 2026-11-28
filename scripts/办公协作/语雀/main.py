import sys
from pathlib import Path
from urllib.parse import unquote

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import get_text, pick

NAME = "语雀"
INDEX = "https://www.yuque.com/download"
# 页面打不开时退回上一次确认可用的版本
FALLBACK_URL = (
    "https://app.nlark.com/yuque-desktop/4.2.1.1333/"
    "BJb9b3ac5707c1430cad5c839db7606e46/Yuque-4.2.1.1333.exe"
)


def _extract(page: str):
    """页面把 appData 以百分号编码塞进脚本，先解码再取地址。"""
    decoded = unquote(page)
    url = pick(decoded, [r'"windowsDownLoadURL"\s*:\s*"(https://[^"]+\.exe)"'])
    version = pick(decoded, [r'"desktopDownloadVersion"\s*:\s*"([^"]+)"'])
    return url or "", version or ""


def fetch():
    url, version = "", ""
    try:
        url, version = _extract(get_text(INDEX, timeout=(5, 12)))
    except Exception:  # noqa: BLE001 - 页面异常时用固定地址
        pass

    if not url:
        url = FALLBACK_URL

    filename = unquote(url.rsplit("/", 1)[-1]) or "Yuque-Setup.exe"
    if not version:
        version = pick(filename, [r"Yuque-([\d.]+)\.exe"]) or "latest"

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
