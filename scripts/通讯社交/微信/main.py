import re

import requests

FILENAME_KEYWORDS = ("wechat", "weixin", "微信")

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)
DOWNLOAD_PAGE = "https://windows.weixin.qq.com/?lang=zh_CN"


def fetch():
    r = requests.get(
        DOWNLOAD_PAGE,
        headers={"User-Agent": UA},
        timeout=(5, 10),
    )
    r.raise_for_status()
    html = r.text

    # 示例：href="https://dldir1v6.qq.com/weixin/Universal/Windows/WeChatWin_4.2.1.exe"
    m = re.search(
        r"""href=["'](https://[^"']+WeChatWin_([\d.]+)\.exe)["']""",
        html,
    )

    if m:
        dl_url = m.group(1)
        version = m.group(2)
    else:
        # 兼容旧版链接 WeChatSetup_x86.exe
        m_old = re.search(
            r"""href=["'](https://[^"']+/WeChatSetup_x86\.exe)["']""",
            html,
        )
        if m_old:
            dl_url = m_old.group(1)
            v_m = re.search(r"下载\s*([\d.]+)", html)
            version = v_m.group(1) if v_m else "unknown"
        else:
            raise RuntimeError("未在页面中找到微信的下载链接，页面结构可能已变")

    return {
        "name": "微信",
        "version": version,
        "url": dl_url,
        "filename": dl_url.rsplit("/", 1)[-1],
    }


if __name__ == "__main__":
    print(fetch())
