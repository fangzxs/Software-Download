import os
import sys
import time
from urllib.parse import unquote, urlsplit

import requests

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)

# 未获取链接时，按这些关键词在保存目录中查找本地安装包
FILENAME_KEYWORDS = ("qq",)

# 官方 PC 配置（含最新版本号与各架构安装包地址）
CONFIG_URLS = (
    "https://qq-web.cdn-go.cn/im.qq.com_new/latest/rainbow/pcConfig.json",
    "https://im.qq.com/proxy/domain/qq-web.cdn-go.cn/im.qq.com_new/latest/rainbow/pcConfig.json",
)

# 下载地址签名接口：未签名的 qqdl.gtimg.cn 链接会返回 403
SIGN_API = (
    "https://im.qq.com/http2rpc/gotrpc/noauth/"
    "trpc.qqntv2.urlsign.UrlSign/GetSign"
)
SIGN_HEADERS = {
    "User-Agent": UA,
    "Content-Type": "application/json",
    "x-oidb": '{"uint32_command":"0x9b8e","uint32_service_type":1}',
    "Origin": "https://im.qq.com",
    "Referer": "https://im.qq.com/index/",
    "Accept": "application/json, text/plain, */*",
}


def _load_pc_config():
    headers = {
        "User-Agent": UA,
        "Cache-Control": "no-cache",
        "Referer": "https://im.qq.com/index/",
    }
    last_error = None
    for url in CONFIG_URLS:
        try:
            r = requests.get(
                f"{url}?t={int(time.time() * 1000)}",
                headers=headers,
                timeout=(5, 10),
            )
            r.raise_for_status()
            data = r.json()
            if isinstance(data, dict) and isinstance(data.get("Windows"), dict):
                return data["Windows"]
            last_error = RuntimeError("配置中缺少 Windows 字段")
        except (requests.RequestException, ValueError, TypeError) as e:
            last_error = e
    raise RuntimeError(f"获取 QQ 版本配置失败：{last_error}")


def _pick_windows_url(win):
    if sys.maxsize <= 2**32 and win.get("ntDownloadUrl"):
        return win["ntDownloadUrl"]
    arch = (os.environ.get("PROCESSOR_ARCHITECTURE") or "").lower()
    if "arm" in arch and win.get("ntDownloadARMUrl"):
        return win["ntDownloadARMUrl"]
    for key in ("ntDownloadX64Url", "ntDownloadUrl", "ntDownloadARMUrl"):
        if win.get(key):
            return win[key]
    raise RuntimeError("配置中没有可用的 Windows 下载地址")


def _sign_url(url):
    last_error = None
    for attempt in range(2):
        try:
            r = requests.post(
                SIGN_API,
                headers=SIGN_HEADERS,
                json={"url": url},
                timeout=(5, 10),
            )
            r.raise_for_status()
            data = r.json()
        except (requests.RequestException, ValueError) as e:
            last_error = e
            if attempt == 0:
                time.sleep(0.5)
            continue

        if data.get("retcode") != 0:
            last_error = RuntimeError(f"retcode={data.get('retcode')}")
            continue
        error = data.get("error") or {}
        if error.get("code") not in (0, None):
            last_error = RuntimeError(
                f"error.code={error.get('code')}, {error.get('message', '')}"
            )
            continue

        signed = (data.get("data") or {}).get("url")
        if signed:
            return signed
        last_error = RuntimeError("签名接口未返回 url")

    raise RuntimeError(f"QQ 下载地址签名失败：{last_error}")


def _filename_from_url(url):
    name = unquote(urlsplit(url).path.rsplit("/", 1)[-1])
    return name or "QQ.exe"


def fetch():
    win = _load_pc_config()
    unsigned_url = _pick_windows_url(win)
    signed_url = _sign_url(unsigned_url)

    return {
        "name": "QQ",
        "version": win.get("version", "unknown"),
        "url": signed_url,
        # 保留未签名地址，下载前可随时重新签名
        "unsigned_url": unsigned_url,
        "filename": _filename_from_url(signed_url),
        # QQ CDN 连续下载每 10MB 会停顿约 0.7 秒，8MB 分段请求可避开该限制
        "range_size": 8 * 1024 * 1024,
    }


def refresh(info):
    """下载前重新签名，避免获取链接后等待过久导致签名过期。"""
    unsigned_url = info.get("unsigned_url")
    if not unsigned_url:
        parsed = urlsplit(info.get("url", ""))
        unsigned_url = parsed._replace(query="", fragment="").geturl()
    if not unsigned_url.startswith("https://"):
        raise RuntimeError("缺少有效的未签名下载地址")

    signed_url = _sign_url(unsigned_url)
    fresh = dict(info)
    fresh["url"] = signed_url
    fresh["unsigned_url"] = unsigned_url
    fresh["filename"] = _filename_from_url(signed_url)
    return fresh


if __name__ == "__main__":
    print(fetch())
