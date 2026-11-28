"""软件库页面与软件卡片。"""

import locale
import tkinter as tk
from tkinter import ttk

try:
    locale.setlocale(locale.LC_COLLATE, "Chinese_China.936")
except locale.Error:
    pass


def _sort_key(name):
    """Windows 中文排序按拼音；其他平台或语言环境异常时退回大小写。"""
    try:
        return locale.strxfrm(str(name).casefold())
    except Exception:
        return str(name).casefold()

from .theme import (
    BG, WHITE, BORDER, TEXT, MUTED, SUBTLE,
    BLUE, BLUE_LIGHT, HOVER, GREEN, RED, f,
)
from .widgets import ScrollFrame, button


class SoftwareCard(tk.Frame):
    WIDTH = 164
    HEIGHT = 150

    def __init__(self, master, data, page, icon):
        super().__init__(
            master,
            width=self.WIDTH,
            height=self.HEIGHT,
            bg=WHITE,
            highlightbackground=BORDER,
            highlightthickness=1,
            cursor="hand2",
        )
        self.grid_propagate(False)
        self.pack_propagate(False)
        self.data = data
        self.page = page
        self.selected = False
        self.hovering = False
        self.visible = True
        self._tooltip_job = None
        self._leave_job = None
        self._icon_key = None

        self.icon_label = tk.Label(self, image=icon, bg=WHITE)
        self.icon_label.pack(pady=(10, 4))
        self.name_label = tk.Label(
            self, text=data["name"], bg=WHITE, fg=TEXT, font=f(10, "bold")
        )
        self.name_label.pack()
        self.version_label = tk.Label(
            self, text=data["version"], bg=WHITE, fg=SUBTLE, font=f(8)
        )
        self.version_label.pack(pady=(0, 4))

        bottom = tk.Frame(self, bg=WHITE)
        bottom.pack(fill="x", padx=10, pady=(0, 8))
        self.source_label = tk.Label(
            bottom,
            text=f'{data["source"]} · {data["status"]}',
            bg=WHITE,
            fg=self._status_color(data["status"]),
            font=f(8),
            anchor="w",
        )
        self.source_label.pack(side="left")
        self.check = tk.Canvas(
            bottom, width=18, height=18, bg=WHITE, highlightthickness=0
        )
        self.check.pack(side="right")
        self._draw_check()

        self.bg_targets = [
            self,
            self.icon_label,
            self.name_label,
            self.version_label,
            bottom,
            self.source_label,
        ]
        for widget in [self] + self._descendants():
            widget.bind("<Button-1>", self._click)
            widget.bind("<Double-1>", self._double)
            widget.bind("<Enter>", self._enter)
            widget.bind("<Leave>", self._leave)

    def _descendants(self):
        widgets = []
        stack = list(self.winfo_children())
        while stack:
            widget = stack.pop()
            widgets.append(widget)
            stack.extend(widget.winfo_children())
        return widgets

    def bind_context_menu(self):
        """给卡片和子控件绑定右键菜单。"""
        for widget in [self] + self._descendants():
            widget.bind("<Button-3>", self._context_menu, add="+")

    def _context_menu(self, event):
        app = self.page.app
        idx = self.data["id"]
        menu = tk.Menu(self, tearoff=0, font=f(9))
        menu.add_command(label="重新获取链接", command=lambda: app.fetch_one(idx))
        if app.downloaded_path.get(idx):
            menu.add_command(
                label="打开已下载文件", command=lambda: app.open_software(idx)
            )
        elif idx in app.results:
            menu.add_command(label="下载这个", command=lambda: app.download_one(idx))
        menu.add_separator()
        menu.add_command(label="打开下载目录", command=app.open_dir)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            try:
                menu.grab_release()
            except tk.TclError:
                pass

    @staticmethod
    def _status_color(status):
        if status == "已下载":
            return GREEN
        if status == "已下载旧版":
            return "#D97706"
        if status == "已获取":
            return BLUE
        if status == "失败":
            return RED
        return SUBTLE

    def _draw_check(self):
        self.check.delete("all")
        if self.selected:
            self.check.create_oval(1, 1, 17, 17, fill=BLUE, outline=BLUE)
            self.check.create_text(
                9, 8, text="✓", fill=WHITE, font=("Segoe UI Symbol", 8, "bold")
            )
        else:
            self.check.create_oval(
                2, 2, 16, 16, fill=WHITE, outline="#CBD5E1", width=1
            )

    def _set_bg(self, color):
        for widget in self.bg_targets:
            widget.configure(bg=color)
        self.check.configure(bg=color)

    def _apply_style(self):
        if self.selected:
            self.configure(highlightbackground=BLUE)
            self._set_bg(BLUE_LIGHT)
        elif self.hovering:
            self.configure(highlightbackground="#93C5FD")
            self._set_bg(HOVER)
        else:
            self.configure(highlightbackground=BORDER)
            self._set_bg(WHITE)
        self._draw_check()

    def set_selected(self, selected):
        self.selected = selected
        self._apply_style()

    def refresh(self, data=None):
        if data is not None:
            self.data = data
        self.name_label.configure(text=self.data["name"])
        self.version_label.configure(text=self.data["version"])
        self.source_label.configure(
            text=f'{self.data["source"]} · {self.data["status"]}',
            fg=self._status_color(self.data["status"]),
        )
        icon_key = str(self.data.get("icon"))
        if icon_key != self._icon_key:
            self._icon_key = icon_key
            icon = self.page.app.get_icon(self.data["icon"], 40)
            self.icon = icon
            self.icon_label.configure(image=icon)
        self._apply_style()

    def set_visible(self, visible):
        self.visible = visible
        if visible:
            self.grid()
        else:
            self.grid_remove()

    def _click(self, _event=None):
        self.page.toggle_card(self.data["id"])
        self.page.app.tooltip.hide()
        return "break"

    def _double(self, _event=None):
        self.page.app.open_software(self.data["id"])
        return "break"

    def _enter(self, _event=None):
        self.hovering = True
        if self._leave_job:
            self.after_cancel(self._leave_job)
            self._leave_job = None
        self._apply_style()
        if self._tooltip_job:
            self.after_cancel(self._tooltip_job)
        self._tooltip_job = self.after(350, self._show_tooltip)

    def _leave(self, _event=None):
        if self._leave_job:
            self.after_cancel(self._leave_job)
        self._leave_job = self.after(80, self._leave_check)

    def _leave_check(self):
        self._leave_job = None
        if self._pointer_inside():
            return
        self.hovering = False
        if self._tooltip_job:
            self.after_cancel(self._tooltip_job)
            self._tooltip_job = None
        self._apply_style()
        self.page.app.tooltip.hide()

    def _pointer_inside(self):
        x, y = self.winfo_pointerxy()
        widget = self.winfo_containing(x, y)
        while widget is not None:
            if widget is self:
                return True
            widget = getattr(widget, "master", None)
        return False

    def _show_tooltip(self):
        self._tooltip_job = None
        if self.hovering:
            self.page.app.tooltip.show(self.data, self)


