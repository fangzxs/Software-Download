import sys
from pathlib import Path
from urllib.parse import urlsplit

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import get

NAME = "飞书"
# 16 = Windows x64；接口返回带签名的临时下载地址和版本号
API = "https://www.feishu.cn/api/package_info?platform=16"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
    "Referer": "https://www.feishu.cn/download",
}


def _query():
    r = get(API, headers=HEADERS)
    r.raise_for_status()
    data = r.json()
    if data.get("code") != 0:
        raise RuntimeError(f"飞书接口返回异常：{data.get('code')} {data.get('message')}")

    payload = data.get("data") or {}
    url = payload.get("download_link")
    if not url:
        raise RuntimeError("飞书接口没有返回下载地址")

    version = str(payload.get("version_number") or "")
    version = version.replace("Windows@", "").replace("V", "").strip() or "latest"
    filename = urlsplit(url).path.rsplit("/", 1)[-1] or "Feishu-setup.exe"
    return {
        "name": NAME,
        "version": version,
        "url": url,
        "filename": filename,
    }


def fetch():
    return _query()


def refresh(info):
    fresh = _query()
    fresh["_version_changed"] = fresh.get("version") != info.get("version")
    return fresh


if __name__ == "__main__":
    print(fetch())
