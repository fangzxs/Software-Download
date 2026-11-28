"""脚本公共工具：HTTP 请求、重定向解析、GitHub Release 资产选择。"""

import os
import re
import time
from urllib.parse import unquote, urlsplit

import requests

_PROXY_CACHE = {"at": 0.0, "proxies": {}}


def _parse_proxy_server(value, default_port=80):
    """把 Windows 注册表的 ProxyServer 解析成 requests 的 proxies。"""
    text = str(value or "").strip()
    if not text:
        return {}
    if "=" not in text:
        address = text if ":" in text else "%s:%d" % (text, default_port)
        url = "http://" + address
        return {"http": url, "https": url}
    proxies = {}
    for part in text.split(";"):
        if "=" not in part:
            continue
        scheme, address = part.split("=", 1)
        scheme = scheme.strip().lower()
        address = address.strip()
        if scheme not in ("http", "https", "ftp") or not address:
            continue
        if ":" not in address:
            address = "%s:%d" % (address, default_port)
        proxies[scheme] = "http://" + address
    return proxies


def system_proxies():
    """读取系统代理（30 秒缓存）；非 Windows 或未启用时返回空。"""
    if os.name != "nt":
        return {}
    now = time.monotonic()
    if now - _PROXY_CACHE["at"] < 30:
        return dict(_PROXY_CACHE["proxies"])
    proxies = {}
    try:
        import winreg

        path = r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
            enabled, _ = winreg.QueryValueEx(key, "ProxyEnable")
            if int(enabled):
                try:
                    server, _ = winreg.QueryValueEx(key, "ProxyServer")
                except FileNotFoundError:
                    server = ""
                proxies = _parse_proxy_server(server)
    except (OSError, ValueError, ImportError):
        proxies = {}
    _PROXY_CACHE["at"] = now
    _PROXY_CACHE["proxies"] = proxies
    return dict(proxies)

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)
HEADERS = {"User-Agent": UA}


def get(url, headers=None, retries=2, **kwargs):
    """带重试的 GET，避免偶发 SSL/连接错误导致获取失败。"""
    kwargs.setdefault("timeout", (5, 10))
    kwargs.setdefault("proxies", system_proxies() or None)
    last = None
    for attempt in range(retries):
        try:
            return requests.get(url, headers=headers or HEADERS, **kwargs)
        except requests.RequestException as exc:
            last = exc
            if attempt == retries - 1:
                raise
    raise last


def get_text(url, headers=None, **kwargs):
    r = get(url, headers=headers, **kwargs)
    r.raise_for_status()
    return r.text


def resolve(url, headers=None, retries=2):
    """跟随重定向，返回最终地址。"""
    return resolve_meta(url, headers, retries)[0]


def resolve_meta(url, headers=None, retries=2):
    """跟随重定向，返回 (最终地址, 响应头)。"""
    last = None
    for attempt in range(retries):
        try:
            with requests.get(
                url,
                headers=headers or HEADERS,
                timeout=(5, 10),
                allow_redirects=True,
                stream=True,
                proxies=system_proxies() or None,
            ) as r:
                r.raise_for_status()
                return r.url, dict(r.headers)
        except requests.RequestException as exc:
            last = exc
            if attempt == retries - 1:
                raise
    raise last


def filename_of(url):
    return unquote(urlsplit(url).path.rsplit("/", 1)[-1])


def pick(text, patterns):
    for pattern in patterns:
        m = re.search(pattern, text, re.I)
        if m:
            return m.group(1) if m.groups() else m.group(0)
    return None


def version_from(text, patterns, default="latest"):
    for pattern in patterns:
        m = re.search(pattern, text, re.I)
        if m:
            return m.group(1).strip(". -_") or default
    return default


def github_asset(repo, include, exclude=None, tag=None):
    """不依赖 GitHub API，从 releases 页面解析资产下载地址。"""
    if not tag:
        r = get(f"https://github.com/{repo}/releases/latest")
        r.raise_for_status()
        tag = r.url.rstrip("/").rsplit("/", 1)[-1]

    html = get_text(f"https://github.com/{repo}/releases/expanded_assets/{tag}")
    links = re.findall(r'href="(/[^"]+/releases/download/[^"]+)"', html)
    for link in links:
        name = link.rsplit("/", 1)[-1]
        if not re.search(include, name, re.I):
            continue
        if exclude and re.search(exclude, name, re.I):
            continue
        return tag, "https://github.com" + link, name
    raise RuntimeError(f"{repo} 在 {tag} 中没有匹配的安装包")
