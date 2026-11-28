import html as html_lib
import sys
from pathlib import Path

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import get_text, pick, version_from

NAME = "QQ音乐"
INDEX = "https://y.qq.com/download/index.html"
REDIRECT = "https://c.y.qq.com/cgi-bin/file_redirect.fcg"
# 下载页打不开时退回的备用地址（对应 Windows 安装包 2282）
FALLBACK = (
    "https://c.y.qq.com/cgi-bin/file_redirect.fcg?bid=dldir"
    "&file=ecosfile%2Fmusic_clntupate%2Fpc%2Fother%2FQQMusic_Setup_2282.exe"
    "&sign=1-504f473ea8b142fb16fe8b22379078ee8f00791cca32ee50200aaa06324365a8-6afaa6ec"
)


def _link_from_page():
    """从下载页取 Windows 安装包的签名跳转地址。"""
    page = get_text(INDEX, timeout=(4, 10))
    link = pick(
        page,
        [r'(https://c\.y\.qq\.com/cgi-bin/file_redirect\.fcg\?[^"\']*QQMusic_Setup_\d+\.exe[^"\']*)'],
    )
    if not link:
        raise RuntimeError("下载页没有找到 QQ音乐 Windows 安装包")
    return html_lib.unescape(link)


def fetch():
    try:
        url = _link_from_page()
    except Exception:  # noqa: BLE001 - 页面异常时用备用地址
        url = FALLBACK

    filename = pick(url, [r"QQMusic_Setup_\d+\.exe"]) or "QQMusic_Setup.exe"
    return {
        "name": NAME,
        "version": version_from(filename, [r"QQMusic_Setup_(\d+)"], "latest"),
        "url": url,
        "filename": filename,
        "range_size": 8 * 1024 * 1024,
        "segment_workers": 3,
    }


if __name__ == "__main__":
    print(fetch())
