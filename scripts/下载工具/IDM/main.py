import sys
from pathlib import Path

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import filename_of, get_text, pick

NAME = "Internet Download Manager"
INDEX = "https://www.internetdownloadmanager.com/download.html"


def fetch():
    html = get_text(INDEX)
    url = pick(html, [r"(https://download\.internetdownloadmanager\.com/idman[^\"\' ]+\.exe)"])
    if not url:
        raise RuntimeError("IDM 下载页中没有找到安装包")
    filename = filename_of(url)

    version = "latest"
    digits = filename.replace("idman", "").split("build")[0]
    if digits.isdigit() and len(digits) >= 3:
        version = f"{digits[0]}.{digits[1:]}"

    return {
        "name": NAME,
        "version": version,
        "url": url,
        "filename": filename,
    }


if __name__ == "__main__":
    print(fetch())
