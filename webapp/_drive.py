"""调试用：自动点选软件、发起下载、切换页面，方便截图检查。"""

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

CLICK_TEXT = """
(label, scope) => {
  const root = document.querySelector(scope || 'body');
  const nodes = [...root.querySelectorAll('button, a, .row')];
  const hit = nodes.find((n) => n.textContent.replace(/\\s+/g, '').includes(label));
  if (!hit) return 'miss:' + label + ' (' + nodes.length + ')';
  hit.click();
  return 'ok:' + label;
}
"""


def run(window):
    def js(code):
        try:
            return window.evaluate_js(code)
        except Exception as exc:  # noqa: BLE001
            return f"ERR {exc}"

    time.sleep(3.0)
    print("click row:", js("(() => { const r = document.querySelectorAll('.row')[3]; if(!r) return 'no rows'; r.click(); return 'ok'; })()"), flush=True)

    for i in range(30):
        time.sleep(1.0)
        count = js("document.querySelectorAll('#detail button').length")
        if count:
            print(f"detail ready after {i + 1}s, buttons={count}", flush=True)
            break
    print("detail h3:", js("document.querySelector('#detail h3')?.textContent"), flush=True)
    print("click dl:", js(f"({CLICK_TEXT})('下载', '#detail')"), flush=True)

    time.sleep(4.0)
    print("click nav download:", js(f"({CLICK_TEXT})('下载', '.nav')"), flush=True)
    time.sleep(5.0)
    print("tasks:", js("document.querySelectorAll('.task').length"), flush=True)
    print("speed:", js("document.querySelector('#statSpeed')?.textContent"), flush=True)

    time.sleep(8.0)
    print("click nav settings:", js(f"({CLICK_TEXT})('设置', '.nav')"), flush=True)
    time.sleep(40.0)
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
        background_color="#f5f6f8",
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
