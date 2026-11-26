import sys
from pathlib import Path

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import filename_of, get_text, pick

NAME = "迅雷"
INDEX = "https://www.xunlei.com/"


def fetch():
    html = get_text(INDEX)
    url = pick(html, [r"(https://down\.sandai\.net/thunder11/[^\"\' ]+\.exe)"])
    if not url:
        raise RuntimeError("迅雷官网没有找到 Windows 安装包")
    return {
        "name": NAME,
        "version": "latest",
        "url": url,
        "filename": filename_of(url),
    }


if __name__ == "__main__":
    print(fetch())
