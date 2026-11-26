import sys
from pathlib import Path

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import get

NAME = "Node.js"
INDEX = "https://nodejs.org/dist/index.json"


def fetch():
    r = get(INDEX)
    r.raise_for_status()
    releases = r.json()
    release = next((item for item in releases if item.get("lts")), None)
    if release is None and releases:
        release = releases[0]
    if not release:
        raise RuntimeError("Node.js 版本列表为空")

    version = release["version"].lstrip("v")
    filename = f"node-v{version}-x64.msi"
    return {
        "name": NAME,
        "version": version,
        "url": f"https://nodejs.org/dist/v{version}/{filename}",
        "filename": filename,
    }


if __name__ == "__main__":
    print(fetch())
