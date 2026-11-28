"""读取 Windows 系统代理设置，供下载器与脚本使用。"""

from __future__ import annotations

import os
import time

_CACHE_TTL = 30.0
_cache = {"at": 0.0, "proxies": {}}
_enabled = True


def set_enabled(enabled: bool) -> None:
    """设置里可以关掉，关掉后不再读取系统代理。"""
    global _enabled
    _enabled = bool(enabled)
    _cache["at"] = 0.0


def parse_proxy_server(value: str, default_port: int = 80) -> dict:
    """把注册表里的 ProxyServer 解析成 requests 需要的字典。

    支持两种写法：
        "127.0.0.1:7890"
        "http=127.0.0.1:7890;https=127.0.0.1:7890;ftp=..."
    """
    text = str(value or "").strip()
    if not text:
        return {}
    if "=" not in text:
        address = text if ":" in text else f"{text}:{default_port}"
        url = f"http://{address}"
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
            address = f"{address}:{default_port}"
        proxies[scheme] = f"http://{address}"
    return proxies


def system_proxies(use_cache: bool = True) -> dict:
    """返回当前系统代理；未启用或非 Windows 时返回空字典。"""
    if not _enabled or os.name != "nt":
        return {}
    now = time.monotonic()
    if use_cache and now - _cache["at"] < _CACHE_TTL:
        return dict(_cache["proxies"])

    proxies = {}
    try:
        import winreg

        key_path = r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
            enabled, _ = winreg.QueryValueEx(key, "ProxyEnable")
            if int(enabled):
                try:
                    server, _ = winreg.QueryValueEx(key, "ProxyServer")
                except FileNotFoundError:
                    server = ""
                proxies = parse_proxy_server(server)
    except (OSError, ValueError, ImportError):
        proxies = {}

    _cache["at"] = now
    _cache["proxies"] = proxies
    return dict(proxies)
