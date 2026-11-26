import sys
from pathlib import Path

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import github_asset

NAME = "Git for Windows"


def fetch():
    tag, url, filename = github_asset(
        "git-for-windows/git",
        include=r"64-bit\.exe$",
        exclude=r"(arm|portable|mingit)",
    )
    version = tag.lstrip("v").replace(".windows.1", "")
    return {"name": NAME, "version": version, "url": url, "filename": filename}


if __name__ == "__main__":
    print(fetch())
