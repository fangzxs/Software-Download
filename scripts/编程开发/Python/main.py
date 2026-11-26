import sys
from pathlib import Path
import re

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import get_text

NAME = "Python"
INDEX = "https://www.python.org/downloads/windows/"


def _key(version):
    return [int(part) for part in version.split(".") if part.isdigit()]


def fetch():
    html = get_text(INDEX)
    versions = re.findall(r"python-(3\.\d+\.\d+)-amd64\.exe", html)
    if not versions:
        raise RuntimeError("Python 下载页中没有找到 Windows 64 位安装包")
    version = max(set(versions), key=_key)
    filename = f"python-{version}-amd64.exe"
    return {
        "name": NAME,
        "version": version,
        "url": f"https://www.python.org/ftp/python/{version}/{filename}",
        "filename": filename,
    }


if __name__ == "__main__":
    print(fetch())
