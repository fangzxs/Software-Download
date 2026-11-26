import sys
from pathlib import Path
import re

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import filename_of, get_text, version_from

NAME = "抖音"
INDEX = "https://www.douyin.com/downloadpage/pc"


def fetch():
    html = get_text(INDEX)
    links = re.findall(
        r'https://[^\s"\'<>]*douyin-downloader[^\s"\'<>]*\.exe',
        html,
        re.I,
    )
    if not links:
        raise RuntimeError("抖音下载页中没有找到 Windows 客户端")
    # 优先 64 位，其次 32 位
    links.sort(key=lambda url: (0 if "x64" in url else 1, url))
    url = links[0]
    filename = filename_of(url) or "douyin-setup.exe"
    return {
        "name": NAME,
        "version": version_from(filename, [r"v([\d.]+)"]),
        "url": url,
        "filename": filename,
    }


if __name__ == "__main__":
    print(fetch())
