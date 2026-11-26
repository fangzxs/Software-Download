import sys
from pathlib import Path
from urllib.parse import unquote

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import filename_of, get_text, pick, version_from

NAME = "剪映"
INDEX = "https://www.capcut.cn/"


def fetch():
    html = get_text(INDEX)
    encoded = pick(html, [r"download_url=([^\"&\'<>]+)"])
    if not encoded:
        raise RuntimeError("剪映官网没有找到下载地址")
    url = unquote(encoded)
    if not url.startswith(("http://", "https://")):
        raise RuntimeError(f"剪映下载地址异常：{url[:80]}")
    filename = filename_of(url) or "jianyingpro-installer.exe"
    return {
        "name": NAME,
        "version": version_from(filename, [r"_(\d+(?:\.\d+)+)_installer"]),
        "url": url,
        "filename": filename,
    }


if __name__ == "__main__":
    print(fetch())
