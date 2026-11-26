import json
import re
import time
from urllib.parse import unquote, urlsplit

import requests

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)

# 未获取链接时，按这些关键词在保存目录中查找本地安装包
FILENAME_KEYWORDS = ("misterdownloadmanager", "mdm")

# GitHub Releases API：最新版本 + 全部平台资产（含 SHA256SUMS、扩展包等）
RELEASE_API = (
    "https://api.github.com/repos/anefzaoui/misterdownloadmanager/releases/latest"
)

# 备用：官方下载页面 JSON-LD 中有 softwareVersion 与 installUrl
DOWNLOAD_PAGE = "https://misterdownloadmanager.com/zh-hans/download.html"

API_HEADERS = {
    "User-Agent": UA,
    "Accept": "application/vnd.github+json",
}
PAGE_HEADERS = {
    "User-Agent": UA,
    "Cache-Control": "no-cache",
}


def _load_release():
    """从 GitHub Releases API 获取最新发布信息。"""
    last_error = None
    for attempt in range(2):
        try:
            r = requests.get(RELEASE_API, headers=API_HEADERS, timeout=(5, 10))
            r.raise_for_status()
            data = r.json()
            if isinstance(data, dict) and data.get("tag_name"):
                return data
            last_error = RuntimeError("GitHub Releases 返回格式异常")
        except (requests.RequestException, ValueError) as e:
            last_error = e
            if attempt == 0:
                time.sleep(0.8)
    raise RuntimeError(f"获取 MDM 发布信息失败：{last_error}")


def _load_page_version():
    """备用：从官方下载页面的 JSON-LD 中读取版本号和安装链接。"""
    r = requests.get(DOWNLOAD_PAGE, headers=PAGE_HEADERS, timeout=(5, 10))
    r.raise_for_status()
    for m in re.finditer(
        r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>',
        r.text,
        re.DOTALL,
    ):
        try:
            data = json.loads(m.group(1))
        except ValueError:
            continue
        if isinstance(data, dict) and data.get("@type") == "SoftwareApplication":
            version = data.get("softwareVersion")
            install_url = data.get("installUrl")
            if version and install_url:
                return version, install_url
    raise RuntimeError("下载页面中没有找到版本信息")


def _normalize_version(tag):
    if not tag:
        raise RuntimeError("发布信息缺少 tag_name")
    return tag.removeprefix("v")


def _pick_windows_asset(assets, version):
    """按 setup.exe > portable.zip > x64.zip 优先级选择 Windows 资产。"""
    by_name = {a.get("name"): a for a in assets if isinstance(a, dict)}
    for name in (
        f"MisterDownloadManager-{version}-setup.exe",
        f"MisterDownloadManager-{version}-portable.zip",
        f"MisterDownloadManager-{version}-x64.zip",
    ):
        asset = by_name.get(name)
        if asset and asset.get("browser_download_url"):
            return asset
    # 回退：模糊匹配 setup.exe
    for asset in assets:
        name = (asset.get("name") or "").lower()
        if name.endswith("setup.exe") and "misterdownloadmanager" in name:
            return asset
    raise RuntimeError("GitHub Releases 中没有找到 Windows 安装包")


def _filename_from_url(url):
    name = unquote(urlsplit(url).path.rsplit("/", 1)[-1])
    return name or "MisterDownloadManager-setup.exe"


def fetch():
    try:
        release = _load_release()
        version = _normalize_version(release.get("tag_name"))
        asset = _pick_windows_asset(release.get("assets") or [], version)
        url = asset["browser_download_url"]
    except RuntimeError:
        # GitHub API 不可用（如未认证触发 60 次/小时限流）时回退到官方页面
        version, url = _load_page_version()

    return {
        "name": "Mister Download Manager",
        "version": version,
        "url": url,
        "filename": _filename_from_url(url),
        # GitHub Releases 无需规避特殊限速，交由下载器默认分段
        "range_size": 0,
    }


def refresh(info):
    """
    下载前重新获取最新链接，保持与模板接口一致。
    GitHub Releases 链接长期有效，主要用途是检测版本是否更新。
    """
    fresh = fetch()
    fresh["_version_changed"] = fresh.get("version") != info.get("version")
    return fresh


if __name__ == "__main__":
    print(fetch())
