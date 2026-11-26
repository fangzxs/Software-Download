import re
from urllib.parse import unquote, urlsplit

import requests

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)

# 未获取链接时，按这些关键词在保存目录中查找本地安装包
FILENAME_KEYWORDS = ("bili", "bilibili", "哔哩")

# 官方下载中心页面用这个接口把固定地址转换成带版本号的地址
VERSION_API = "https://api.bilibili.com/x/web-frontend/getappversion"
CDN_URL = "https://dl.hdslb.com/mobile/fixed/bili_win/bili_win-install.exe"

API_HEADERS = {
    "User-Agent": UA,
    "Referer": "https://app.bilibili.com/",
}

# dl.hdslb.com 有防盗链，下载时必须带 B 站 Referer，否则返回 403
DOWNLOAD_HEADERS = {
    "Referer": "https://www.bilibili.com/",
}


def fetch():
    r = requests.get(
        VERSION_API,
        params={"target": "pc_electron", "cdn_url": CDN_URL},
        headers=API_HEADERS,
        timeout=(5, 10),
    )
    r.raise_for_status()
    data = r.json()

    if data.get("code") != 0:
        raise RuntimeError(
            f"版本接口返回异常: code={data.get('code')}, {data.get('message', '')}"
        )

    payload = data.get("data") or {}
    url = payload.get("sole_cdn_url") or payload.get("cdn_url") or CDN_URL

    m = re.search(r"[?&]v=([^&]+)", url)
    version = m.group(1) if m else "unknown"

    filename = unquote(urlsplit(url).path.rsplit("/", 1)[-1])
    if not filename:
        filename = "bili_win-install.exe"

    return {
        "name": "哔哩哔哩",
        "version": version,
        "url": url,
        "filename": filename,
        "headers": DOWNLOAD_HEADERS,
    }


if __name__ == "__main__":
    print(fetch())