class CategorySection(tk.Frame):
    def __init__(self, master, name, cards_data, page):
        super().__init__(master, bg=BG)
        self.name = name
        self.page = page
        self.cards = []
        self.collapsed = False
        self.visible = True

        self.header = tk.Frame(self, bg=BG, height=30, cursor="hand2")
        self.header.pack(fill="x")
        self.header.pack_propagate(False)
        self.chevron = tk.Label(
            self.header, text="▾", bg=BG, fg=MUTED, font=f(9), width=2
        )
        self.chevron.pack(side="left")
        self.title = tk.Label(
            self.header, text=name, bg=BG, fg=TEXT, font=f(10, "bold")
        )
        self.title.pack(side="left")
        self.count = tk.Label(self.header, text="", bg=BG, fg=SUBTLE, font=f(8))
        self.count.pack(side="left", padx=(8, 0))
        self.check = tk.Label(
            self.header, text="☐", bg=BG, fg=MUTED, font=f(11), cursor="hand2"
        )
        self.check.pack(side="right", padx=(0, 4))
        self.check_text = tk.Label(
            self.header,
            text="全选本类",
            bg=BG,
            fg=SUBTLE,
            font=f(8),
            cursor="hand2",
        )
        self.check_text.pack(side="right")
        for widget in (self.check, self.check_text):
            widget.bind("<Button-1>", self._toggle_all)
        for widget in (self.header, self.chevron, self.title, self.count):
            widget.bind("<Button-1>", self._toggle_collapse)

        self.body = tk.Frame(self, bg=BG)
        self.body.pack(fill="x")
        self.columns = 5
        for index, data in enumerate(cards_data):
            card = SoftwareCard(
                self.body, data, page, page.app.get_icon(data["icon"], 40)
            )
            card.grid(
                row=index // self.columns,
                column=index % self.columns,
                padx=(0, 10),
                pady=(5, 0),
                sticky="nw",
            )
            self.cards.append(card)
            page.cards[data["id"]] = card
            card.bind_context_menu()
        self.refresh()

    def reflow(self, columns):
        """窗口宽度变化时重新排列卡片列数。"""
        columns = max(2, int(columns))
        if columns == self.columns:
            return
        self.columns = columns
        for index, card in enumerate(self.cards):
            card.grid_configure(
                row=index // columns, column=index % columns
            )

    def _toggle_collapse(self, _event=None):
        self.collapsed = not self.collapsed
        self.chevron.configure(text="▸" if self.collapsed else "▾")
        self._apply_visibility()
        return "break"

    def _toggle_all(self, _event=None):
        if all(card.selected for card in self.cards):
            self.page.clear_category(self.name)
        else:
            self.page.select_category(self.name)
        return "break"

    def _apply_visibility(self):
        if self.visible and not self.collapsed:
            self.body.pack(fill="x")
        else:
            self.body.pack_forget()

    def set_visible(self, visible):
        self.visible = visible
        if visible:
            self.grid()
        else:
            self.grid_remove()
        self._apply_visibility()

    def refresh(self):
        selected = sum(1 for card in self.cards if card.selected)
        total = len(self.cards)
        state = "☐" if selected == 0 else ("☑" if selected == total else "▣")
        text = f"{selected}/{total}"
        if getattr(self, "_last_count", None) != text:
            self._last_count = text
            self.count.configure(text=text)
        if getattr(self, "_last_state", None) != state:
            self._last_state = state
            self.check.configure(text=state, fg=BLUE if selected else MUTED)


