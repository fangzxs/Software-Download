import sys
from pathlib import Path

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import filename_of, resolve

NAME = "Battle.net"
URL = (
    "https://downloader.battle.net/download/getInstallerForGame"
    "?os=win&locale=zhCN&version=LIVE&gameProgram=BATTLENET_APP"
)


def fetch():
    final = resolve(URL)
    filename = filename_of(final) or "Battle.net-Setup.exe"
    if not filename.lower().endswith(".exe"):
        filename = "Battle.net-Setup.exe"
    return {
        "name": NAME,
        "version": "latest",
        "url": URL,
        "filename": filename,
    }


if __name__ == "__main__":
    print(fetch())
