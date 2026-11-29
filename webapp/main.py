"""软件下载器 · Web UI 入口。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import webview  # noqa: E402

from core.constants import APP_NAME  # noqa: E402
from webapp.api import WebApi  # noqa: E402


def web_dir() -> Path:
    if getattr(sys, "frozen", False):
        bundled = Path(getattr(sys, "_MEIPASS", ".")) / "webapp" / "web"
        if bundled.is_dir():
            return bundled
    return Path(__file__).resolve().parent / "web"


def main() -> int:
    api = WebApi()
    window = webview.create_window(
        APP_NAME,
        str(web_dir() / "index.html"),
        js_api=api,
        width=1180,
        height=760,
        min_size=(1000, 660),
        background_color="#f5f6f8",
    )
    api.attach(window)
    window.events.closed += api.shutdown
    webview.start(debug=False, http_server=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
