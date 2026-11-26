import re
from urllib.parse import unquote, urlparse

import requests

FILENAME_KEYWORDS = ("hoyoplay", "mihoyo", "hyp_cn_setup", "米哈游")

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)

SHORT_URL = "https://mhyurl.cn/Ztkut6sBd"


def _filename_from_headers(headers):
    value = headers.get("Content-Disposition", "")
    match = re.search(
        r"filename\*?=(?:UTF-8''|\")?([^\";]+)",
        value,
        re.IGNORECASE,
    )
    if match:
        return unquote(match.group(1).strip('"'))
    return ""


def fetch():
    headers = {"User-Agent": UA}
    with requests.get(
        SHORT_URL,
        headers=headers,
        timeout=(5, 10),
        allow_redirects=True,
        stream=True,
    ) as r:
        r.raise_for_status()
        final_url = r.url
        filename = _filename_from_headers(r.headers)

    if not final_url or not final_url.startswith(("http://", "https://")):
        raise RuntimeError("短链未能重定向到有效地址")

    parsed = urlparse(final_url)
    if not filename:
        filename = unquote(parsed.path.split("/")[-1])
    if not filename or "." not in filename:
        raise RuntimeError(f"未能从跳转地址中解析出文件名: {final_url}")

    # 兼容 miHoYoLauncher_1.19.exe 和 hyp_cn_setup_1.18.0.380.exe
    version = None
    match = re.search(r"[_-](\d+(?:\.\d+)+)", filename)
    if match:
        version = match.group(1)
    else:
        match = re.search(r"(\d+\.\d+(?:\.\d+)*)", filename)
        if match:
            version = match.group(1)

    return {
        "name": "米哈游启动器",
        "version": version or "unknown",
        "url": final_url,
        "filename": filename,
    }


if __name__ == "__main__":
    print(fetch())
