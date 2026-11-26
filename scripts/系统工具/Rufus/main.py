import sys
from pathlib import Path

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import github_asset

NAME = "Rufus"


def fetch():
    tag, url, filename = github_asset(
        "pbatard/rufus",
        include=r"^rufus-[\d.]+\.exe$",
        exclude=r"(arm|x86|p\.exe)",
    )
    return {
        "name": NAME,
        "version": tag.lstrip("v"),
        "url": url,
        "filename": filename,
    }


if __name__ == "__main__":
    print(fetch())
