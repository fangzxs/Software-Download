import sys
from pathlib import Path

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import filename_of, resolve, version_from

NAME = "Discord"
URL = (
    "https://discord.com/api/downloads/distributions/app/installers/latest"
    "?channel=stable&platform=win&arch=x64"
)


def fetch():
    final = resolve(URL)
    filename = filename_of(final) or "DiscordSetup.exe"
    return {
        "name": NAME,
        "version": version_from(final, [r"/([\d.]+)/DiscordSetup"], "latest"),
        "url": final,
        "filename": filename,
    }


if __name__ == "__main__":
    print(fetch())