class SoftwarePage(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=BG)
        self.app = app
        self.selected = set()
        self.cards = {}
        self.sections = []
        self.search_var = tk.StringVar()
        self.placeholder = "搜索软件..."
        self._search_job = None
        self._build()

    def _build(self):
        head = tk.Frame(self, bg=BG)
        head.pack(fill="x", padx=28, pady=(18, 0))
        title_box = tk.Frame(head, bg=BG)
        title_box.pack(side="left", fill="x", expand=True)
        tk.Label(
            title_box, text="软件库", bg=BG, fg=TEXT, font=f(19, "bold"), anchor="w"
        ).pack(anchor="w")
        tk.Label(
            title_box,
            text="选择要下载的软件，支持分类折叠与批量选择",
            bg=BG,
            fg=MUTED,
            font=f(9),
            anchor="w",
        ).pack(anchor="w", pady=(3, 0))

        search_box = tk.Frame(
            head,
            bg=WHITE,
            highlightbackground=BORDER,
            highlightthickness=1,
            padx=10,
            pady=6,
        )
        search_box.pack(side="right", pady=(6, 0))
        tk.Label(search_box, text="⌕", bg=WHITE, fg=SUBTLE, font=f(12)).pack(
            side="left"
        )
        self.search_entry = tk.Entry(
            search_box,
            textvariable=self.search_var,
            bd=0,
            bg=WHITE,
            fg=SUBTLE,
            font=f(10),
            width=22,
            insertbackground=TEXT,
        )
        self.search_entry.pack(side="left", padx=(6, 0))
        self.search_entry.insert(0, self.placeholder)
        self.search_entry.bind("<FocusIn>", self._focus_in)
        self.search_entry.bind("<FocusOut>", self._focus_out)
        # 用变量监听而不是 KeyRelease：中文输入法、粘贴、删除按钮都能触发。
        self.search_var.trace_add("write", self._on_search_change)

        actions = tk.Frame(self, bg=BG)
        actions.pack(fill="x", padx=28, pady=(12, 2))
        # 全选 / 取消全选合并成一个切换按钮
        self.btn_all = button(
            actions,
            f"全选全部 ({len(self.app.software)})",
            self.toggle_all,
            kind="secondary",
        )
        self.btn_all.pack(side="left")
        button(actions, "反选", self.invert_all).pack(side="left", padx=(6, 0))
        self.selected_label = tk.Label(
            actions, text="已选 0 项", bg=BG, fg=MUTED, font=f(9)
        )
        self.selected_label.pack(side="left", padx=(14, 0))
        self.btn_fetch = button(
            actions,
            "获取最新链接",
            self.app.start_fetch,
            kind="primary",
        )
        self.btn_fetch.pack(side="right")
        self.fetch_hint = tk.Label(
            actions, text="", bg=BG, fg=SUBTLE, font=f(8)
        )
        self.fetch_hint.pack(side="right", padx=(0, 10))

        # 获取链接时的细进度条（默认隐藏）
        self.fetch_progress = ttk.Progressbar(
            self,
            style="Demo.Horizontal.TProgressbar",
            maximum=100,
            value=0,
        )
        self.fetch_text = tk.Label(
            self, text="", bg=BG, fg=SUBTLE, font=f(8), anchor="w"
        )

        self.bottom = tk.Frame(
            self, bg=WHITE, highlightbackground=BORDER, highlightthickness=1
        )
        self.bottom.pack(side="bottom", fill="x")
        bottom_inner = tk.Frame(self.bottom, bg=WHITE)
        bottom_inner.pack(fill="x", padx=28, pady=8)
        self.bottom_label = tk.Label(
            bottom_inner, text="已选 0 项", bg=WHITE, fg=TEXT, font=f(9)
        )
        self.bottom_label.pack(side="left")
        self.btn_download = button(
            bottom_inner,
            "下载选中 (0)",
            self.app.start_download,
            kind="primary",
            padx=18,
            pady=8,
        )
        self.btn_download.pack(side="right")
        self.btn_download.set_enabled(False)
        button(
            bottom_inner,
            "打开下载目录",
            self.app.open_dir,
            kind="secondary",
        ).pack(side="right", padx=(0, 8))

        self.scroll = ScrollFrame(self, bg=BG)
        self.scroll.pack(fill="both", expand=True, padx=22, pady=(4, 12))
        self.scroll.inner.grid_columnconfigure(0, weight=1)

        grouped, order = {}, []
        for item in self.app.software:
            if item["category"] not in grouped:
                grouped[item["category"]] = []
                order.append(item["category"])
            grouped[item["category"]].append(item)
        for category in order:
            grouped[category].sort(key=lambda item: _sort_key(item["name"]))
        order.sort(key=_sort_key)
        for row, category in enumerate(order):
            section = CategorySection(
                self.scroll.inner, category, grouped[category], self
            )
            section.grid(row=row, column=0, sticky="ew", pady=(0, 4))
            self.sections.append(section)
        self.scroll.canvas.bind("<Configure>", self._on_canvas_resize, add="+")
        self.after_idle(self._apply_columns)
        self.update_selection_ui()

    def _on_canvas_resize(self, _event=None):
        self.after_idle(self._apply_columns)

    def _apply_columns(self):
        """按可用宽度决定每行放几张卡片。"""
        width = self.scroll.canvas.winfo_width() - 10
        if width <= 1:
            return
        step = SoftwareCard.WIDTH + 10
        columns = max(2, width // step)
        for section in self.sections:
            section.reflow(columns)

    def _focus_in(self, _event=None):
        if self.search_var.get() == self.placeholder:
            self.search_var.set("")
            self.search_entry.configure(fg=TEXT)

    def _focus_out(self, _event=None):
        if not self.search_var.get().strip():
            self.search_var.set(self.placeholder)
            self.search_entry.configure(fg=SUBTLE)

    def _on_search_change(self, *_args):
        """任何输入方式都要触发过滤：中文输入法、粘贴不会发 KeyRelease。"""
        if self._search_job is not None:
            try:
                self.after_cancel(self._search_job)
            except tk.TclError:
                pass
        self._search_job = self.after(120, self._run_search)

    def _run_search(self):
        self._search_job = None
        if not self.winfo_exists():
            return
        self.filter_cards()

    def _query(self):
        raw = self.search_var.get()
        # 极端情况（输入法把提示文字一起提交）也要能搜到东西。
        if self.placeholder in raw:
            raw = raw.replace(self.placeholder, "")
        return raw.strip().lower()

    def filter_cards(self, _event=None):
        query = self._query()
        for section in self.sections:
            visible = 0
            for card in section.cards:
                data = card.data
                match = (
                    not query
                    or query in data["name"].lower()
                    or query in data["version"].lower()
                    or query in data["category"].lower()
                    or query in str(data["id"]).lower()
                    or query in data["filename"].lower()
                )
                card.set_visible(match)
                visible += 1 if match else 0
            section.set_visible(visible > 0)
        self.update_selection_ui()

    def toggle_card(self, software_id):
        if software_id in self.selected:
            self.selected.remove(software_id)
        else:
            self.selected.add(software_id)
        self.update_selection_ui({software_id})

    def select_all(self):
        self.selected = {item["id"] for item in self.app.software}
        self.update_selection_ui()

    def clear_all(self):
        self.selected.clear()
        self.update_selection_ui()

    def toggle_all(self):
        """已全选则取消，否则全选。"""
        all_ids = {item["id"] for item in self.app.software}
        if all_ids and self.selected >= all_ids:
            self.clear_all()
        else:
            self.select_all()

    def invert_all(self):
        all_ids = {item["id"] for item in self.app.software}
        self.selected = all_ids - self.selected
        self.update_selection_ui()

    def select_category(self, category):
        changed = set()
        for item in self.app.software:
            if item["category"] == category:
                self.selected.add(item["id"])
                changed.add(item["id"])
        self.update_selection_ui(changed)

    def clear_category(self, category):
        changed = set()
        for item in self.app.software:
            if item["category"] == category:
                self.selected.discard(item["id"])
                changed.add(item["id"])
        self.update_selection_ui(changed)

    def update_selection_ui(self, changed=None):
        """changed 给定时只同步这几张卡片，避免每次点击都重刷全部。"""
        if changed is None:
            targets = self.cards.items()
        else:
            targets = [
                (sid, self.cards[sid]) for sid in changed if sid in self.cards
            ]
        for software_id, card in targets:
            card.set_selected(software_id in self.selected)
        for section in self.sections:
            section.refresh()
        count = len(self.selected)
        hidden = sum(
            1
            for software_id in self.selected
            if software_id in self.cards and not self.cards[software_id].visible
        )
        label = f"已选 {count} 项"
        if hidden:
            label += f"（其中 {hidden} 项未显示）"
        self.selected_label.configure(text=label, fg=BLUE if count else MUTED)
        self.bottom_label.configure(text=label, fg=TEXT)
        self.btn_download.set_text(f"下载选中 ({count})")
        self.btn_download.set_enabled(count > 0)
        total = len(self.app.software)
        if total and count >= total:
            self.btn_all.set_text("取消全选")
        else:
            self.btn_all.set_text(f"全选全部 ({total})")

    def select_ids(self, ids):
        self.selected = set(ids)
        self.update_selection_ui()

    def refresh_card(self, idx):
        """只刷新单个卡片，获取链接过程中用，避免每次都重绘全部卡片。"""
        card = self.cards.get(idx)
        if card is None:
            return
        view = self.app.card_view(idx)
        if view is not None:
            card.refresh(view)

    def refresh_cards(self):
        for idx, card in self.cards.items():
            view = self.app.card_view(idx)
            if view is not None:
                card.refresh(view)
        for section in self.sections:
            section.refresh()

    # ---------- 获取链接进度 ----------

    def set_fetch_hint(self, text):
        self.fetch_hint.configure(text=text)

    def set_fetch_progress(self, done, total):
        if not self.fetch_progress.winfo_ismapped():
            self.fetch_progress.pack(
                fill="x", padx=28, pady=(6, 0), before=self.scroll
            )
            self.fetch_text.pack(fill="x", padx=28, before=self.scroll)
        value = (done * 100 // total) if total else 0
        self.fetch_progress.configure(value=value)
        self.fetch_text.configure(text=f"正在获取链接 {done}/{total}")
        self.btn_fetch.set_text(f"获取中 {done}/{total}")

    def clear_fetch_progress(self, summary=""):
        self.fetch_progress.pack_forget()
        self.fetch_text.pack_forget()
        self.btn_fetch.set_text("获取最新链接")
        if summary:
            self.fetch_text.configure(text=summary)


