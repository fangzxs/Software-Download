import sys
from pathlib import Path
import re
from urllib.parse import unquote

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import resolve_meta

NAME = "Postman"
URL = "https://dl.pstmn.io/download/latest/win64"


def fetch():
    final, headers = resolve_meta(URL)
    disposition = headers.get("Content-Disposition", "")
    match = re.search(r"filename\*?=(?:UTF-8\'\')?([^\";]+)", disposition, re.I)
    filename = unquote(match.group(1).strip('"')) if match else ""
    if not filename or filename.lower().endswith("win64"):
        filename = "Postman-win64-Setup.exe"
    version = "latest"
    match = re.search(r"/version/([\d.]+)/", final)
    if match:
        version = match.group(1)
    return {
        "name": NAME,
        "version": version,
        "url": final,
        "filename": filename.replace(" ", "-"),
    }


if __name__ == "__main__":
    print(fetch())
