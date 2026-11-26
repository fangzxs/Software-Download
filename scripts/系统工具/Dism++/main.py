import sys
from pathlib import Path

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import github_asset

NAME = "Dism++"


def fetch():
    tag, url, filename = github_asset(
        "Chuyu-Team/Dism-Multi-language",
        include=r"Dism\+\+.*\.zip$",
        exclude=r"(arm|src)",
    )
    return {
        "name": NAME,
        "version": tag.lstrip("v"),
        "url": url,
        "filename": filename,
    }


if __name__ == "__main__":
    print(fetch())
