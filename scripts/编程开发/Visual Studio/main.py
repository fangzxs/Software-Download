import sys
from pathlib import Path

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import resolve

NAME = "Visual Studio Community"
URL = "https://aka.ms/vs/17/release/vs_community.exe"


def fetch():
    resolve(URL)
    return {
        "name": NAME,
        "version": "17",
        "url": URL,
        "filename": "vs_community.exe",
    }


if __name__ == "__main__":
    print(fetch())
