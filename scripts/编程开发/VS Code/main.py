import sys
from pathlib import Path
import re

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import filename_of, resolve_meta

NAME = "Visual Studio Code"
URL = "https://code.visualstudio.com/sha/download?build=stable&os=win32-x64-user"


def fetch():
    final, headers = resolve_meta(URL)
    disposition = headers.get("Content-Disposition", "")
    match = re.search(r"filename\*?=(?:UTF-8\'\')?([^\";]+)", disposition, re.I)
    filename = match.group(1).strip('"') if match else ""
    if not filename:
        filename = filename_of(final) or "VSCodeUserSetup-x64.exe"

    version = "latest"
    match = re.search(r"VSCodeUserSetup-x64-([\d.]+)\.exe", filename)
    if match:
        version = match.group(1)

    return {
        "name": NAME,
        "version": version,
        "url": URL,
        "filename": filename,
    }


if __name__ == "__main__":
    print(fetch())
