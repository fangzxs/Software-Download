import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import webview  # noqa: E402

from app import WEB_DIR, Api  # noqa: E402

JS = """
(() => {
  const box = (id) => {
    const el = document.getElementById(id);
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return {w: Math.round(r.width), h: Math.round(r.height), left: Math.round(r.left), right: Math.round(r.right)};
  };
  return JSON.stringify({
    dpr: window.devicePixelRatio,
    inner: [window.innerWidth, window.innerHeight],
    bodyScroll: [document.body.scrollWidth, document.body.scrollHeight],
    main: box('grid') ? document.querySelector('.main').getBoundingClientRect().width : 0,
    gridWrap: document.querySelector('.grid-wrap').getBoundingClientRect().width,
    grid: box('grid'),
    topbar: document.querySelector('.topbar').getBoundingClientRect().width,
    actions: box('selected'),
    btn: box('downloadBtn'),
    cards: document.querySelectorAll('.card').length,
  }, null, 2);
})()
"""


def main():
    api = Api()
    window = webview.create_window(
        "dbg", str(WEB_DIR / "index.html"), js_api=api, width=1180, height=760
    )

    def report():
        time.sleep(3.5)
        try:
            print(window.evaluate_js(JS), flush=True)
        except Exception as exc:  # noqa: BLE001
            print("eval failed", exc, flush=True)
        window.destroy()

    threading.Thread(target=report, daemon=True).start()
    webview.start(debug=False, http_server=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
