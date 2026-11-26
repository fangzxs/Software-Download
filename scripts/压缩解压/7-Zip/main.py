import sys
from pathlib import Path

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import get_text, pick

NAME = "7-Zip"
INDEX = "https://www.7-zip.org/download.html"


def fetch():
    html = get_text(INDEX)
    target = pick(html, [r"([\w./:-]*7z(\d{4})-x64\.exe)"])
    if not target:
        raise RuntimeError("7-Zip 页面中没有找到 x64 安装包")
    filename = target.rsplit("/", 1)[-1]
    code = filename.replace("7z", "").replace("-x64.exe", "")
    url = target if target.startswith("http") else "https://www.7-zip.org/" + target.lstrip("./")
    return {
        "name": NAME,
        "version": f"{code[:2]}.{code[2:]}",
        "url": url,
        "filename": filename,
    }


if __name__ == "__main__":
    print(fetch())
