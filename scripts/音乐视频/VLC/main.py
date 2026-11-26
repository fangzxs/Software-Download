import sys
from pathlib import Path
from urllib.parse import urljoin

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import get_text, pick, version_from

NAME = "VLC"
INDEX = "https://get.videolan.org/vlc/last/win64/"


def fetch():
    html = get_text(INDEX)
    href = pick(html, [r'href="(vlc-[\d.]+-win64\.exe)"'])
    if not href:
        raise RuntimeError("VLC 镜像目录中没有找到 x64 安装包")
    filename = href.rsplit("/", 1)[-1]
    return {
        "name": NAME,
        "version": version_from(filename, [r"vlc-([\d.]+)-win64"]),
        "url": urljoin(INDEX, href),
        "filename": filename,
    }


if __name__ == "__main__":
    print(fetch())
