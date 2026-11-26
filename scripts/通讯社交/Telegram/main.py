import sys
from pathlib import Path

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import filename_of, github_asset, resolve, version_from

NAME = "Telegram"
URL = "https://telegram.org/dl/desktop/win64"


def _fallback():
    tag, url, filename = github_asset(
        "telegramdesktop/tdesktop",
        include=r"^tsetup\.x64\.exe$",
    )
    return {
        "name": NAME,
        "version": tag.lstrip("v"),
        "url": url,
        "filename": filename,
    }


def fetch():
    try:
        final = resolve(URL)
    except Exception:
        return _fallback()
    filename = filename_of(final)
    if not filename.lower().endswith(".exe"):
        return _fallback()
    return {
        "name": NAME,
        "version": version_from(filename, [r"td-setup-win-x64-([\d.]+)"]),
        "url": final,
        "filename": filename,
    }


if __name__ == "__main__":
    print(fetch())
