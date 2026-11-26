import sys
from pathlib import Path

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import resolve

NAME = "Microsoft Edge"
URL = "https://go.microsoft.com/fwlink/?linkid=2093437"


def fetch():
    resolve(URL)
    return {
        "name": NAME,
        "version": "latest",
        "url": URL,
        "filename": "MicrosoftEdgeEnterpriseX64.msi",
    }


if __name__ == "__main__":
    print(fetch())
