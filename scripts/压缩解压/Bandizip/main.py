import sys
from pathlib import Path

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import filename_of, resolve

NAME = "Bandizip"
URL = "https://www.bandisoft.com/bandizip/dl.php?web"


def fetch():
    final = resolve(URL)
    filename = filename_of(final) or "BANDIZIP-SETUP-STD-X64.EXE"
    return {"name": NAME, "version": "latest", "url": final, "filename": filename}


def refresh(info):
    fresh = fetch()
    fresh["_version_changed"] = fresh.get("version") != info.get("version")
    return fresh


if __name__ == "__main__":
    print(fetch())
