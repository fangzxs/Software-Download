"""下载页、任务行与下载工具栏。"""

import tkinter as tk
from tkinter import ttk

from download.manager import MAX_ATTEMPTS
from .theme import (
    BG, WHITE, BORDER, TEXT, MUTED, SUBTLE,
    BLUE, NAV_ACTIVE, GREEN, RED, f,
)
from .widgets import Button, ScrollFrame, button
from core.utils import (
    filename_without_version,
    fmt_eta,
    fmt_size,
    fmt_speed,
)


DOWNLOAD_COLUMNS = (
    ("file", 200, 2),
    ("status", 94, 0),
    ("progress", 212, 4),
    ("speed", 82, 0),
    ("eta", 86, 0),
    ("actions", 148, 0),
)

ROW_HEIGHT = 58
HEADER_HEIGHT = 34
COMPACT_HIDDEN = ("status", "speed", "eta")


def column_widths(total, compact):
    """One shared column layout, so header and every row line up exactly."""
    visible = [
        (key, minsize, weight)
        for key, minsize, weight in DOWNLOAD_COLUMNS
        if not (compact and key in COMPACT_HIDDEN)
    ]
    total = max(1, int(total))
    widths = {key: 0 for key, _minsize, _weight in DOWNLOAD_COLUMNS}
    base = sum(minsize for _key, minsize, _weight in visible)
    if base >= total:
        ratio = total / float(base)
        used = 0
        for index, (key, minsize, _weight) in enumerate(visible):
            if index == len(visible) - 1:
                widths[key] = max(1, total - used)
            else:
                widths[key] = max(1, int(minsize * ratio))
                used += widths[key]
        return widths
    extra = total - base
    weight_total = sum(weight for _key, _minsize, weight in visible)
    used = 0
    for key, minsize, weight in visible:
        grow = (extra * weight // weight_total) if weight_total and weight else 0
        widths[key] = minsize + grow
        used += widths[key]
    if used < total and weight_total:
        widths["progress"] += total - used
    return widths


def column_offsets(widths):
    offset = 0
    offsets = {}
    for key, _minsize, _weight in DOWNLOAD_COLUMNS:
        offsets[key] = offset
        offset += widths.get(key, 0)
    return offsets



class TaskCard(tk.Frame):
    def __init__(self, master, app, task):
        super().__init__(
            master, bg=WHITE, highlightbackground=BORDER, highlightthickness=1
        )
        self.app = app
        self.task = task
        self._status = None
        self._hover = False
        self._menu_open = False
        self._compact = False
        # Fixed-height row with absolutely placed cells: each column has the
        # exact same x/width in every row, so progress bars cannot drift.
        self.configure(height=ROW_HEIGHT)
        self.grid_propagate(False)
        self.cells = {}

        file_cell = self._cell("file")
        self.icon_label = tk.Label(file_cell, bg=WHITE)
        self.icon_label.pack(side="left", padx=(14, 10))
        text_box = tk.Frame(file_cell, bg=WHITE)
        text_box.pack(side="left", fill="both", expand=True)
        self.title_label = tk.Label(
            text_box, text="", bg=WHITE, fg=TEXT, font=f(10, "bold"), anchor="w"
        )
        self.title_label.pack(anchor="w")
        self.sub_label = tk.Label(
            text_box, text="", bg=WHITE, fg=SUBTLE, font=f(8), anchor="w"
        )
        self.sub_label.pack(anchor="w", pady=(2, 0))

        self.status_label = tk.Label(
            self._cell("status"), text="", bg=WHITE, fg=SUBTLE, font=f(9), anchor="w"
        )
        self.status_label.place(x=4, y=0, relheight=1)

        progress_cell = self._cell("progress")
        self.progress = ttk.Progressbar(
            progress_cell,
            style="Demo.Horizontal.TProgressbar",
            maximum=100,
            value=0,
        )
        self.progress.pack(fill="x", padx=(4, 10), pady=(9, 0))
        self.progress_text = tk.Label(
            progress_cell, text="", bg=WHITE, fg=SUBTLE, font=f(8), anchor="w"
        )
        self.progress_text.pack(anchor="w", padx=(4, 10), pady=(3, 0))

        self.speed_label = tk.Label(
            self._cell("speed"), text="-", bg=WHITE, fg=MUTED, font=f(9), anchor="w"
        )
        self.speed_label.place(x=4, y=0, relheight=1)

        self.eta_label = tk.Label(
            self._cell("eta"), text="-", bg=WHITE, fg=MUTED, font=f(9), anchor="w"
        )
        self.eta_label.place(x=4, y=0, relheight=1)

        self.actions = self._cell("actions")
        self._apply_icon()
        self.refresh()
        self._bind_hover()
        # Right-click / double-click must be bound once here: repainting the row
        # on hover no longer re-binds it, which previously dropped the menu.
        self._bind_context(self)

    def _cell(self, key):
        frame = tk.Frame(self, bg=WHITE)
        self.cells[key] = frame
        return frame

    def apply_layout(self, widths, compact):
        """Place every cell from the page-wide column layout."""
        self._compact = bool(compact)
        offsets = column_offsets(widths)
        for key, _minsize, _weight in DOWNLOAD_COLUMNS:
            width = int(widths.get(key, 0))
            cell = self.cells[key]
            if width <= 0:
                cell.place_forget()
                continue
            cell.place(
                x=offsets[key],
                y=0,
                width=width,
                height=ROW_HEIGHT,
            )
        self.refresh()


    def _bind_hover(self):
        for widget in [self] + self._descendants():
            if isinstance(widget, Button):
                continue
            widget.bind("<Enter>", self._enter_row, add="+")
            widget.bind("<Leave>", self._leave_row, add="+")

    def _descendants(self):
        widgets = []
        stack = list(self.winfo_children())
        while stack:
            widget = stack.pop()
            widgets.append(widget)
            stack.extend(widget.winfo_children())
        return widgets

    def _enter_row(self, _event=None):
        self._hover = True
        self._paint("#F7F9FC")

    def _leave_row(self, _event=None):
        # 菜单弹出/关闭期间指针会短暂离开行，此时不要重绘，否则整行闪一下
        if self._menu_open:
            return
        # 指针还在行内（子控件之间移动）时不重绘
        try:
            x, y = self.winfo_pointerxy()
            under = self.winfo_containing(x, y)
        except tk.TclError:
            under = None
        while under is not None:
            if under is self:
                return
            under = getattr(under, "master", None)
        self._hover = False
        self._paint(WHITE)

    def _paint(self, color):
        self.configure(bg=color)
        for widget in [self] + self._descendants():
            if isinstance(widget, (Button, ttk.Progressbar)):
                continue
            try:
                widget.configure(bg=color)
            except tk.TclError:
                pass

    def _bind_context(self, widget):
        if isinstance(widget, Button):
            return
        widget.bind("<Button-3>", self._context_menu)
        widget.bind("<Double-Button-1>", self._double_click)
        for child in widget.winfo_children():
            self._bind_context(child)

    def _context_menu(self, event):
        task = self.task
        idx = task.idx
        menu = tk.Menu(self, tearoff=0, font=f(9))
        if task.status == "running":
            menu.add_command(label="暂停", command=lambda: self.app.manager.pause(idx))
        elif task.status == "paused":
            menu.add_command(label="继续", command=lambda: self.app.manager.resume(idx))
        if task.status in ("running", "paused", "waiting"):
            menu.add_command(label="取消下载", command=lambda: self.app.manager.cancel(idx))
        elif task.status == "done":
            menu.add_command(label="打开文件", command=lambda: self.app.open_task_file(idx))
        elif task.status == "failed":
            menu.add_command(label="重试下载", command=lambda: self.app.retry_task(idx))
            menu.add_command(label="查看错误", command=lambda: self.app.show_task_error(idx))
        if task.status in ("done", "failed"):
            menu.add_command(
                label="打开所在目录",
                command=lambda: self.app.open_task_folder(idx),
            )
        menu.add_separator()
        menu.add_command(
            label="复制下载链接",
            command=lambda: self.app.copy_task_url(idx),
        )
        if task.status in ("done", "failed"):
            menu.add_command(
                label="从下载页移除",
                command=lambda: self.app.pages["download"].remove_task(idx, cleanup=True),
            )
        self._menu_open = True
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            try:
                menu.grab_release()
            except tk.TclError:
                pass
            self._menu_open = False
            # 菜单关闭后按指针真实位置校准一次，避免残留高亮或来回重绘
            self._sync_hover()

    def _sync_hover(self):
        """按指针位置把行恢复到正确的高亮状态，不产生多余重绘。"""
        try:
            x, y = self.winfo_pointerxy()
            under = self.winfo_containing(x, y)
        except tk.TclError:
            under = None
        inside = False
        while under is not None:
            if under is self:
                inside = True
                break
            under = getattr(under, "master", None)
        if inside and not self._hover:
            self._enter_row()
        elif not inside and self._hover:
            self._hover = False
            self._paint(WHITE)

    def _double_click(self, _event=None):
        if self.task.status == "done":
            self.app.open_task_file(self.task.idx)
        return "break"

    def set_task(self, task):
        self.task = task
        self._status = None
        self._apply_icon()
        self.refresh()

    def _apply_icon(self):
        self.icon_label.configure(
            image=self.app.get_icon(self.app.item_icon(self.task.idx), 32)
        )

    def _status_text(self):
        if (
            self.task.status == "running"
            and getattr(self.task, "retry_count", 0) > 0
        ):
            return f"重试中 {self.task.retry_count}/{MAX_ATTEMPTS}"
        return {
            "running": "下载中",
            "paused": "已暂停",
            "waiting": "等待中",
            "done": "已完成",
            "failed": "下载失败",
            "cancelled": "已取消",
        }.get(self.task.status, self.task.status)

    def _status_color(self):
        if (
            self.task.status == "running"
            and getattr(self.task, "retry_count", 0) > 0
        ):
            return "#D97706"
        return {
            "running": BLUE,
            "paused": "#D97706",
            "done": GREEN,
            "failed": RED,
            "cancelled": SUBTLE,
        }.get(self.task.status, SUBTLE)

    def _percent(self):
        if not self.task.total_bytes:
            return 100 if self.task.status == "done" else 0
        return min(100, self.task.done_bytes * 100 // self.task.total_bytes)

    def _progress_text(self):
        task = self.task
        if task.status == "failed" and task.error:
            return task.error[:52]
        if task.total_bytes:
            return (
                f"{self._percent()}% · {fmt_size(task.done_bytes)}"
                f" / {fmt_size(task.total_bytes)}"
            )
        if task.status == "waiting":
            return "等待开始"
        if task.done_bytes:
            return fmt_size(task.done_bytes)
        return "0 B"

    def _rebuild_actions(self):
        for child in self.actions.winfo_children():
            child.destroy()
        status = self.task.status
        idx = self.task.idx
        entries = []

        def action(text, command):
            entries.append((text, command))

        if status == "running":
            action("暂停", lambda: self.app.manager.pause(idx))
            action("取消", lambda: self.app.manager.cancel(idx))
        elif status == "paused":
            action("继续", lambda: self.app.manager.resume(idx))
            action("取消", lambda: self.app.manager.cancel(idx))
        elif status == "waiting":
            action("取消", lambda: self.app.manager.cancel(idx))
        elif status == "done":
            action("打开", lambda: self.app.open_task_file(idx))
        elif status in ("failed", "cancelled"):
            action("重试", lambda: self.app.retry_task(idx))
            if status == "failed":
                action(
                    "移除",
                    lambda: self.app.pages["download"].remove_task(idx, cleanup=True),
                )
        # Right-aligned, so create from the right edge in reverse order.
        for text, command in reversed(entries):
            button(
                self.actions,
                text,
                command,
                kind="secondary",
                font_size=8,
                padx=7,
                pady=3,
            ).pack(side="right", padx=(4, 12))
        self._bind_context(self.actions)

    def refresh(self):
        task = self.task
        version = task.info.get("version", "")
        self.title_label.configure(text=task.name)
        filename = filename_without_version(
            str(task.info.get("filename") or ""),
            str(version),
        )
        if len(filename) > 19:
            filename = filename[:18] + "…"
        self.sub_label.configure(text=filename or "等待获取文件信息")
        self.status_label.configure(
            text=f"● {self._status_text()}", fg=self._status_color()
        )
        self.progress.configure(value=self._percent())
        if getattr(self, "_compact", False):
            self.progress_text.configure(text=self._compact_text())
        else:
            self.progress_text.configure(text=self._progress_text())
        self.speed_label.configure(
            text=fmt_speed(task.speed) if task.status == "running" else "-"
        )
        self.eta_label.configure(
            text=fmt_eta(task.eta)
            if task.status == "running" and task.eta
            else "-"
        )
        if task.status != self._status:
            self._status = task.status
            self._rebuild_actions()

    def _compact_text(self):
        status = self._status_text()
        task = self.task
        if task.status == "running":
            text = f"{status} · {self._percent()}% · {fmt_speed(task.speed)}"
            if task.eta:
                text += f" · 剩 {fmt_eta(task.eta)}"
            return text
        if task.status == "done":
            return f"{status} · {fmt_size(task.total_bytes)}"
        return f"{status} · {self._progress_text()}"

    def set_visible(self, visible):
        if visible:
            self.grid()
        else:
            self.grid_remove()


class DownloadPage(tk.Frame):
    FILTERS = ("全部", "下载中", "已完成", "失败")

    def __init__(self, master, app):
        super().__init__(master, bg=BG)
        self.app = app
        self.current_filter = "全部"
        self.cards = {}
        self.order = []
        self.tabs = {}
        self._build()

    def _build(self):
        head = tk.Frame(self, bg=BG)
        head.pack(fill="x", padx=28, pady=(18, 0))
        title_box = tk.Frame(head, bg=BG)
        title_box.pack(side="left", fill="x", expand=True)
        tk.Label(
            title_box, text="下载", bg=BG, fg=TEXT, font=f(19, "bold"), anchor="w"
        ).pack(anchor="w")
        tk.Label(
            title_box,
            text="任务列表、下载进度与队列管理",
            bg=BG,
            fg=MUTED,
            font=f(9),
            anchor="w",
        ).pack(anchor="w", pady=(3, 0))
        self.summary = tk.Label(
            head, text="", bg=BG, fg=GREEN, font=f(9)
        )
        self.summary.pack(side="right", pady=(8, 0))

        tabs = tk.Frame(self, bg=BG)
        tabs.pack(fill="x", padx=28, pady=(12, 0))
        for name in self.FILTERS:
            label = tk.Label(
                tabs,
                text=name,
                bg=BG,
                fg=MUTED,
                font=f(10),
                padx=12,
                pady=5,
                cursor="hand2",
            )
            label.pack(side="left", padx=(0, 4))
            label.bind("<Button-1>", lambda _e, n=name: self.set_filter(n))
            self.tabs[name] = label

        tools = tk.Frame(self, bg=BG)
        tools.pack(fill="x", padx=28, pady=(6, 2))
        for text, command in (
            ("全部暂停", self.app.manager.pause_all),
            ("全部继续", self.app.manager.resume_all),
            ("全部取消", self.app.manager.cancel_all),
            ("清除已完成", self.clear_completed),
            ("重试失败", self.retry_failed),
        ):
            button(
                tools, text, command, kind="secondary", font_size=9
            ).pack(side="left", padx=(0, 6))
        button(
            tools,
            "打开下载目录",
            self.app.open_dir,
            font_size=9,
        ).pack(side="right")

        self.table_header = tk.Frame(
            self,
            bg="#F8FAFC",
            highlightbackground=BORDER,
            highlightthickness=1,
            height=HEADER_HEIGHT,
        )
        self.table_header.pack(fill="x", padx=22, pady=(2, 0))
        self.table_header.pack_propagate(False)
        header_names = {
            "file": "软件",
            "status": "状态",
            "progress": "进度",
            "speed": "速度",
            "eta": "剩余",
            "actions": "操作",
        }
        self.header_cells = {}
        for key, minsize, _weight in DOWNLOAD_COLUMNS:
            label = tk.Label(
                self.table_header,
                text=header_names[key],
                bg="#F8FAFC",
                fg=MUTED,
                font=f(9, "bold"),
                anchor="e" if key == "actions" else "w",
                padx=14 if key == "file" else 12 if key == "actions" else 4,
            )
            label.place(x=0, y=0, width=minsize, height=HEADER_HEIGHT)
            self.header_cells[key] = label

        self.scroll = ScrollFrame(self, bg=BG)
        self.scroll.pack(fill="both", expand=True, padx=22, pady=(0, 8))
        self.scroll.inner.grid_columnconfigure(0, weight=1)
        self.scroll.canvas.bind("<Configure>", self._on_resize, add="+")

        self.empty = tk.Label(
            self.scroll.inner,
            text="暂无下载任务，去软件库选择软件开始下载",
            bg=BG,
            fg=SUBTLE,
            font=f(10),
            pady=60,
        )

    def _on_resize(self, _event=None):
        self.after_idle(self._apply_compact)

    def _apply_compact(self):
        width = self.scroll.canvas.winfo_width()
        if width <= 1:
            return
        compact = width < 900
        self._compact = compact
        widths = column_widths(width, compact)
        offsets = column_offsets(widths)
        # Header is packed with the same right padding as the scroll area, so
        # both get identical widths and share the same column offsets.
        self.table_header.pack_configure(
            padx=(22, 22 + self.scroll.vsb.winfo_width())
        )
        for column, (key, _minsize, _weight) in enumerate(DOWNLOAD_COLUMNS):
            label = self.header_cells.get(key)
            cell_width = int(widths.get(key, 0))
            if label is None:
                continue
            if cell_width <= 0:
                label.place_forget()
                continue
            label.place(
                x=offsets[key],
                y=0,
                width=cell_width,
                height=HEADER_HEIGHT,
            )
            self.table_header.grid_columnconfigure(column, minsize=0)
        for card in self.cards.values():
            card.apply_layout(widths, compact)

    def _group(self, task):
        if task.status in ("running", "waiting", "paused"):
            return "下载中"
        if task.status == "done":
            return "已完成"
        if task.status in ("failed", "cancelled"):
            return "失败"
        return "全部"

    def add_task(self, task):
        card = self.cards.get(task.idx)
        if card is not None:
            card.set_task(task)
            self.refresh()
            return
        card = TaskCard(self.scroll.inner, self.app, task)
        card.grid(row=len(self.order), column=0, sticky="ew", pady=(0, 4))
        self.cards[task.idx] = card
        width = self.scroll.canvas.winfo_width()
        compact = width > 1 and width < 900
        card.apply_layout(
            column_widths(width if width > 1 else 900, compact), compact
        )
        self.after_idle(self._apply_compact)
        self.order.append(task.idx)
        self.refresh()

    def remove_task(self, idx, cleanup=False):
        card = self.cards.pop(idx, None)
        if card is not None:
            task = card.task
            card.destroy()
            # 手动移除失败任务时，顺带清掉断点文件，避免残留
            if cleanup and task.status in ("failed", "cancelled"):
                self.app.drop_task_files(idx)
        if idx in self.order:
            self.order.remove(idx)
        for row, task_idx in enumerate(self.order):
            self.cards[task_idx].grid_configure(row=row)
        self.refresh()

    def clear_completed(self):
        for idx in list(self.order):
            card = self.cards.get(idx)
            if card is not None and card.task.status == "done":
                self.remove_task(idx)
        self.refresh()
        # 同步持久化：移除对应完成记录
        app = self.app
        alive = {
            str(card.task.result_path or card.task.dest)
            for card in app.pages["download"].cards.values()
            if card.task.status == "done"
        }
        app.completed_records = [
            record
            for record in app.completed_records
            if record.get("path") in alive
        ]
        app._save_tasks()

    def retry_failed(self):
        failed = [
            idx
            for idx, card in self.cards.items()
            if card.task.status == "failed"
        ]
        if not failed:
            self.app.toast("没有失败的任务")
            return
        for idx in failed:
            self.app.retry_task(idx)

    def refresh(self):
        counts = {name: 0 for name in self.FILTERS}
        total_speed = 0.0
        for idx in self.order:
            card = self.cards[idx]
            card.refresh()
            group = self._group(card.task)
            counts["全部"] += 1
            counts[group] += 1
            if card.task.status == "running":
                total_speed += card.task.speed
            visible = self.current_filter == "全部" or self.current_filter == group
            card.set_visible(visible)
        for name, label in self.tabs.items():
            active = name == self.current_filter
            label.configure(
                text=f"{name} {counts[name]}",
                bg=NAV_ACTIVE if active else BG,
                fg=BLUE if active else MUTED,
                font=f(10, "bold" if active else "normal"),
            )
        if counts["全部"] == 0:
            self.summary.configure(text="暂无下载任务", fg=SUBTLE)
        else:
            downloading = counts["下载中"]
            done = counts["已完成"]
            self.summary.configure(
                text=(
                    f"{downloading} 个下载中 · {done} 个已完成 · "
                    f"{fmt_speed(total_speed)}"
                ),
                fg=GREEN if any(
                    self.cards[idx].task.status == "running"
                    for idx in self.order
                ) else SUBTLE,
            )
        visible_count = sum(
            1
            for idx in self.order
            if self.current_filter == "全部"
            or self.current_filter == self._group(self.cards[idx].task)
        )
        if visible_count:
            self.empty.grid_remove()
        else:
            messages = {
                "全部": "暂无下载任务，去软件库选择软件开始下载",
                "下载中": "当前没有正在下载或排队中的任务",
                "已完成": "暂无已完成任务",
                "失败": "暂无失败任务",
            }
            self.empty.configure(text=messages.get(self.current_filter, ""))
            self.empty.grid(row=0, column=0, sticky="ew")

    def set_filter(self, name):
        self.current_filter = name
        self.refresh()


