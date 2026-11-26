import sys
from pathlib import Path

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import get

NAME = "DeepSeek"
URL = "https://download.deepseek.com/desktop/dsh-latest-windows-x64.exe"


def fetch():
    with get(URL, stream=True) as r:
        r.raise_for_status()
    return {
        "name": NAME,
        "version": "latest",
        "url": URL,
        "filename": "DeepSeek-Desktop-win64.exe",
    }


if __name__ == "__main__":
    print(fetch())
