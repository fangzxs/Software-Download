"""截图用：开一个临时下载目录，触发两个真实任务，抓图后清理。"""

import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import webview  # noqa: E402

from app import WEB_DIR, Api  # noqa: E402

WANTED = ("Visual Studio", "语雀", "7-Zip")


def main():
    tmp = Path(tempfile.mkdtemp(prefix="webui-demo-"))
    api = Api()
    api.out_dir = tmp
    api.out_dir.mkdir(parents=True, exist_ok=True)

    window = webview.create_window(
        "软件下载器",
        str(WEB_DIR / "index.html"),
        js_api=api,
        width=1180,
        height=760,
        min_size=(980, 640),
        background_color="#0f1115",
    )

    def drive():
        time.sleep(3.0)
        ids = [i for i, app in enumerate(api.apps) if app["name"] in WANTED]
        print("start", ids, flush=True)
        api.download(ids)
        time.sleep(9.0)
        try:
            print(window.evaluate_js("document.querySelectorAll('.task').length"), flush=True)
        except Exception as exc:  # noqa: BLE001
            print("eval", exc, flush=True)

    threading.Thread(target=drive, daemon=True).start()
    try:
        webview.start(debug=False, http_server=True)
    finally:
        api.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
