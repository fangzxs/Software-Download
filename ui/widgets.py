"""基础控件：按钮、导航、滚动区域和悬浮提示。"""

import tkinter as tk
from tkinter import ttk

from .theme import (
    BG, WHITE, SIDEBAR, TEXT, MUTED, SUBTLE,
    BLUE, BLUE_DARK, NAV_ACTIVE, f,
)


class Button(tk.Frame):
    def __init__(
        self,
        master,
        text,
        command,
        kind="ghost",
        padx=12,
        pady=6,
        font_size=10,
    ):
        self.kind = kind
        self.command = command
        self.enabled = True
        self.pressed = False
        if kind == "primary":
            self.bg, self.fg, self.hover, border = BLUE, WHITE, BLUE_DARK, BLUE
            self.active_bg = "#1D4ED8"
        elif kind == "secondary":
            self.bg, self.fg, self.hover, border = WHITE, TEXT, "#F5F8FC", "#DCE3EC"
            self.active_bg = "#E8EDF5"
        else:
            self.bg, self.fg, self.hover, border = BG, MUTED, "#EEF3FA", BG
            self.active_bg = "#E2E9F3"
        super().__init__(
            master,
            bg=self.bg,
            highlightbackground=border,
            highlightthickness=1 if kind != "ghost" else 0,
            cursor="hand2",
        )
        self.label = tk.Label(
            self,
            text=text,
            bg=self.bg,
            fg=self.fg,
            font=f(font_size),
            padx=padx,
            pady=pady,
            cursor="hand2",
        )
        self.label.pack()
        # Bind only the canonical click sequence. Tk aliases <Button-1> and
        # <ButtonPress-1>; binding both can replace the command callback.
        for widget in (self, self.label):
            widget.bind("<Button-1>", self._click)
            widget.bind("<Enter>", self._enter)
            widget.bind("<Leave>", self._leave)

    def _click(self, _event=None):
        if self.enabled and self.command:
            self.command()
        return "break"

    def _enter(self, _event=None):
        if self.enabled:
            self.configure(bg=self.hover)
            self.label.configure(bg=self.hover)

    def _leave(self, _event=None):
        if self.enabled:
            self.configure(bg=self.bg)
            self.label.configure(bg=self.bg)

    def set_enabled(self, enabled):
        self.enabled = enabled
        bg = self.bg if enabled else "#E8ECF2"
        fg = self.fg if enabled else "#A7B0BF"
        self.configure(bg=bg, cursor="hand2" if enabled else "arrow")
        self.label.configure(bg=bg, fg=fg, cursor="hand2" if enabled else "arrow")

    def set_text(self, text):
        self.label.configure(text=text)


def button(master, text, command, kind="ghost", padx=12, pady=6, font_size=10):
    return Button(master, text, command, kind, padx, pady, font_size)


class NavItem(tk.Frame):
    def __init__(self, master, icon, text, command, badge=None):
        super().__init__(master, bg=SIDEBAR, height=44, cursor="hand2")
        self.pack_propagate(False)
        self.command = command
        self.active = False
        self.bar = tk.Frame(self, width=3, bg=SIDEBAR)
        self.bar.pack(side="left", fill="y")
        self.icon_label = tk.Label(
            self, text=icon, bg=SIDEBAR, fg=MUTED, font=f(13), width=3
        )
        self.icon_label.pack(side="left")
        self.text_label = tk.Label(
            self, text=text, bg=SIDEBAR, fg=TEXT, font=f(10), anchor="w"
        )
        self.text_label.pack(side="left", fill="x", expand=True)
        if badge:
            tk.Label(
                self,
                text=str(badge),
                bg="#EF4444",
                fg=WHITE,
                font=f(8, "bold"),
                padx=5,
            ).pack(side="right", padx=(0, 16))
        for widget in (self, self.bar, self.icon_label, self.text_label):
            widget.bind("<Button-1>", lambda _e: self.command())
            widget.bind("<Enter>", self._enter)
            widget.bind("<Leave>", self._leave)

    def _paint(self, bg):
        self.configure(bg=bg)
        self.icon_label.configure(bg=bg, fg=BLUE if self.active else MUTED)
        self.text_label.configure(
            bg=bg,
            fg=BLUE if self.active else TEXT,
            font=f(10, "bold" if self.active else "normal"),
        )

    def _enter(self, _event=None):
        if not self.active:
            self._paint("#F7F9FC")

    def _leave(self, _event=None):
        if not self.active:
            self._paint(SIDEBAR)

    def set_active(self, active):
        self.active = active
        self._paint(NAV_ACTIVE if active else SIDEBAR)
        self.bar.configure(bg=BLUE if active else SIDEBAR)


