import sys
from pathlib import Path

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import filename_of, get_text, pick

NAME = "驱动总裁"
# 在线版产品页（id=258）：页面里带官方在线安装器地址
INDEX = "https://www.sysceo.com/Software-softwarei-id-258.html"
FALLBACK = (
    "https://dl.360simg.com/software_installer_download/"
    "DrvCeooLinstaller_1029_74565.exe"
)


def fetch():
    url = None
    try:
        html = get_text(INDEX)
        url = pick(html, [r"(https://dl\.360simg\.com/software_installer_download/[^\"' ]+\.exe)"])
        if url:
            version = pick(html, [r"版本：\s*([\d.]+)"]) or "latest"
        else:
            version = "latest"
    except Exception:
        version = "latest"

    if not url:
        url = FALLBACK

    return {
        "name": NAME,
        "version": version,
        "url": url,
        "filename": filename_of(url) or "DrvCeoLinstaller.exe",
    }


if __name__ == "__main__":
    print(fetch())
