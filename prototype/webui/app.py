"""PyWebView 原型：用 Web 前端换掉 Tkinter，逻辑复用正式版模块。

运行：
    .\\.venv\\Scripts\\python.exe prototype\\webui\\app.py
"""

from __future__ import annotations

import base64
import io
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import webview  # noqa: E402
from PIL import Image  # noqa: E402

from core import settings_store  # noqa: E402
from core.script_loader import load_scripts  # noqa: E402
from download.downloader import DownloadTask  # noqa: E402
from download.manager import DownloadManager  # noqa: E402

def _web_dir() -> Path:
    if getattr(sys, "frozen", False):
        bundled = Path(getattr(sys, "_MEIPASS", ".")) / "web"
        if bundled.is_dir():
            return bundled
    return Path(__file__).resolve().parent / "web"


WEB_DIR = _web_dir()


def _icon_uri(path: Path | None) -> str:
    if not path or not path.is_file():
        return ""
    try:
        image = Image.open(path).convert("RGBA")
        image.thumbnail((96, 96), Image.LANCZOS)
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()
    except Exception:  # noqa: BLE001 - 图标坏了不影响列表
        return ""


class Api:
    def __init__(self):
        self.apps, self.errors = load_scripts()
        self.manager = DownloadManager(max_concurrent=3)
        self._lock = threading.Lock()
        self._icons: dict[str, str] = {}
        settings = settings_store.load(Path.home() / ".software_downloader_settings.json")
        self.out_dir = Path(settings["out_dir"])
        self.out_dir.mkdir(parents=True, exist_ok=True)

    # ---------- 列表 ----------
    def boot(self):
        cards, icons = [], {}
        for idx, app in enumerate(self.apps):
            uri = _icon_uri(app.get("icon"))
            icons[idx] = uri
            cards.append(
                {
                    "id": idx,
                    "name": app["name"],
                    "category": app["category"],
                    "icon": uri,
                }
            )
        categories = {}
        for card in cards:
            categories[card["category"]] = categories.get(card["category"], 0) + 1
        return {
            "apps": cards,
            "categories": [
                {"name": name, "count": count}
                for name, count in sorted(categories.items())
            ],
            "out_dir": str(self.out_dir),
            "errors": self.errors,
            "count": len(cards),
        }

    # ---------- 下载 ----------
    def download(self, ids):
        started = 0
        for idx in ids:
            idx = int(idx)
            if not 0 <= idx < len(self.apps):
                continue
            if idx in self.manager.tasks and self.manager.tasks[idx].status in (
                "waiting",
                "running",
                "paused",
            ):
                continue
            threading.Thread(target=self._fetch_and_submit, args=(idx,), daemon=True).start()
            started += 1
        return started

    def _fetch_and_submit(self, idx: int):
        app = self.apps[idx]
        try:
            info = app["module"].fetch() or {}
        except Exception as exc:  # noqa: BLE001 - 单个脚本失败不影响其它
            task = DownloadTask(idx, {"url": "", "name": app["name"], "filename": ""}, self.out_dir)
            task.status = "failed"
            task.error = f"取链失败: {exc}"
            with self._lock:
                self.manager.tasks[idx] = task
            return
        info.setdefault("name", app["name"])
        task = DownloadTask(idx, info, self.out_dir)
        self.manager.submit(task)

    def state(self):
        tasks = []
        with self._lock:
            items = list(self.manager.tasks.items())
        for idx, task in items:
            total = task.total_bytes or 0
            tasks.append(
                {
                    "id": idx,
                    "name": task.name or (self.apps[idx]["name"] if idx < len(self.apps) else ""),
                    "filename": task.filename,
                    "status": task.status,
                    "done": task.done_bytes,
                    "total": total,
                    "percent": round(task.done_bytes / total * 100, 1) if total else 0,
                    "speed": round(task.speed, 1),
                    "eta": task.eta,
                    "error": task.error,
                }
            )
        active = sum(1 for t in tasks if t["status"] in ("waiting", "running", "paused"))
        finished = sum(1 for t in tasks if t["status"] == "done")
        return {"tasks": tasks, "active": active, "finished": finished}

    def pause(self, idx):
        return self.manager.pause(int(idx))

    def resume(self, idx):
        return self.manager.resume(int(idx))

    def cancel(self, idx):
        return self.manager.cancel(int(idx))

    def open_task_dir(self, idx):
        import os

        task = self.manager.tasks.get(int(idx))
        target = self.out_dir
        if task and task.dest and task.dest.exists():
            target = task.dest.parent
        os.startfile(str(target))  # noqa: S606 - 原型里直接打开资源管理器

    def open_out_dir(self):
        import os

        os.startfile(str(self.out_dir))  # noqa: S606

    def shutdown(self):
        try:
            self.manager.shutdown()
        except Exception:  # noqa: BLE001
            pass


def main():
    api = Api()
    window = webview.create_window(
        "软件下载器",
        str(WEB_DIR / "index.html"),
        js_api=api,
        width=1180,
        height=760,
        min_size=(980, 640),
        background_color="#0f1115",
    )
    window.events.closed += api.shutdown
    webview.start(debug=False, http_server=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
