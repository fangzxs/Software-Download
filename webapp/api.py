"""Web UI 后端：把 core / download 的能力暴露给前端。"""

from __future__ import annotations

import base64
import io
import os
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PIL import Image  # noqa: E402

from core import proxy, session, settings_store  # noqa: E402
from core.constants import APP_NAME, APP_VERSION  # noqa: E402
from core.script_loader import load_scripts, scripts_source  # noqa: E402
from download.downloader import DownloadTask  # noqa: E402
from download.manager import DownloadManager  # noqa: E402

SETTINGS_FILE = Path.home() / ".software_downloader_settings.json"
TASKS_FILE = Path.home() / ".software_downloader_tasks.json"


class WebApi:
    def __init__(self):
        self.items, self.errors = load_scripts()
        self.settings = settings_store.load(SETTINGS_FILE)
        proxy.set_enabled(self.settings.get("use_system_proxy", True))
        self.out_dir = Path(self.settings["out_dir"])
        self.out_dir.mkdir(parents=True, exist_ok=True)

        self.manager = DownloadManager(
            max_concurrent=int(self.settings.get("max_concurrent", 3))
        )
        self._lock = threading.Lock()
        self._icons: dict[int, str] = {}
        self._details: dict[int, dict] = {}
        self._detail_errors: dict[int, str] = {}
        self.completed: list[dict] = []
        self._window = None

    def attach(self, window):
        self._window = window

    # ---------- 基础信息 ----------
    def boot(self):
        apps = []
        for idx, item in enumerate(self.items):
            apps.append(
                {
                    "id": idx,
                    "name": item["name"],
                    "category": item["category"],
                    "icon": self._icon(idx),
                }
            )
        counts: dict[str, int] = {}
        for app in apps:
            counts[app["category"]] = counts.get(app["category"], 0) + 1
        self.restore_tasks()
        return {
            "apps": apps,
            "categories": [
                {"name": name, "count": n} for name, n in sorted(counts.items())
            ],
            "settings": dict(self.settings),
            "out_dir": str(self.out_dir),
            "version": APP_VERSION,
            "app_name": APP_NAME,
            "scripts_source": scripts_source(),
            "frozen": bool(getattr(sys, "frozen", False)),
            "errors": self.errors,
            "completed": self._completed_view(),
        }

    def _icon(self, idx: int) -> str:
        if idx in self._icons:
            return self._icons[idx]
        uri = ""
        path = self.items[idx].get("icon")
        if path and Path(path).is_file():
            try:
                image = Image.open(path).convert("RGBA")
                image.thumbnail((96, 96), Image.LANCZOS)
                buffer = io.BytesIO()
                image.save(buffer, format="PNG")
                uri = "data:image/png;base64," + base64.b64encode(
                    buffer.getvalue()
                ).decode()
            except Exception:  # noqa: BLE001 - 坏图标不该影响列表
                uri = ""
        self._icons[idx] = uri
        return uri

    # ---------- 详情 ----------
    def detail(self, idx: int):
        idx = int(idx)
        if idx in self._details:
            return self._details[idx]
        if idx in self._detail_errors:
            return {"ok": False, "error": self._detail_errors[idx]}
        if not 0 <= idx < len(self.items):
            return {"ok": False, "error": "无效的脚本索引"}

        item = self.items[idx]
        try:
            info = item["module"].fetch() or {}
        except Exception as exc:  # noqa: BLE001 - 单个脚本失败给出提示即可
            self._detail_errors[idx] = str(exc)
            return {"ok": False, "error": f"解析失败：{exc}"}

        data = {
            "ok": True,
            "id": idx,
            "name": info.get("name") or item["name"],
            "category": item["category"],
            "version": str(info.get("version") or ""),
            "filename": info.get("filename") or "",
            "url": info.get("url") or "",
            "icon": self._icon(idx),
            "source": str(Path(item["icon"]).parent.name) if item.get("icon") else item["name"],
            "range": bool(info.get("range_size") or info.get("segment_workers")),
        }
        self._details[idx] = data
        return data

    def refresh_detail(self, idx: int):
        self._details.pop(int(idx), None)
        self._detail_errors.pop(int(idx), None)
        return self.detail(idx)

    # ---------- 下载 ----------
    def download(self, ids):
        started = 0
        for idx in ids:
            idx = int(idx)
            if not 0 <= idx < len(self.items):
                continue
            existing = self.manager.tasks.get(idx)
            if existing and existing.status in ("waiting", "running", "paused"):
                continue
            threading.Thread(
                target=self._fetch_and_submit, args=(idx,), daemon=True
            ).start()
            started += 1
        return started

    def _fetch_and_submit(self, idx: int):
        item = self.items[idx]
        try:
            info = dict(item["module"].fetch() or {})
        except Exception as exc:  # noqa: BLE001
            task = DownloadTask(
                idx, {"url": "", "name": item["name"], "filename": ""}, self.out_dir
            )
            task.status = "failed"
            task.error = f"取链失败：{exc}"
            with self._lock:
                self.manager.tasks[idx] = task
            return

        info.setdefault("name", item["name"])
        info["_module"] = item["module"]
        task = DownloadTask(idx, info, self.out_dir)
        if self.manager.submit(task):
            with self._lock:
                self.manager.tasks[idx] = task

    def state(self):
        tasks = []
        speed = 0.0
        for idx, task in list(self.manager.tasks.items()):
            total = task.total_bytes or 0
            done = task.done_bytes or 0
            speed += task.speed or 0
            tasks.append(
                {
                    "id": idx,
                    "name": task.name or self._name_of(idx),
                    "filename": task.filename,
                    "status": task.status,
                    "done": done,
                    "total": total,
                    "percent": round(done / total * 100, 1) if total else 0,
                    "speed": round(task.speed or 0, 1),
                    "eta": task.eta or 0,
                    "error": task.error or "",
                }
            )
        running = sum(1 for t in tasks if t["status"] == "running")
        waiting = sum(1 for t in tasks if t["status"] == "waiting")
        done_count = sum(1 for t in tasks if t["status"] == "done")
        return {
            "tasks": tasks,
            "speed": round(speed, 1),
            "running": running,
            "waiting": waiting,
            "done_count": done_count,
            "completed": self._completed_view(),
        }

    def _name_of(self, idx: int) -> str:
        return self.items[idx]["name"] if 0 <= idx < len(self.items) else ""

    def _completed_view(self):
        return [
            {
                "name": r.get("name") or "",
                "filename": r.get("filename") or "",
                "path": r.get("path") or "",
                "size": int(r.get("size") or 0),
            }
            for r in self.completed
        ]

    def pause(self, idx):
        return self.manager.pause(int(idx))

    def resume(self, idx):
        return self.manager.resume(int(idx))

    def cancel(self, idx):
        return self.manager.cancel(int(idx))

    def open_task_dir(self, idx):
        task = self.manager.tasks.get(int(idx))
        target = self.out_dir
        if task and task.dest and task.dest.exists():
            target = task.dest.parent
        self._open(target)

    def open_out_dir(self):
        self._open(self.out_dir)

    def open_path(self, path):
        self._open(Path(path))

    def open_scripts_dir(self):
        from core.script_loader import SCRIPTS_DIR

        self._open(Path(SCRIPTS_DIR))

    def clear_completed(self):
        self.completed = []
        self.save_tasks()

    @staticmethod
    def _open(path: Path):
        try:
            os.startfile(str(path))  # noqa: S606 - 资源管理器
        except OSError:
            pass

    # ---------- 设置 ----------
    def update_settings(self, patch: dict):
        allowed = {
            "out_dir",
            "max_concurrent",
            "use_system_proxy",
            "notify_done",
            "open_after_done",
            "auto_fetch",
        }
        changed_out = False
        for key, value in (patch or {}).items():
            if key not in allowed:
                continue
            if key == "out_dir":
                value = settings_store.sanitize_out_dir(value)
                changed_out = value != self.settings.get("out_dir")
            if key == "max_concurrent":
                value = max(1, min(8, int(value)))
                self.manager.set_max_concurrent(value)
            if key == "use_system_proxy":
                proxy.set_enabled(bool(value))
            self.settings[key] = value

        if changed_out:
            self.out_dir = Path(self.settings["out_dir"])
            self.out_dir.mkdir(parents=True, exist_ok=True)

        settings_store.save(SETTINGS_FILE, self.settings)
        return dict(self.settings)

    def pick_dir(self):
        if self._window is None:
            return ""
        import webview

        result = self._window.create_file_dialog(webview.FOLDER_DIALOG)
        if not result:
            return ""
        return str(result[0])

    # ---------- 任务恢复与保存 ----------
    def restore_tasks(self):
        active, completed = session.load(TASKS_FILE)
        by_name = {item["name"]: idx for idx, item in enumerate(self.items)}

        self.completed = []
        for record in completed:
            path = record.get("path") or ""
            if path and not Path(path).is_file():
                continue
            idx = self._resolve(record, by_name)
            if idx is None:
                continue
            self.completed.append(record)

        for record in active:
            idx = self._resolve(record, by_name)
            if idx is None:
                continue
            info = dict(record.get("info") or {})
            info["_module"] = self.items[idx]["module"]
            info.setdefault("url", record.get("url") or "")
            info.setdefault("filename", record.get("filename") or self.items[idx]["name"])
            task = DownloadTask(idx, info, Path(record.get("out_dir") or self.out_dir))

            part = record.get("part")
            dest = record.get("dest")
            if part:
                task.tmp = Path(part)
                task.dest = Path(dest) if dest else task.tmp.with_name(task.tmp.name[:-5])
            elif dest:
                task.dest = Path(dest)
                task.tmp = task.dest.with_name(task.dest.name + ".part")

            if dest and Path(dest).is_file():
                task.dest = Path(dest)
                task.result_path = Path(dest)
                task.total_bytes = int(record.get("total_bytes") or 0)
                task.done_bytes = task.total_bytes
                task.status = "done"
                self.manager.tasks[idx] = task
                self.completed.append(
                    session.completed_record(task, item_name=self.items[idx]["name"])
                )
                continue

            if (
                not part
                or not session.has_valid_part(record)
                or not task.tmp
                or not task.tmp.is_file()
            ):
                continue
            task.status = "waiting"
            task.done_bytes = int(record.get("done_bytes") or 0)
            task.total_bytes = int(record.get("total_bytes") or 0)
            if self.manager.submit(task):
                with self._lock:
                    self.manager.tasks[idx] = task

    @staticmethod
    def _resolve(record: dict, by_name: dict):
        item_name = record.get("item_name")
        if item_name and item_name in by_name:
            return by_name[item_name]
        name = record.get("name") or ""
        if name in by_name:
            return by_name[name]
        folded = name.lower()
        for candidate, idx in by_name.items():
            low = candidate.lower()
            if low.startswith(folded) or folded.startswith(low):
                return idx
        return None

    def save_tasks(self, include_cancelled: bool = True):
        active = []
        for task in list(self.manager.tasks.values()):
            if task.status in ("waiting", "running", "paused") or (
                include_cancelled and task.status == "cancelled" and task.keep_files
            ):
                active.append(session.active_record(task, item_name=self._name_of(task.idx)))

        records = list(self.completed)
        for task in list(self.manager.tasks.values()):
            if task.status == "done":
                records.append(session.completed_record(task, item_name=self._name_of(task.idx)))
        session.save(TASKS_FILE, active, records)

    def shutdown(self):
        for task in list(self.manager.tasks.values()):
            if task.status in ("waiting", "running", "paused"):
                task.keep_files = True
        try:
            self.save_tasks()
        except Exception:  # noqa: BLE001
            pass
        try:
            self.manager.shutdown()
        except Exception:  # noqa: BLE001
            pass
