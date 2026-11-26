import sys
from pathlib import Path

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import get_text, pick, version_from

NAME = "Snipaste"
INDEX = "https://www.snipaste.com/download.html"


def fetch():
    html = get_text(INDEX)
    url = pick(html, [r"(https://download\.snipaste\.com/archives/Snipaste-[\d.]+-x64\.zip)"])
    if not url:
        raise RuntimeError("Snipaste 下载页中没有找到 x64 压缩包")
    filename = url.rsplit("/", 1)[-1]
    version = version_from(filename, [r"Snipaste-([\d.]+)-x64"])
    return {"name": NAME, "version": version, "url": url, "filename": filename}


if __name__ == "__main__":
    print(fetch())
