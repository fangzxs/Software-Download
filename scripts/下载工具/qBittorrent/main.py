import sys
from pathlib import Path

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import github_asset

NAME = "qBittorrent"


def fetch():
    tag, url, filename = github_asset(
        "qbittorrent/qBittorrent",
        include=r"x64_setup\.exe$",
    )
    version = tag.replace("release-", "").replace("v", "")
    return {"name": NAME, "version": version, "url": url, "filename": filename}


if __name__ == "__main__":
    print(fetch())
