import sys
from pathlib import Path

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import filename_of, resolve, version_from

NAME = "Firefox"
URL = "https://download.mozilla.org/?product=firefox-latest-ssl&os=win64&lang=zh-CN"


def fetch():
    final = resolve(URL)
    filename = filename_of(final) or "FirefoxSetup.exe"
    version = version_from(filename, [r"Firefox Setup ([\d.]+)"])
    return {"name": NAME, "version": version, "url": final, "filename": filename}


if __name__ == "__main__":
    print(fetch())
