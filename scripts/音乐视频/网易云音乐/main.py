import requests
from urllib.parse import unquote

# 未获取链接时，按这些关键词在保存目录中查找本地安装包
FILENAME_KEYWORDS = ("netease", "cloudmusic", "网易云")


def fetch():
    api_url = "https://music.163.com/api/pc/package/download/latest"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
        "Referer": "https://music.163.com/",
    }
    r = requests.get(
        api_url,
        headers=headers,
        params={"productName": "music"},
        timeout=(5, 10),
    )
    r.raise_for_status()
    data = r.json()

    if data.get("code") != 200:
        raise RuntimeError(f"接口返回异常: {data.get('message')}")

    app_data = data.get("data", {})
    version = app_data.get("appVer") or "unknown"
    dl_url = app_data.get("downloadUrl")
    if not dl_url:
        raise RuntimeError("接口未返回下载链接")

    return {
        "name": "网易云音乐",
        "version": version,
        "url": dl_url,
        "filename": unquote(dl_url.rsplit("/", 1)[-1]),
    }


if __name__ == "__main__":
    print(fetch())
