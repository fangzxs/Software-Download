import sys
from pathlib import Path

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import github_asset, pick

NAME = "Game Cheats Manager"
REPO = "dyang886/Game-Cheats-Manager"
# GitHub 取不到时退回上一次确认可用的版本
FALLBACK_VERSION = "2.5.5"
FALLBACK_URL = (
    "https://github.com/dyang886/Game-Cheats-Manager/releases/download/"
    "v2.5.5/Game.Cheats.Manager.Setup.2.5.5.exe"
)


def fetch():
    version = FALLBACK_VERSION
    url = FALLBACK_URL
    filename = FALLBACK_URL.rsplit("/", 1)[-1]

    try:
        tag, asset_url, asset_name = github_asset(REPO, include=r"Setup.*\.exe$")
        if asset_url:
            url, filename = asset_url, asset_name
            version = tag.lstrip("vV") or version
    except Exception:  # noqa: BLE001 - 接口异常时用固定地址
        pass

    if not version:
        version = pick(filename, [r"(\d+\.\d+\.\d+)"]) or "latest"

    return {
        "name": NAME,
        "version": version,
        "url": url,
        "filename": filename,
        "range_size": 8 * 1024 * 1024,
        "segment_workers": 3,
    }


if __name__ == "__main__":
    print(fetch())
