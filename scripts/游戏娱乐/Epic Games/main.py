import sys
from pathlib import Path

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import get

NAME = "Epic Games Launcher"
URL = (
    "https://launcher-public-service-prod06.ol.epicgames.com/launcher/api/"
    "installer/download/EpicGamesLauncherInstaller.msi"
)


def fetch():
    r = get(URL, stream=True)
    with r:
        r.raise_for_status()
    return {
        "name": NAME,
        "version": "latest",
        "url": URL,
        "filename": "EpicGamesLauncherInstaller.msi",
    }


if __name__ == "__main__":
    print(fetch())
