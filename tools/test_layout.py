"""界面回归：下载列表列对齐、图标加载、窄窗口列隐藏。"""

from __future__ import annotations

import shutil
import sys
import tempfile
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

import ui  # noqa: E402
from download.downloader import DownloadTask  # noqa: E402

COLUMNS = ("file", "status", "progress", "speed", "eta", "actions")


def add(app, name, filename, status, root):
    idx = next((i for i, item in enumerate(app.items) if item["name"] == name), 0)
    task = DownloadTask(
        idx,
        {"url": "http://example.invalid/x", "name": name, "filename": filename, "version": "1"},
        root,
    )
    task.status = status
    task.total_bytes = 100 * 1024 * 1024
    task.done_bytes = task.total_bytes if status == "done" else task.total_bytes // 3
    task.speed = 2 * 1024 * 1024 if status == "running" else 0
    task.eta = 300 if status == "running" else 0
    task.error = "连接超时" if status == "failed" else ""
    task.dest = root / filename
    task.result_path = task.dest
    app.pages["download"].add_task(task)


def column_x(card):
    return tuple(card.cells[key].winfo_rootx() for key in COLUMNS)


def main():
    root = Path(tempfile.mkdtemp(prefix="layout-test-"))
    out = root / "out"
    out.mkdir()

    original = ui.App._load_settings
    ui.App._load_settings = lambda self: dict(
        original(self), out_dir=str(out), auto_fetch=False
    )
    ui.App.tasks_file = root / "tasks.json"

    app = ui.App()
    app.settings_file = root / "settings.json"
    app.fetch_cache_file = root / "cache.json"
    app.update_idletasks()
    app.update()
    app.show_page("download")
    app.update()

    for name, filename, status in (
        ("WPS Office", "WPS_Setup_29690.exe", "done"),
        ("DeepSeek", "DeepSeek-Desktop-win64.exe", "running"),
        ("Git", "Git-2.56.1-64-bit.exe", "failed"),
    ):
        add(app, name, filename, status, out)
    for _ in range(4):
        app.update()

    cards = list(app.pages["download"].cards.values())
    positions = {column_x(card) for card in cards}
    if len(positions) != 1:
        raise AssertionError(f"列位置不一致: {sorted(positions)}")

    bars = {card.progress.winfo_rootx() for card in cards}
    if len(bars) != 1:
        raise AssertionError(f"进度条起点不一致: {sorted(bars)}")

    if not all(card.icon_label.cget("image") for card in cards):
        raise AssertionError("下载条目缺少图标")

    header = tuple(
        app.pages["download"].header_cells[key].winfo_rootx() for key in COLUMNS
    )
    if header != positions.pop():
        raise AssertionError("表头与数据行未对齐")

    app.geometry("1010x720")
    for _ in range(10):
        app.update()
    if not all(not card.cells["status"].winfo_ismapped() for card in cards):
        raise AssertionError("窄窗口未隐藏状态列")

    app.geometry("1200x830")
    for _ in range(10):
        app.update()
    if not all(card.cells["status"].winfo_ismapped() for card in cards):
        raise AssertionError("恢复宽窗口后状态列未显示")

    # 搜索：变量变化即触发（覆盖中文输入法/粘贴，不依赖 KeyRelease）
    page = app.pages["software"]

    def visible_names():
        return {card.data["name"] for card in page.cards.values() if card.visible}

    def search(text):
        page.search_var.set(text)
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            app.update()
            if page._search_job is None:
                break
            time.sleep(0.02)
        app.update()
        return visible_names()

    if search("git") != {"Git"}:
        raise AssertionError(f"英文搜索失败: {search('git')}")
    if not any("图吧" in name for name in search("图吧")):
        raise AssertionError("中文搜索失败")
    if len(search("")) <= 1:
        raise AssertionError("清空搜索后未恢复全部卡片")

    app._alive = False
    app.manager.shutdown(timeout=1)
    app.destroy()
    ui.App._load_settings = original
    ui.App.tasks_file = Path.home() / ".software_downloader_tasks.json"
    shutil.rmtree(root, ignore_errors=True)
    print("LAYOUT TESTS OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
