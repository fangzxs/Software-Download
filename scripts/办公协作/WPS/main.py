import sys
from pathlib import Path
from urllib.parse import urlsplit

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import get

NAME = "WPS Office"
API = "https://www.wps.cn/platformUrlsv3"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
    "Referer": "https://www.wps.cn/",
}


def _pick(product_list, detail):
    """优先稳定版 Windows 包，其次任何 Windows 包。"""
    wins = [
        item
        for item in product_list
        if str(item.get("os", "")).lower() == "win"
        and str(item.get("productButtonUrl", "")).startswith("http")
    ]
    if wins:
        def score(item):
            name = str(item.get("productName", "")).lower()
            return (
                0 if item.get("sysDefault") else 1,
                0 if "beta" not in name else 1,
                0 if "arm" not in name else 1,
            )

        return sorted(wins, key=score)[0]

    if detail and str(detail.get("productButtonUrl", "")).startswith("http"):
        return detail
    raise RuntimeError("WPS 接口没有返回 Windows 安装包")


def _fastest(url):
    """official-package 主机会被限速到 ~50KB/s，pc-package 通常快很多。"""
    if "official-package.wpscdn.cn" not in url:
        return url
    candidate = url.replace("official-package.wpscdn.cn", "pc-package.wpscdn.cn")
    try:
        r = get(candidate, headers={**HEADERS, "Range": "bytes=0-0"})
        if r.status_code in (200, 206):
            return candidate
    except Exception:
        pass
    return url


def fetch():
    r = get(API, headers=HEADERS)
    r.raise_for_status()
    data = r.json()

    product = _pick(data.get("productList") or [], data.get("productDetail") or {})
    url = product["productButtonUrl"]
    filename = urlsplit(url).path.rsplit("/", 1)[-1] or "WPS_Setup.exe"
    return {
        "name": NAME,
        "version": str(product.get("productVcode") or "latest"),
        "url": _fastest(url),
        "filename": filename,
    }


if __name__ == "__main__":
    print(fetch())
