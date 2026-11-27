"""主窗口：串联页面、下载调度、脚本与设置。"""

import json
import os
import queue
import tempfile
import threading
import time
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageDraw, ImageTk

from core import session
from core.constants import APP_NAME
from core.script_loader import SCRIPTS_DIR, load_scripts
from core.utils import (
    atomic_write_text,
    fmt_size,
    fmt_speed,
    local_version_state,
    safe_name,
)
from download.downloader import DownloadTask, clean_task_files
from download.manager import DownloadManager

from .download import DownloadPage
from .log import LogPage
from .settings import SettingsPage
from .software import SoftwarePage
from .theme import (
    BG,
    BLUE,
    GREEN,
    MUTED,
    SIDEBAR,
    SUBTLE,
    TEXT,
    WHITE,
    app_icon_path,
    f,
)
from .widgets import NavItem, Tooltip

# 获取链接的并发线程数：脚本多为一次 HTTP 请求，可以开大一些
FETCH_WORKERS = 12
# 获取结果缓存时长（秒）：启动时如果缓存还新鲜就不重复请求
FETCH_CACHE_TTL = 600


class App(tk.Tk):
    # 任务持久化文件（可在测试中替换）
    tasks_file = Path.home() / ".software_downloader_tasks.json"

    def __init__(self):
        super().__init__()
        self.title(APP_NAME)
        self.geometry("1200x830")
        self.minsize(1000, 640)
        self.configure(bg=BG)
        self._alive = True
        self._icons = {}
        self._toast_job = None
        self._poll_id = None
        self._poll_count = 0
        self._completed_since_idle = False
        self.current_page = "software"
        self.settings_file = Path.home() / ".software_downloader_settings.json"
        self.history_file = Path.home() / ".software_downloader_history.json"
        self.fetch_cache_file = Path.home() / ".software_downloader_fetch.json"
        self.tasks_file = type(self).tasks_file
        local_app = os.environ.get("LOCALAPPDATA") or str(Path.home())
        self.log_file = Path(local_app) / "SoftwareDownloader" / "app.log"
        self.settings = self._load_settings()
        self.out_dir = self._sanitize_out_dir(self.settings["out_dir"])
        if self.out_dir != self.settings["out_dir"]:
            self.settings["out_dir"] = self.out_dir
            self._save_settings()
        try:
            Path(self.out_dir).mkdir(parents=True, exist_ok=True)
        except OSError:
            self.out_dir = str(Path.home() / "Downloads" / "SoftwareDownloader")
            self.settings["out_dir"] = self.out_dir
            self._save_settings()
            Path(self.out_dir).mkdir(parents=True, exist_ok=True)
        self.download_history = self._load_history()
        self.items = []
        self.results = {}
        self.fetch_errors = {}
        self.downloaded_path = {}
        self.software = []
        self.script_errors = []
        self.fetch_busy = False
        self.fetch_total = 0
        self.fetch_done = 0
        self.fetch_cancel = threading.Event()
        self.fetch_silent = False
        self.fetch_cached_at = 0.0
        self._cards_dirty = True
        self.completed_records = []
        self._pending_download = set()
        self.fetch_q = queue.Queue()
        self.tooltip = Tooltip(self)
        self.manager = DownloadManager(self.settings.get("max_concurrent", 2))
        self._load_items()
        self._load_fetch_cache()
        self._style()
        self._icon()
        self._shell()
        self._restore_tasks()
        self._center()
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.bind_all("<MouseWheel>", self._wheel)
        self._poll_id = self.after(150, self.poll)
        # 启动时自动获取链接（可在设置里关闭）
        self.after(400, self._auto_fetch_if_enabled)

    # ---------- 设置与历史 ----------

    @staticmethod
    def _sanitize_out_dir(raw):
        """保存目录落在临时目录时退回默认目录，避免被系统清理后无法下载。"""
        default = str(Path.home() / "Downloads" / "SoftwareDownloader")
        if not raw:
            return default
        try:
            resolved = Path(raw).expanduser().resolve()
            temp_root = Path(tempfile.gettempdir()).resolve()
        except OSError:
            return str(raw)
        try:
            resolved.relative_to(temp_root)
        except ValueError:
            return str(resolved)
        # 临时目录仍然存在时保留（例如自检），不存在才回退
        if resolved.is_dir():
            return str(resolved)
        return default

    def _load_settings(self):
        default_dir = str(Path.home() / "Downloads" / "SoftwareDownloader")
        data = {}
        try:
            raw = json.loads(self.settings_file.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                data = raw
        except (OSError, ValueError):
            pass
        out_dir = str(data.get("out_dir") or default_dir)
        try:
            max_concurrent = int(data.get("max_concurrent", 2))
        except (TypeError, ValueError):
            max_concurrent = 2
        return {
            "out_dir": out_dir,
            "max_concurrent": max(1, min(8, max_concurrent)),
            "notify_done": bool(data.get("notify_done", True)),
            "open_after_done": bool(data.get("open_after_done", False)),
            "auto_fetch": bool(data.get("auto_fetch", True)),
        }

    def _auto_fetch_if_enabled(self):
        """启动后按设置自动获取一次链接；缓存仍新鲜时跳过。"""
        if not self._alive:
            return
        if not self.settings.get("auto_fetch", True):
            return
        if self.fetch_busy or not self.items:
            return
        if self.results and self._cache_fresh():
            self.log("沿用上次获取的链接（缓存未过期），如需刷新请点“获取最新链接”")
            return
        self.log("启动时自动获取链接（后台）")
        self.start_fetch(silent=True)

    # ---------- 获取结果缓存 ----------

    def _cache_fresh(self):
        if not self.fetch_cached_at:
            return False
        return (time.time() - self.fetch_cached_at) < FETCH_CACHE_TTL

    def _load_fetch_cache(self):
        """启动时读取上次获取结果，新鲜就直接展示版本号。"""
        try:
            data = json.loads(self.fetch_cache_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if not isinstance(data, dict):
            return
        saved_at = data.get("saved_at")
        cached = data.get("items")
        if (
            isinstance(saved_at, bool)
            or not isinstance(saved_at, (int, float))
            or saved_at <= 0
            or not isinstance(cached, dict)
        ):
            return
        age = time.time() - float(saved_at)
        if age < 0 or age >= FETCH_CACHE_TTL:
            return

        by_name = {
            item["name"]: idx for idx, item in enumerate(self.items)
        }
        restored = 0
        for name, info in cached.items():
            idx = by_name.get(name)
            if idx is None or not isinstance(info, dict):
                continue
            url = info.get("url")
            filename = info.get("filename")
            if (
                not isinstance(url, str)
                or not url.startswith(("http://", "https://"))
                or not isinstance(filename, str)
                or not filename.strip()
            ):
                continue
            merged = dict(info)
            merged["name"] = str(merged.get("name") or self.items[idx]["name"])
            merged["version"] = str(merged.get("version") or "latest")
            merged["_module"] = self.items[idx]["module"]
            self.results[idx] = merged
            restored += 1
        if restored:
            self.fetch_cached_at = float(saved_at)
            self.log(f"已恢复 {restored} 个上次获取的链接")

    def _save_fetch_cache(self):
        payload = {
            "saved_at": time.time(),
            "items": {
                self.items[idx]["name"]: {
                    key: value
                    for key, value in info.items()
                    if key != "_module"
                }
                for idx, info in self.results.items()
            },
        }
        atomic_write_text(
            self.fetch_cache_file,
            json.dumps(payload, ensure_ascii=False, indent=2),
        )

    def _update_fetch_hint(self):
        page = self.pages.get("software")
        if page is None:
            return
        if not self.fetch_cached_at:
            page.set_fetch_hint("")
            return
        stamp = time.strftime("%H:%M", time.localtime(self.fetch_cached_at))
        page.set_fetch_hint(f"上次获取 {stamp}")

    def _mark_cards_dirty(self):
        self._cards_dirty = True

    def set_setting(self, key, value):
        self.settings[key] = value
        self._save_settings()
        # 刚打开“启动时自动获取”且还没获取过时，立即获取一次
        if (
            key == "auto_fetch"
            and value
            and not self.fetch_busy
            and not self.results
            and self.items
        ):
            self.log("已开启启动自动获取，立即获取链接")
            self.start_fetch()

    def _save_settings(self):
        atomic_write_text(
            self.settings_file,
            json.dumps(self.settings, ensure_ascii=False, indent=2),
        )

    def _load_history(self):
        try:
            data = json.loads(self.history_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        if not isinstance(data, dict):
            return {}
        return {
            str(key): str(value)
            for key, value in data.items()
            if isinstance(key, str) and isinstance(value, str)
        }

    def _save_history(self):
        atomic_write_text(
            self.history_file,
            json.dumps(self.download_history, ensure_ascii=False, indent=2),
        )

    def _load_items(self):
        self.items, self.script_errors = load_scripts()
        self.results.clear()
        self.fetch_errors.clear()
        self.downloaded_path.clear()
        for idx, item in enumerate(self.items):
            path = self.download_history.get(item["name"])
            if path and Path(path).is_file():
                self.downloaded_path[idx] = Path(path)
        # 历史记录里没有的本地安装包，也按脚本关键词识别出来
        for idx in range(len(self.items)):
            if idx not in self.downloaded_path:
                found = self.find_downloaded_file(idx)
                if found is not None:
                    self.downloaded_path[idx] = found
        self.software = [self._make_view(idx) for idx in range(len(self.items))]

    # ---------- 视图数据 ----------

    def _status_text(self, idx):
        task = self.manager.tasks.get(idx)
        if task is not None:
            if task.status == "running":
                pct = (
                    task.done_bytes * 100 // task.total_bytes if task.total_bytes else 0
                )
                return f"下载中 {pct}%"
            return {
                "paused": "已暂停",
                "waiting": "排队中",
                "done": "已下载",
                "failed": "下载失败",
                "cancelled": "已取消",
            }.get(task.status, task.status)
        if idx in self.fetch_errors:
            return "获取失败"
        version = (self.results.get(idx) or {}).get("version", "")
        path = self.downloaded_path.get(idx)
        if path and Path(path).is_file():
            return self._local_status(path, version)
        if idx in self.results:
            filename = self.results[idx].get("filename")
            if filename:
                candidate = Path(self.out_dir) / safe_name(filename)
                if candidate.is_file():
                    self.downloaded_path[idx] = candidate
                    return self._local_status(candidate, version)
            return "已获取"
        return "未获取"

    @staticmethod
    def _local_status(path, version):
        """本地已有文件时区分“已下载”和“已下载旧版”。"""
        state = local_version_state(Path(path).name, version)
        return "已下载旧版" if state == "older" else "已下载"

    def _make_view(self, idx):
        item = self.items[idx]
        info = self.results.get(idx) or {}
        task = self.manager.tasks.get(idx)
        size = fmt_size(task.total_bytes) if task and task.total_bytes else ""
        return {
            "id": idx,
            "name": item["name"],
            "version": info.get("version", "-") or "-",
            "category": item.get("category", "其他"),
            "source": item.get("source", "本地"),
            "status": self._status_text(idx),
            "filename": info.get("filename", "-") or "-",
            "size": size,
            "icon": item.get("icon") or item["name"],
        }

    def card_view(self, idx):
        if not (0 <= idx < len(self.software)):
            return None
        view = self.software[idx]
        view.update(self._make_view(idx))
        return view

    def item_icon(self, idx):
        if 0 <= idx < len(self.items):
            return self.items[idx].get("icon") or self.items[idx]["name"]
        return None

    # ---------- 获取链接 ----------

    def start_fetch(self, silent=False):
        if self.fetch_busy or not self.items:
            return
        self.fetch_busy = True
        self.fetch_silent = bool(silent)
        self.fetch_cancel.clear()
        self.fetch_total = len(self.items)
        self.fetch_done = 0
        page = self.pages["software"]
        if self.fetch_silent:
            # 后台静默获取：不占状态栏、不逐张刷卡片
            page.set_fetch_hint("后台更新中...")
            self.log(f"后台获取链接（{self.fetch_total} 个）")
        else:
            page.btn_fetch.command = self.cancel_fetch
            page.btn_fetch.set_enabled(True)
            page.btn_fetch.set_text(f"停止获取 0/{self.fetch_total}")
            page.set_fetch_progress(0, self.fetch_total)
            self.log(
                f"开始获取全部链接（{self.fetch_total} 个，并发 {FETCH_WORKERS}）"
            )
            self._update_status()

        self._run_fetch(range(len(self.items)), cancellable=True)

    def _run_fetch(self, indices, cancellable):
        """Run script fetch() calls in a background thread and queue results."""

        def worker():
            workers = FETCH_WORKERS if cancellable else 1
            executor = ThreadPoolExecutor(max_workers=workers)
            cancelled = False
            try:
                future_map = {
                    executor.submit(self.items[idx]["module"].fetch): idx
                    for idx in indices
                }
                for future in as_completed(future_map):
                    if cancellable and self.fetch_cancel.is_set():
                        cancelled = True
                        break
                    idx = future_map[future]
                    try:
                        self.fetch_q.put(("fetch_ok", idx, future.result()))
                    except Exception as exc:  # noqa: BLE001 - 脚本异常要回传界面
                        self.fetch_q.put(("fetch_err", idx, str(exc)))
            finally:
                executor.shutdown(wait=False, cancel_futures=True)
                if cancellable:
                    self.fetch_q.put(("fetch_done", cancelled))

        threading.Thread(target=worker, daemon=True).start()

    def cancel_fetch(self):
        if not self.fetch_busy:
            return
        self.fetch_cancel.set()
        self.log("正在停止获取链接...")

    def fetch_one(self, idx):
        """单个软件重新获取链接。"""
        if not (0 <= idx < len(self.items)) or self.fetch_busy:
            return
        self.log(f"{self.items[idx]['name']}：重新获取链接")
        self._run_fetch([idx], cancellable=False)

    def _handle_fetch_event(self, packet):
        kind = packet[0]
        if kind == "fetch_ok":
            _, idx, info = packet
            self.results[idx] = info
            self.fetch_errors.pop(idx, None)
            self.find_downloaded_file(idx)
            self.log(f"{self.items[idx]['name']}：链接获取成功")
            if idx in self._pending_download:
                self._pending_download.discard(idx)
                if not self._pending_download:
                    self.after(80, self._resume_pending_download)
            if not self.fetch_silent:
                self.pages["software"].refresh_card(idx)
            self._mark_cards_dirty()
            self._advance_fetch()
        elif kind == "fetch_err":
            _, idx, error = packet
            self.results.pop(idx, None)
            self.fetch_errors[idx] = error
            self.log(f"{self.items[idx]['name']} 获取失败：{error}", True)
            if not self.fetch_silent:
                self.pages["software"].refresh_card(idx)
            self._mark_cards_dirty()
            self._advance_fetch()
        elif kind == "fetch_done":
            cancelled = bool(packet[1]) if len(packet) > 1 else False
            self.fetch_busy = False
            page = self.pages["software"]
            page.btn_fetch.command = self.start_fetch
            page.btn_fetch.set_enabled(True)
            if not self.fetch_silent:
                page.clear_fetch_progress()
            page.refresh_cards()
            self._cards_dirty = False
            failed = len(self.fetch_errors)
            summary = f"已获取 {len(self.results)} 个"
            if failed:
                summary += f"，{failed} 个失败"
            if cancelled:
                summary = "已停止获取：" + summary
            page.selected_label.configure(text=f"已选 {len(page.selected)} 项")
            self.log(("获取已取消：" if cancelled else "全部链接获取结束：") + summary)
            if not self.fetch_silent:
                self.toast(summary)
            if not cancelled:
                self._save_fetch_cache()
                self.fetch_cached_at = time.time()
            self._update_fetch_hint()
            self._update_status()


    def _advance_fetch(self):
        """更新获取进度；静默模式下不碰界面。"""
        self.fetch_done = min(self.fetch_total, self.fetch_done + 1)
        if self.fetch_silent:
            return
        if self.fetch_done % 3 == 0 or self.fetch_done == self.fetch_total:
            self.pages["software"].set_fetch_progress(self.fetch_done, self.fetch_total)
            self._update_status()

    # ---------- 下载 ----------

    def _task_info(self, idx):
        info = dict(self.results[idx])
        info["_module"] = self.items[idx]["module"]
        return info

    # ---------- 任务持久化 ----------

    def _item_name(self, idx):
        """Script folder name for an index (stable key for persisted tasks)."""
        if 0 <= idx < len(self.items):
            return self.items[idx]["name"]
        return ""

    def _resolve_record_index(self, record, by_name):
        """Match a saved record back to a script index.

        Scripts may return a product name ("WPS Office") that differs from the
        folder name ("WPS"), so prefer the stored folder name and only then
        fall back to the product name, index and prefix matching.
        """
        item_name = str(record.get("item_name") or "")
        if item_name in by_name:
            return by_name[item_name]

        name = str(record.get("name") or "").strip()
        if name in by_name:
            return by_name[name]

        saved_idx = record.get("idx")
        if isinstance(saved_idx, int) and 0 <= saved_idx < len(self.items):
            return saved_idx

        folded = name.casefold()
        if folded:
            for idx, item in enumerate(self.items):
                candidate = item["name"].casefold()
                if folded.startswith(candidate) or candidate.startswith(folded):
                    return idx
        return None

    def _restore_tasks(self):
        """启动时恢复上次未完成的下载和已完成列表。"""
        active, completed = session.load(self.tasks_file)
        page = self.pages["download"]

        by_name = {item["name"]: idx for idx, item in enumerate(self.items)}
        kept = []
        for record in completed:
            path = record.get("path") or ""
            if path and not Path(path).is_file():
                continue
            idx = self._resolve_record_index(record, by_name)
            if idx is None:
                continue
            kept.append(record)
            self._restore_completed_card(record, idx)
        self.completed_records = kept

        restored = 0
        for record in active:
            idx = self._resolve_record_index(record, by_name)
            if idx is None:
                self.log(
                    f"有 1 条未完成任务找不到对应脚本，已跳过："
                    f"{record.get('name') or record.get('filename')}",
                    True,
                )
                continue
            info = dict(record.get("info") or {})
            info["_module"] = self.items[idx]["module"]
            if not info.get("url"):
                info["url"] = record.get("url") or ""
            if not info.get("filename"):
                info["filename"] = record.get("filename") or self.items[idx]["name"]
            # 恢复时必须沿用记录的目标路径，否则会在当前目录找不到原 .part
            dest = record.get("dest")
            part = record.get("part")
            task_out_dir = record.get("out_dir") or self.out_dir
            task = DownloadTask(idx, info, task_out_dir)
            if part:
                task.tmp = Path(part)
                # Preserve the exact output path rather than deriving it from a
                # potentially nonstandard filename or changed output setting.
                task.dest = Path(dest) if dest else (
                    task.tmp.with_name(task.tmp.name[:-5])
                    if task.tmp.name.endswith(".part")
                    else task.tmp.with_name(task.filename)
                )
            elif dest:
                task.dest = Path(dest)
                task.tmp = task.dest.with_suffix(task.dest.suffix + ".part")
            if dest and Path(dest).is_file():
                # 上次其实已经下完，直接归档为完成
                task.dest = Path(dest)
                task.result_path = Path(dest)
                task.total_bytes = int(record.get("total_bytes") or 0)
                task.done_bytes = task.total_bytes
                task.status = "done"
                page.add_task(task)
                self.downloaded_path[idx] = Path(dest)
                self.completed_records.append(
                    session.completed_record(task, item_name=self._item_name(idx))
                )
                continue
            part = record.get("part")
            if not part or not session.has_valid_part(record) or not task.tmp or not task.tmp.is_file():
                self.log(f"{self.items[idx]['name']}：断点文件或记录无效，已跳过恢复", True)
                continue
            task.status = "waiting"
            task.done_bytes = int(record.get("done_bytes") or 0)
            task.total_bytes = int(record.get("total_bytes") or 0)
            if self.manager.submit(task):
                page.add_task(task)
                restored += 1

        if restored:
            self.log(f"已恢复 {restored} 个未完成的下载，将从断点继续")
            self.toast(f"继续上次未完成的 {restored} 个下载")
        if self.completed_records:
            self.log(f"已恢复 {len(self.completed_records)} 条下载完成记录")
            self._save_tasks()

    def _restore_completed_card(self, record, idx):
        """把已完成的记录还原成下载页的一行。"""
        name = record.get("name") or self.items[idx]["name"]
        info = {
            "name": name,
            "version": record.get("version") or "",
            "filename": record.get("filename") or "",
            "_module": self.items[idx]["module"],
            "url": "",
        }
        task = DownloadTask(idx, info, Path(record.get("path") or self.out_dir).parent)
        task.name = name
        task.filename = record.get("filename") or name
        task.status = "done"
        task.total_bytes = int(record.get("size") or 0)
        task.done_bytes = task.total_bytes
        path = record.get("path")
        if path:
            task.dest = Path(path)
            task.result_path = Path(path)
            self.downloaded_path[idx] = Path(path)
        self.pages["download"].add_task(task)
        self._cards_dirty = True

    def _save_tasks(self, include_cancelled=False):
        """把未完成任务与已完成记录写入磁盘，并反馈保存失败。"""
        active = []
        for task in self.manager.tasks.values():
            if task.status in ("waiting", "running", "paused") or (
                include_cancelled and task.status == "cancelled" and task.keep_files
            ):
                active.append(
                    session.active_record(task, item_name=self._item_name(task.idx))
                )
        saved = session.save(self.tasks_file, active, self.completed_records)
        if not saved and self._alive:
            self.log(f"任务状态保存失败：{self.tasks_file}", True)
        return saved

    def _remember_completed(self, task):
        record = session.completed_record(task, item_name=self._item_name(task.idx))
        self.completed_records = [
            item
            for item in self.completed_records
            if item.get("name") != record["name"]
            or item.get("path") != record["path"]
        ]
        self.completed_records.append(record)
        self._save_tasks()

    def drop_task_files(self, idx):
        """清掉某个任务的断点文件（手动移除失败任务时调用）。"""
        task = self.manager.tasks.get(idx)
        if task is None:
            return
        try:
            clean_task_files(task)
            self.manager.tasks.pop(idx, None)
        except Exception:
            pass
        self.log(f"{self.items[idx]['name']}：已清理未完成的临时文件")

    def download_one(self, idx):
        """右键菜单：直接下载单个软件。"""
        if not (0 <= idx < len(self.items)):
            return
        if self._prepare_out_dir() is None:
            return
        info = self.results.get(idx)
        if not info or idx in self.fetch_errors:
            self.toast("该软件还没有可用链接，请先获取")
            return
        task = self.manager.tasks.get(idx)
        if task is not None and task.status in ("waiting", "running", "paused"):
            self.toast("该软件已经在下载队列中")
            return
        new_task = DownloadTask(idx, self._task_info(idx), self.out_dir)
        if self.manager.submit(new_task):
            self.pages["download"].add_task(new_task)
            self.log(f"开始下载：{self.items[idx]['name']}")
            self.toast(f"已加入下载：{self.items[idx]['name']}")

    def start_download(self):
        page = self.pages["software"]
        selected = sorted(page.selected)
        if not selected:
            self.toast("请先选择要下载的软件")
            return
        if self._prepare_out_dir() is None:
            return
        missing = [
            idx
            for idx in selected
            if idx not in self.results or idx in self.fetch_errors
        ]
        if missing:
            self._pending_download = set(missing)
            names = "、".join(self.items[idx]["name"] for idx in missing[:3])
            more = f" 等 {len(missing)} 个" if len(missing) > 3 else ""
            self.log(f"这些软件还没有链接，正在获取后自动下载：{names}{more}")
            self.toast(f"正在获取 {len(missing)} 个链接，完成后自动下载")
            if not self.fetch_busy:
                for idx in missing:
                    self.fetch_one(idx)
            return

        submitted = 0
        for idx in selected:
            info = self.results.get(idx)
            if not info or idx in self.fetch_errors:
                self.log(f"{self.items[idx]['name']}：还没有可用链接，已跳过", True)
                continue
            task = self.manager.tasks.get(idx)
            if task is not None and task.status in ("waiting", "running", "paused"):
                continue
            filename = info.get("filename") or self.items[idx]["name"]
            dest = Path(self.out_dir) / safe_name(filename)
            if dest.exists():
                answer = messagebox.askyesnocancel(
                    "文件已存在",
                    f"文件：{dest.name}\n已经存在！\n【是】覆盖 | 【否】跳过 | 【取消】停止全部下载",
                )
                if answer is None:
                    return
                if answer is False:
                    continue
            new_task = DownloadTask(idx, self._task_info(idx), self.out_dir)
            if self.manager.submit(new_task):
                self.pages["download"].add_task(new_task)
                self.log(f"加入下载队列：{self.items[idx]['name']}")
                submitted += 1
        if submitted:
            self.show_page("download")
            self.toast(f"已加入队列：{submitted} 个任务")
        else:
            self.toast("没有可下载的项目")

    def _resume_pending_download(self):
        """之前缺链接的软件补到链接后，自动继续下载。"""
        page = self.pages["software"]
        if not page.selected:
            return
        ready = [
            idx
            for idx in page.selected
            if idx in self.results and idx not in self.fetch_errors
        ]
        if not ready:
            self.toast("链接获取失败，可以稍后重试")
            return
        self.start_download()

    def retry_task(self, idx):
        if not (0 <= idx < len(self.items)):
            return
        task = self.manager.tasks.get(idx)
        if task is not None and task.status in ("waiting", "running", "paused"):
            return
        if idx not in self.results or idx in self.fetch_errors:
            self.toast("请先获取该软件的下载链接")
            return
        new_task = DownloadTask(idx, self._task_info(idx), self.out_dir)
        if self.manager.submit(new_task):
            self.pages["download"].add_task(new_task)
            self.log(f"重试下载：{self.items[idx]['name']}")

    def _handle_manager_event(self, packet):
        kind = packet[0]
        if kind == "queued":
            return
        if kind == "idle":
            self.log("下载队列已空闲")
            if self._completed_since_idle and self.settings.get(
                "open_after_done", False
            ):
                try:
                    os.startfile(self.out_dir)
                except OSError:
                    pass
            self._completed_since_idle = False
            return
        idx = packet[1]
        name = self.items[idx]["name"] if 0 <= idx < len(self.items) else str(idx)
        if kind == "started":
            self.log(f"开始下载：{name}")
        elif kind == "done":
            path = Path(packet[2])
            self.downloaded_path[idx] = path
            self.download_history[name] = str(path)
            self._save_history()
            self._completed_since_idle = True
            self._mark_cards_dirty()
            self._remember_completed(self.manager.tasks.get(idx))
            self.log(f"下载完成：{name} -> {path}")
            if self.settings.get("notify_done", True):
                self.toast(f"{name} 下载完成，可在下载页或软件库打开")
            self.pages["software"].refresh_cards()
        elif kind == "failed":
            self._mark_cards_dirty()
            self.log(f"{name} 下载失败：{packet[2]}", True)
            self.toast(f"{name} 下载失败")
        elif kind == "retrying":
            _, _, attempt, total, error = packet
            self.log(
                f"{name} 下载失败，正在重试 {attempt}/{total}：{error}",
                True,
            )
        elif kind == "cancelled":
            self.log(f"{name}：任务已取消")
            self.pages["download"].remove_task(idx)
        elif kind == "paused":
            self.log(f"{name}：已暂停")
        elif kind == "resumed":
            self.log(f"{name}：继续下载")
        elif kind == "refresh_failed":
            self.log(f"{name}：刷新下载链接失败，尝试原链接（{packet[2]}）", True)

    # ---------- 打开文件 ----------

    def find_downloaded_file(self, idx):
        path = self.downloaded_path.get(idx)
        if path:
            path = Path(path)
            if path.is_file():
                return path
            self.downloaded_path.pop(idx, None)
        if 0 <= idx < len(self.items):
            name = self.items[idx]["name"]
            history = self.download_history.get(name)
            if history:
                path = Path(history)
                if path.is_file():
                    self.downloaded_path[idx] = path
                    return path
                self.download_history.pop(name, None)
                self._save_history()
        info = self.results.get(idx) or {}
        filename = info.get("filename")
        if filename:
            candidate = Path(self.out_dir) / safe_name(filename)
            if candidate.is_file():
                self.downloaded_path[idx] = candidate
                self._remember_download(idx, candidate)
                return candidate
            try:
                lowered = candidate.name.lower()
                for child in Path(self.out_dir).iterdir():
                    if child.is_file() and child.name.lower() == lowered:
                        self.downloaded_path[idx] = child
                        self._remember_download(idx, child)
                        return child
            except OSError:
                pass
        if 0 <= idx < len(self.items):
            module = self.items[idx]["module"]
            keywords = getattr(module, "FILENAME_KEYWORDS", None)
            if not keywords:
                keywords = [self.items[idx]["name"]]
            keywords = [str(key).lower() for key in keywords if key]
            try:
                files = [
                    p
                    for p in Path(self.out_dir).iterdir()
                    if p.is_file()
                    and p.suffix.lower() in (".exe", ".msi")
                    and any(key in p.name.lower() for key in keywords)
                ]
            except OSError:
                files = []
            if files:
                files.sort(
                    key=lambda p: p.stat().st_mtime if p.exists() else 0,
                    reverse=True,
                )
                self.downloaded_path[idx] = files[0]
                self._remember_download(idx, files[0])
                return files[0]
        return None

    def _remember_download(self, idx, path):
        if 0 <= idx < len(self.items):
            self.download_history[self.items[idx]["name"]] = str(path)
            self._save_history()

    def open_software(self, idx):
        task = self.manager.tasks.get(idx)
        if task is not None and task.status in ("waiting", "running", "paused"):
            self.toast(f"{self.items[idx]['name']} 正在下载")
            return
        if task is not None and task.result_path and Path(task.result_path).is_file():
            self._start_file(Path(task.result_path))
            return
        path = self.find_downloaded_file(idx)
        if path:
            self._start_file(path)
        else:
            self.toast("未找到安装包，请先下载或获取链接")

    def open_task_file(self, idx):
        task = self.manager.tasks.get(idx)
        path = task.result_path if task and task.result_path else None
        if path and Path(path).is_file():
            self._start_file(Path(path))
            return
        path = self.find_downloaded_file(idx)
        if path:
            self._start_file(path)
        else:
            self.toast("未找到已下载的安装包")

    def open_task_folder(self, idx):
        task = self.manager.tasks.get(idx)
        path = task.result_path if task and task.result_path else None
        if not path:
            path = self.downloaded_path.get(idx)
        if path and Path(path).exists():
            try:
                os.startfile(Path(path).parent)
            except OSError as exc:
                self.toast(f"打开目录失败：{exc}")
            return
        self.open_dir()

    def copy_task_url(self, idx):
        task = self.manager.tasks.get(idx)
        if task is None or not task.url:
            self.toast("当前没有可复制的下载链接")
            return
        self.clipboard_clear()
        self.clipboard_append(task.url)
        self.toast("下载链接已复制")

    def show_task_error(self, idx):
        task = self.manager.tasks.get(idx)
        if task is None:
            return
        messagebox.showerror(
            "下载失败",
            task.error or "未知错误",
            parent=self,
        )

    def _start_file(self, path):
        try:
            os.startfile(path)
            self.log(f"打开安装包：{path}")
        except OSError as exc:
            self.log(f"打开安装包失败：{exc}", True)
            self.toast(f"打开失败：{exc}")

    # ---------- 目录与脚本 ----------

    def _prepare_out_dir(self):
        page = self.pages.get("settings") if hasattr(self, "pages") else None
        typed = page.dir_var.get().strip() if page else ""
        # 输入框为空或与当前目录一致时用 self.out_dir，避免拿旧值覆盖
        raw = typed or self.out_dir
        if not raw:
            messagebox.showwarning("提示", "请先填写保存目录")
            return None
        path = Path(raw).expanduser()
        try:
            path.mkdir(parents=True, exist_ok=True)
            if not path.is_dir():
                raise NotADirectoryError(str(path))
        except OSError as exc:
            messagebox.showerror("目录不可用", f"无法使用保存目录：\n{path}\n\n{exc}")
            return None
        self.out_dir = str(path.resolve())
        self.settings["out_dir"] = self.out_dir
        self._save_settings()
        if page is not None:
            page.dir_var.set(self.out_dir)
        return Path(self.out_dir)

    def set_out_dir(self, directory):
        self.out_dir = directory
        self.settings["out_dir"] = directory
        self._save_settings()
        self._update_status()

    def choose_dir(self):
        directory = filedialog.askdirectory(
            initialdir=self.out_dir, title="选择保存目录"
        )
        if directory:
            self.set_out_dir(directory)
            self.pages["settings"].dir_var.set(directory)

    def open_dir(self):
        path = self._prepare_out_dir()
        if path is None:
            return
        try:
            os.startfile(path)
        except OSError as exc:
            self.toast(f"打开目录失败：{exc}")

    def open_scripts_dir(self):
        if not SCRIPTS_DIR.is_dir():
            self.toast("没有找到脚本目录")
            return
        try:
            os.startfile(SCRIPTS_DIR)
        except OSError as exc:
            self.toast(f"打开脚本目录失败：{exc}")

    def set_concurrency(self, value):
        try:
            number = int(value)
        except (TypeError, ValueError):
            return
        self.manager.set_max_concurrent(number)
        self.settings["max_concurrent"] = max(1, min(8, number))
        self._save_settings()
        self.log(f"同时下载任务数调整为 {self.settings['max_concurrent']}")

    def reload_scripts(self):
        if self.fetch_busy:
            self.toast("正在获取链接，请稍后再重载脚本")
            return
        if any(
            task.status in ("waiting", "running", "paused")
            for task in self.manager.tasks.values()
        ):
            self.toast("还有下载任务进行中，完成后才能重载脚本")
            return
        self._load_items()
        old = self.pages.get("software")
        if old is not None:
            old.destroy()
        page = SoftwarePage(self.page_host, self)
        page.place(x=0, y=0, relwidth=1, relheight=1)
        self.pages["software"] = page
        if self.current_page == "software":
            self.show_page("software")
        self.pages["settings"].refresh()
        for error in self.script_errors:
            self.log(error, True)
        self.log(f"脚本已重载，共 {len(self.items)} 个")

    # ---------- 界面 ----------

    def _style(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(
            "Demo.Horizontal.TProgressbar",
            troughcolor="#E9EFF7",
            background=BLUE,
            bordercolor="#E9EFF7",
            lightcolor=BLUE,
            darkcolor=BLUE,
            thickness=8,
        )
        style.configure(
            "Demo.Vertical.TScrollbar",
            background="#CBD5E1",
            troughcolor=BG,
            bordercolor=BG,
            arrowcolor="#64748B",
            relief="flat",
        )
        style.configure("Demo.TCombobox", padding=4)

    def _icon(self):
        try:
            path = app_icon_path()
            if not path:
                return
            image = Image.open(path).convert("RGBA")
            self._app_icon = ImageTk.PhotoImage(image)
            self.iconphoto(True, self._app_icon)
        except Exception:
            pass

    def get_icon(self, source, size):
        key = (str(source), size)
        if key in self._icons:
            return self._icons[key]
        path = Path(source) if source else None
        name = Path(str(source)).stem if source else "?"
        try:
            if path and path.is_file():
                image = Image.open(path).convert("RGBA")
            else:
                image = self._fallback_icon(name)
        except Exception:
            image = self._fallback_icon(name)
        image = image.resize((size, size), Image.LANCZOS)
        photo = ImageTk.PhotoImage(image)
        self._icons[key] = photo
        return photo

    def _fallback_icon(self, name):
        colors = ("#3B82F6", "#10B981", "#F59E0B", "#EF4444", "#8B5CF6")
        color = colors[sum(ord(ch) for ch in name) % len(colors)]
        image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((2, 2, 62, 62), radius=14, fill=color)
        text = (name[:1] or "?").upper()
        try:
            from PIL import ImageFont

            font = ImageFont.truetype("msyh.ttc", 30)
        except Exception:
            font = None
        draw.text((32, 32), text, fill="white", font=font, anchor="mm")
        return image

    def _shell(self):
        self._build_sidebar()
        content = tk.Frame(self, bg=BG)
        content.pack(side="left", fill="both", expand=True)
        self.content = content
        self._build_status(content)
        self._build_pages(content)
        self.toast_label = tk.Label(
            content, text="", bg="#111827", fg=WHITE, font=f(9), padx=16, pady=8
        )
        self.show_page("software")
        for error in self.script_errors:
            self.log(error, True)
        self.log(f"加载脚本完成，共 {len(self.items)} 个")
        self._update_fetch_hint()
        self._update_status()

    def _build_sidebar(self):
        sidebar = tk.Frame(
            self,
            bg=SIDEBAR,
            width=210,
            highlightbackground="#E9EDF4",
            highlightthickness=1,
        )
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        brand = tk.Frame(sidebar, bg=SIDEBAR)
        brand.pack(fill="x", padx=18, pady=(20, 26))
        try:
            path = app_icon_path()
            if not path:
                raise FileNotFoundError
            image = Image.open(path).convert("RGBA")
            image = image.resize((34, 34), Image.LANCZOS)
            self._brand_icon = ImageTk.PhotoImage(image)
            tk.Label(brand, image=self._brand_icon, bg=SIDEBAR).pack(side="left")
        except Exception:
            tk.Label(brand, text="↓", bg=BLUE, fg=WHITE, font=f(18)).pack(side="left")
        brand_text = tk.Frame(brand, bg=SIDEBAR)
        brand_text.pack(side="left", padx=(10, 0))
        tk.Label(
            brand_text,
            text="软件下载器",
            bg=SIDEBAR,
            fg=TEXT,
            font=f(12, "bold"),
            anchor="w",
        ).pack(anchor="w")
        tk.Label(
            brand_text,
            text="Software Downloader",
            bg=SIDEBAR,
            fg=SUBTLE,
            font=f(7),
            anchor="w",
        ).pack(anchor="w")

        self.nav = {}
        nav_box = tk.Frame(sidebar, bg=SIDEBAR)
        nav_box.pack(fill="x")
        for key, icon, text in (
            ("software", "▦", "软件库"),
            ("download", "↓", "下载"),
            ("settings", "⚙", "设置"),
        ):
            item = NavItem(nav_box, icon, text, lambda k=key: self.show_page(k))
            item.pack(fill="x")
            self.nav[key] = item

        tk.Frame(sidebar, bg="#EEF1F5", height=1).pack(fill="x", padx=18, pady=(20, 18))
        tk.Label(
            sidebar, text="工具", bg=SIDEBAR, fg=SUBTLE, font=f(8), anchor="w"
        ).pack(fill="x", padx=24, pady=(0, 8))
        for text, command in (
            ("打开下载目录", self.open_dir),
            ("运行日志", lambda: self.show_page("log")),
        ):
            label = tk.Label(
                sidebar,
                text=text,
                bg=SIDEBAR,
                fg=MUTED,
                font=f(9),
                anchor="w",
                padx=24,
                pady=8,
                cursor="hand2",
            )
            label.pack(fill="x")
            label.bind("<Button-1>", lambda _e, c=command: c())
            label.bind("<Enter>", lambda e: e.widget.configure(bg="#F7F9FC"))
            label.bind("<Leave>", lambda e: e.widget.configure(bg=SIDEBAR))

        bottom = tk.Frame(sidebar, bg=SIDEBAR)
        bottom.pack(side="bottom", fill="x", padx=24, pady=18)
        tk.Label(
            bottom, text="内置脚本运行", bg=SIDEBAR, fg=SUBTLE, font=f(8), anchor="w"
        ).pack(anchor="w")
        tk.Label(
            bottom,
            text="官网软件下载器",
            bg=SIDEBAR,
            fg="#B6C0CF",
            font=f(7),
            anchor="w",
        ).pack(anchor="w", pady=(2, 0))

    def _build_status(self, content):
        self.status = tk.Frame(
            content,
            bg=WHITE,
            height=32,
            highlightbackground="#E9EDF4",
            highlightthickness=1,
        )
        self.status.pack(side="bottom", fill="x")
        self.status.pack_propagate(False)
        tk.Label(self.status, text="●", bg=WHITE, fg=GREEN, font=f(9)).pack(
            side="left", padx=(16, 4)
        )
        self.status_left = tk.Label(
            self.status, text="就绪", bg=WHITE, fg=MUTED, font=f(8)
        )
        self.status_left.pack(side="left")
        self.status_mid = tk.Label(self.status, text="", bg=WHITE, fg=SUBTLE, font=f(8))
        self.status_mid.pack(side="left", padx=(24, 0))
        self.status_path = tk.Label(
            self.status, text="", bg=WHITE, fg=SUBTLE, font=f(8)
        )
        self.status_path.pack(side="right", padx=16)

    def _build_pages(self, content):
        self.page_host = tk.Frame(content, bg=BG)
        self.page_host.pack(fill="both", expand=True)
        self.pages = {}
        for key, cls in (
            ("software", SoftwarePage),
            ("download", DownloadPage),
            ("settings", SettingsPage),
            ("log", LogPage),
        ):
            page = cls(self.page_host, self)
            page.place(x=0, y=0, relwidth=1, relheight=1)
            self.pages[key] = page
        self.log_page = self.pages["log"]

    def show_page(self, key):
        if key not in self.pages:
            return
        self.current_page = key
        self.pages[key].lift()
        for name, item in self.nav.items():
            item.set_active(name == key)
        if key == "settings":
            self.pages["settings"].refresh()
        elif key == "download":
            self.pages["download"].refresh()
        elif key == "software":
            self.pages["software"].refresh_cards()

    def toast(self, message):
        if self._toast_job:
            self.after_cancel(self._toast_job)
        self.toast_label.configure(text=message)
        self.toast_label.place(relx=0.5, rely=1.0, y=-46, anchor="s")
        self.toast_label.lift()
        self._toast_job = self.after(4000, self.toast_label.place_forget)

    def log(self, message, is_error=False):
        from datetime import datetime

        text = f"[{datetime.now().strftime('%H:%M:%S')}] {message}"
        try:
            self.log_file.parent.mkdir(parents=True, exist_ok=True)
            if (
                self.log_file.exists()
                and self.log_file.stat().st_size > 2 * 1024 * 1024
            ):
                os.replace(
                    self.log_file,
                    self.log_file.with_name(self.log_file.name + ".1"),
                )
            with self.log_file.open("a", encoding="utf-8") as handle:
                handle.write(
                    f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
                    f"{' ERROR' if is_error else ''} {message}\n"
                )
        except OSError:
            pass
        if getattr(self, "log_page", None) is not None:
            self.log_page.append(text)
        else:
            print(text)

    def _update_status(self):
        running = 0
        paused = 0
        waiting = 0
        speed = 0.0
        for task in self.manager.tasks.values():
            if task.status == "running":
                running += 1
                speed += task.speed
            elif task.status == "paused":
                paused += 1
            elif task.status == "waiting":
                waiting += 1
        if self.fetch_busy and not self.fetch_silent:
            if self.fetch_total:
                left = f"正在获取链接 {self.fetch_done}/{self.fetch_total}"
            else:
                left = "正在获取链接..."
        elif running:
            left = f"{running} 个任务下载中"
        else:
            left = "就绪"
        self.status_left.configure(text=left, fg=BLUE if self.fetch_busy else MUTED)
        if running or paused or waiting:
            parts = []
            if paused:
                parts.append(f"{paused} 个暂停")
            if waiting:
                parts.append(f"{waiting} 个等待")
            parts.append(fmt_speed(speed))
            self.status_mid.configure(text=" · ".join(parts))
        else:
            self.status_mid.configure(text="没有进行中的任务")
        self.status_path.configure(text=f"保存到 {self.out_dir}")

    def _wheel(self, event):
        widget = self.winfo_containing(event.x_root, event.y_root)
        while widget is not None:
            frame = getattr(widget, "_scroll_frame", None)
            if frame is not None:
                if frame.can_scroll():
                    steps = max(1, abs(int(event.delta)) // 120)
                    if event.delta > 0:
                        steps = -steps
                    frame.canvas.yview_scroll(steps * 3, "units")
                return
            widget = getattr(widget, "master", None)

    def _center(self):
        self.update_idletasks()
        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        w = min(1200, max(1000, screen_w - 60))
        h = min(830, max(640, screen_h - 90))
        x = max(0, (screen_w - w) // 2)
        y = max(20, (screen_h - h) // 2 - 10)
        self.geometry(f"{w}x{h}+{x}+{y}")

    def poll(self):
        if not self._alive:
            return
        try:
            while True:
                try:
                    packet = self.fetch_q.get_nowait()
                except queue.Empty:
                    break
                self._handle_fetch_event(packet)
            while True:
                try:
                    packet = self.manager.events.get_nowait()
                except queue.Empty:
                    break
                self._handle_manager_event(packet)
            self.pages["download"].refresh()
            self._poll_count += 1
            # 每约 3 秒重新校验一次卡片状态（文件可能被外部删除）
            if self._poll_count % 20 == 0:
                self._cards_dirty = True
                # 有未完成任务时定期落盘：即使被强制结束进程，也能恢复
                if any(
                    task.status in ("waiting", "running", "paused")
                    for task in self.manager.tasks.values()
                ):
                    self._save_tasks()
            # 只有数据变化时才重绘软件卡片，避免空闲时无谓刷新
            if self._poll_count % 4 == 0 and self._cards_dirty:
                self.pages["software"].refresh_cards()
                self._cards_dirty = False
            self._update_status()
        finally:
            if self._alive:
                self._poll_id = self.after(150, self.poll)

    def on_close(self):
        active = [
            task
            for task in self.manager.tasks.values()
            if task.status in ("running", "waiting", "paused")
        ]
        if active:
            if not messagebox.askyesno(
                "退出下载器",
                f"还有 {len(active)} 个任务未完成。\n"
                "退出后保留断点，下次启动将尝试续传。是否退出？",
                parent=self,
            ):
                return
        # Closing over unsaved fetch futures can otherwise enqueue Tk work after
        # destroy. Cancel callbacks and ignore any late result packets.
        self._alive = False
        self.fetch_cancel.set()
        self._pending_download.clear()
        self._cancel_job("_poll_id")
        # 先保存一次开始退出时的快照，再取消 workers 并等它们完成落盘。
        # worker 的取消路径保留 .part 与原子写入的 sidecar。
        for task in active:
            task.keep_files = True
        self._save_tasks_quietly()
        for task in active:
            self.manager.cancel(task.idx)
        self.manager.wait_for_idle(timeout=4.0)
        self._save_tasks_quietly(include_cancelled=True)
        self.manager.shutdown(timeout=1.0)
        self._cancel_job("_toast_job")
        self.destroy()

    def _cancel_job(self, attribute):
        """取消一个 after 任务并清空对应属性。"""
        job = getattr(self, attribute, None)
        if job is None:
            setattr(self, attribute, None)
            return
        try:
            self.after_cancel(job)
        except tk.TclError:
            pass
        setattr(self, attribute, None)

    def _save_tasks_quietly(self, include_cancelled=False):
        """退出阶段保存任务；失败时只写日志，不阻塞关闭。"""
        try:
            if not self._save_tasks(include_cancelled=include_cancelled):
                self.log("退出时任务状态保存失败，下次启动可能无法恢复", True)
        except Exception as exc:  # noqa: BLE001 - 关闭路径不应抛出
            try:
                self.log(f"退出时保存任务异常：{exc}", True)
            except Exception:
                pass