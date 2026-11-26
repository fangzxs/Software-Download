import re
import time

import requests

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)

# 未获取链接时，按这些关键词在保存目录中查找本地安装包
FILENAME_KEYWORDS = ("geek", "geekuninstaller")

# 官方下载页（中文）
DOWNLOAD_PAGE = "https://geekuninstaller.com/zh/download"

# 固定下载地址：官网始终指向这个 ZIP
DOWNLOAD_URL = "https://geekuninstaller.com/geek.zip"

PAGE_HEADERS = {
    "User-Agent": UA,
    "Cache-Control": "no-cache",
}


def _extract_version(html):
    """从下载页的更新日志首行提取版本号，兼容 3 段/4 段格式。"""
    m = re.search(r"(\d+(?:\.\d+){1,3})\s*\[", html)
    if m:
        return m.group(1)
    m = re.search(r"\b(\d+(?:\.\d+){1,3})\b", html)
    if m:
        return m.group(1)
    raise RuntimeError("页面中未找到版本号")


def fetch():
    last_error = None
    for attempt in range(2):
        try:
            r = requests.get(DOWNLOAD_PAGE, headers=PAGE_HEADERS, timeout=(5, 10))
            r.raise_for_status()
            version = _extract_version(r.text)
            break
        except (requests.RequestException, RuntimeError) as e:
            last_error = e
            if attempt == 0:
                time.sleep(0.8)
    else:
        raise RuntimeError(f"获取 Geek Uninstaller 信息失败：{last_error}")

    return {
        "name": "Geek",
        "version": version,
        "url": DOWNLOAD_URL,
        "filename": "geek.zip",
        # 下载后解压得到 geek.exe，无需分段规避限速
        "range_size": 0,
    }


def refresh(info):
    """
    下载前重新检查版本号。
    Geek Uninstaller 的下载链接长期固定，主要用途是检测版本更新。
    """
    fresh = fetch()
    fresh["_version_changed"] = fresh.get("version") != info.get("version")
    return fresh


if __name__ == "__main__":
    print(fetch())
