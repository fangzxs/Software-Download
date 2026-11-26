import re
from urllib.parse import unquote, urlsplit

import requests

FILENAME_KEYWORDS = ("dingtalk", "钉钉")

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)
WINDOWS_BOOTSTRAP = "https://www.dingtalk.com/win/d/"
# 官网下载页的完整包链接长期停留在 8.2.0，和在线安装器实际版本不一致；
# 这里用 Homebrew cask 的版本元数据获取当前客户端版本（当前为 9.0.x）。
VERSION_API = "https://formulae.brew.sh/api/cask/dingtalk.json"
HEADERS = {
    "User-Agent": UA,
    "Referer": "https://www.dingtalk.com/download",
}


def _bootstrap_url():
    """解析官网 Windows 下载入口，得到最新版的小型在线安装器地址。"""
    with requests.get(
        WINDOWS_BOOTSTRAP,
        headers=HEADERS,
        timeout=(5, 10),
        allow_redirects=True,
        stream=True,
    ) as r:
        r.raise_for_status()
        return r.url


def _latest_version():
    """获取当前客户端版本号，失败时返回空字符串。"""
    try:
        r = requests.get(VERSION_API, headers={"User-Agent": UA}, timeout=(5, 10))
        r.raise_for_status()
        data = r.json()
        raw = str(data.get("version") or "").strip()
        # Homebrew 的 version 可能是 "9.0.10,60047162"
        raw = raw.split(",", 1)[0].strip()
        match = re.search(r"\d+(?:\.\d+)+", raw)
        return match.group(0) if match else ""
    except (requests.RequestException, ValueError, AttributeError):
        return ""


def fetch():
    version = _latest_version() or "latest"

    try:
        url = _bootstrap_url()
    except requests.RequestException:
        url = WINDOWS_BOOTSTRAP

    filename = (
        unquote(urlsplit(url).path.rsplit("/", 1)[-1])
        or "dingtalk_downloader.exe"
    )

    return {
        "name": "钉钉",
        "version": version,
        "url": url,
        "filename": filename,
        # 小安装器只有几 MB，不启用 Range 分段
        "range_size": 0,
    }


def refresh(info):
    fresh = fetch()
    fresh["_version_changed"] = fresh.get("version") != info.get("version")
    return fresh


if __name__ == "__main__":
    print(fetch())
