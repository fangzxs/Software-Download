import sys
from pathlib import Path

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import get_text, pick

NAME = "WinRAR"
INDEX = "https://www.win-rar.com/download.html"


def fetch():
    html = get_text(INDEX)
    version = pick(html, [r'winrar-x64-(\d+)[a-z]{2}\.exe'])
    if not version:
        raise RuntimeError("WinRAR 页面中没有找到版本号")
    url = (
        "https://www.win-rar.com/fileadmin/winrar-versions/winrar/"
        f"winrar-x64-{version}sc.exe"
    )
    return {
        "name": NAME,
        "version": f"{version[0]}.{version[1:]}",
        "url": url,
        "filename": f"winrar-x64-{version}sc.exe",
    }


if __name__ == "__main__":
    print(fetch())
