"""交互自检：分类筛选、搜索、多选、详情按钮。"""

from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import webview  # noqa: E402

from webapp.api import WebApi  # noqa: E402
from webapp.main import web_dir  # noqa: E402

STEPS = [
    ("初始行数", "document.querySelectorAll('.row').length"),
    ("点分类「浏览器」", "(() => { const a=[...document.querySelectorAll('#categories a')].find(x=>x.textContent.includes('浏览器')); a && a.click(); return document.querySelectorAll('.row').length; })()"),
    ("点回「全部软件」", "(() => { const a=[...document.querySelectorAll('#categories a')][0]; a.click(); return document.querySelectorAll('.row').length; })()"),
    ("搜索 chrome", "(() => { const i=document.querySelector('#search'); i.value='chrome'; i.dispatchEvent(new Event('input')); return document.querySelectorAll('.row').length; })()"),
    ("清空搜索", "(() => { const i=document.querySelector('#search'); i.value=''; i.dispatchEvent(new Event('input')); return document.querySelectorAll('.row').length; })()"),
    ("勾选前两个", "(() => { const t=[...document.querySelectorAll('.row .tick')].slice(0,2); t.forEach(x=>x.click()); return document.querySelector('#downloadPicked').textContent; })()"),
    ("取消勾选", "(() => { [...document.querySelectorAll('.row .tick')].slice(0,2).forEach(x=>x.click()); return document.querySelector('#downloadPicked').textContent; })()"),
]


def run(window):
    def js(code):
        try:
            return window.evaluate_js(code)
        except Exception as exc:  # noqa: BLE001
            return f"ERR {exc}"

    time.sleep(3.5)
    for label, code in STEPS:
        print(f"{label}: {js(code)}", flush=True)
        time.sleep(0.8)
    time.sleep(0.5)
    window.destroy()


def main() -> int:
    api = WebApi()
    window = webview.create_window(
        "软件下载器",
        str(web_dir() / "index.html"),
        js_api=api,
        width=1180,
        height=760,
        min_size=(1000, 660),
    )
    api.attach(window)
    threading.Thread(target=run, args=(window,), daemon=True).start()
    try:
        webview.start(debug=False, http_server=True)
    finally:
        api.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