class ScrollFrame(tk.Frame):
    def __init__(self, master, bg=BG):
        super().__init__(master, bg=bg)
        self._scroll_frame = self
        self.canvas = tk.Canvas(
            self, bg=bg, highlightthickness=0, bd=0, yscrollincrement=24
        )
        self.vsb = ttk.Scrollbar(
            self,
            orient="vertical",
            style="Demo.Vertical.TScrollbar",
            command=self.canvas.yview,
        )
        self.canvas.configure(yscrollcommand=self.vsb.set)
        self.vsb.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self.inner._scroll_canvas = self.canvas
        self.inner._scroll_frame = self
        self.window = self.canvas.create_window(
            (0, 0), window=self.inner, anchor="nw"
        )
        self.inner.bind("<Configure>", self._sync)
        self.canvas.bind("<Configure>", self._resize)

    def _sync(self, _event=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _resize(self, event):
        self.canvas.itemconfigure(self.window, width=event.width)

    def can_scroll(self):
        box = self.canvas.bbox("all")
        return bool(
            box and (box[3] - box[1]) > self.canvas.winfo_height() + 1
        )

    def _update_scrollbar(self):
        """滚动条常驻，避免出现/消失导致内容宽度抖动。"""
        return


class Tooltip:
    def __init__(self, app):
        self.app = app
        self.top = None
        self.icon_ref = None

    def show(self, data, widget):
        self.hide()
        top = tk.Toplevel(self.app)
        top.overrideredirect(True)
        top.attributes("-topmost", True)
        top.configure(bg="#DCE3EC")
        self.top = top
        outer = tk.Frame(top, bg="#DCE3EC", padx=1, pady=1)
        outer.pack()
        body = tk.Frame(outer, bg=WHITE, padx=14, pady=12)
        body.pack()

        head = tk.Frame(body, bg=WHITE)
        head.pack(fill="x")
        self.icon_ref = self.app.get_icon(data["icon"], 42)
        tk.Label(head, image=self.icon_ref, bg=WHITE).pack(side="left")
        title = tk.Frame(head, bg=WHITE)
        title.pack(side="left", padx=(10, 0))
        tk.Label(
            title,
            text=f'{data["name"]}  {data["version"]}',
            bg=WHITE,
            fg=TEXT,
            font=f(11, "bold"),
            anchor="w",
        ).pack(anchor="w")
        tk.Label(
            title,
            text=f'{data["source"]}脚本',
            bg=WHITE,
            fg=BLUE if data["source"] == "外部" else MUTED,
            font=f(9),
            anchor="w",
        ).pack(anchor="w")

        tk.Frame(body, bg="#EEF1F5", height=1).pack(fill="x", pady=(10, 8))
        for label, value in (
            ("状态", data["status"]),
            ("文件", data["filename"]),
            ("大小", data["size"]),
        ):
            if not value:
                continue
            row = tk.Frame(body, bg=WHITE)
            row.pack(fill="x", pady=1)
            tk.Label(
                row, text=label, bg=WHITE, fg=SUBTLE, font=f(9), width=4, anchor="w"
            ).pack(side="left")
            tk.Label(
                row,
                text=value,
                bg=WHITE,
                fg=TEXT,
                font=f(9),
                anchor="w",
                justify="left",
                wraplength=230,
            ).pack(side="left", fill="x", expand=True)
        tk.Label(
            body,
            text="单击卡片选中 / 取消选中",
            bg=WHITE,
            fg=SUBTLE,
            font=f(8),
            anchor="w",
        ).pack(fill="x", pady=(9, 0))

        top.update_idletasks()
        w, h = top.winfo_reqwidth(), top.winfo_reqheight()
        x = widget.winfo_rootx() + widget.winfo_width() + 10
        y = widget.winfo_rooty()
        if x + w > top.winfo_screenwidth() - 8:
            x = widget.winfo_rootx() - w - 10
        if y + h > top.winfo_screenheight() - 8:
            y = top.winfo_screenheight() - h - 8
        top.geometry(f"{w}x{h}+{max(8, x)}+{max(8, y)}")
        top.deiconify()
        top.lift()

    def hide(self):
        if self.top is not None:
            self.top.destroy()
            self.top = None


