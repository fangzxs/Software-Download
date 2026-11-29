"""把带 hash 切换的单文件稿拆成三个真正独立的页面。

每个方案生成三份：
    v1-software.html / v1-download.html / v1-settings.html
导航链接改成真实文件跳转。
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MOCKUPS = ROOT / "prototype" / "mockups"

VARIANTS = ("v1-clean", "v2-warm", "v3-dense-light")
PAGES = ("software", "download", "settings")
TITLES = {"software": "软件", "download": "下载", "settings": "设置"}


def between(html: str, start_marker: str, end_marker: str) -> str:
    start = html.index(start_marker)
    end = html.index(end_marker, start) + len(end_marker)
    return html[start:end]


def nav_for(appbar: str, prefix: str, current: str) -> str:
    pattern = re.compile(
        r'<a href="#(software|download|settings)"([^>]*)>(.*?)</a>', re.S
    )

    def repl(match: re.Match) -> str:
        page, _attrs, inner = match.groups()
        inner = re.sub(r'\s*data-page="[^"]*"', "", inner)
        cls = ' class="active"' if page == current else ""
        return f'<a href="{prefix}-{page}.html"{cls}>{inner.strip()}</a>'

    return pattern.sub(repl, appbar)


def main() -> int:
    for variant in VARIANTS:
        prefix = variant.split("-")[0]
        html = (MOCKUPS / f"{variant}.html").read_text(encoding="utf-8")
        style = between(html, "<style>", "</style>")
        appbar = between(html, '<header class="appbar">', "</header>")

        for page in PAGES:
            marker = f'<section class="page on" id="page-{page}">'
            if marker not in html:
                marker = f'<section class="page" id="page-{page}">'
            section = between(html, marker, "</section>")
            section = section.replace(marker, '<section class="page on">', 1)

            bar = nav_for(appbar, prefix, page)
            out = (
                '<!DOCTYPE html>\n<html lang="zh-CN">\n<head>\n<meta charset="utf-8" />\n'
                f"<title>{prefix} · {TITLES[page]}</title>\n{style}\n</head>\n<body>\n"
                f"{bar}\n{section}\n</body>\n</html>\n"
            )
            (MOCKUPS / f"{prefix}-{page}.html").write_text(out, encoding="utf-8")
        print(f"{prefix}: 3 页已生成")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
