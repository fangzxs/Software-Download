import sys
from pathlib import Path
import re

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import get_text

NAME = "GIMP"
INDEX = "https://download.gimp.org/gimp/v2.10/windows/"


def _key(version):
    return [int(part) for part in version.split(".") if part.isdigit()]


def fetch():
    html = get_text(INDEX)
    versions = re.findall(r"gimp-([\d.]+)-setup\.exe", html)
    if not versions:
        raise RuntimeError("GIMP 镜像目录中没有找到安装包")
    version = max(set(versions), key=_key)
    return {
        "name": NAME,
        "version": version,
        "url": f"{INDEX}gimp-{version}-setup.exe",
        "filename": f"gimp-{version}-setup.exe",
    }


if __name__ == "__main__":
    print(fetch())
