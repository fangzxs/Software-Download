import sys
from pathlib import Path

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import filename_of, get

NAME = "Ubisoft Connect"
URL = (
    "https://ubistatic3-a.akamaihd.net/orbit/launcher_installer/"
    "UbisoftConnectInstaller.exe"
)


def fetch():
    r = get(URL, stream=True)
    with r:
        r.raise_for_status()
    return {
        "name": NAME,
        "version": "latest",
        "url": URL,
        "filename": filename_of(URL),
    }


if __name__ == "__main__":
    print(fetch())
