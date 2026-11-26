import sys
from pathlib import Path

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import get

NAME = "Docker Desktop"
URL = "https://desktop.docker.com/win/main/amd64/Docker%20Desktop%20Installer.exe"


def fetch():
    with get(URL, stream=True) as r:
        r.raise_for_status()
    return {
        "name": NAME,
        "version": "latest",
        "url": URL,
        "filename": "DockerDesktopInstaller.exe",
    }


if __name__ == "__main__":
    print(fetch())
