import sys
from pathlib import Path

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import filename_of, get

NAME = "EA App"
URL = (
    "https://origin-a.akamaihd.net/EA-Desktop-Client-Download/"
    "installer-releases/EAappInstaller.exe"
)


def fetch():
    with get(URL, stream=True) as r:
        r.raise_for_status()
    return {
        "name": NAME,
        "version": "latest",
        "url": URL,
        "filename": filename_of(URL) or "EAappInstaller.exe",
    }


if __name__ == "__main__":
    print(fetch())
