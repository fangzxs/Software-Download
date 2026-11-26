import sys
from pathlib import Path

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import get

NAME = "IntelliJ IDEA"
API = "https://data.services.jetbrains.com/products/releases?code=IIU&latest=true&type=release"


def fetch():
    r = get(API)
    r.raise_for_status()
    data = r.json()
    releases = data.get("IIU") or []
    if not releases:
        raise RuntimeError("JetBrains 接口没有返回 IDEA 版本")
    release = releases[0]
    version = release.get("version", "latest")
    link = (release.get("downloads") or {}).get("windows", {}).get("link")
    if not link:
        raise RuntimeError("JetBrains 接口没有返回 Windows 安装包")
    return {
        "name": NAME,
        "version": version,
        "url": link,
        "filename": link.rsplit("/", 1)[-1],
    }


if __name__ == "__main__":
    print(fetch())
