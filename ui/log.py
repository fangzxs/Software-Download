"""运行日志页面。"""

import tkinter as tk
from tkinter import ttk

from .theme import BG, WHITE, BORDER, TEXT, MUTED, f
from .widgets import button


class LogPage(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=BG)
        self.app = app
        head = tk.Frame(self, bg=BG)
        head.pack(fill="x", padx=28, pady=(18, 0))
        row = tk.Frame(head, bg=BG)
        row.pack(fill="x")
        tk.Label(
            row, text="运行日志", bg=BG, fg=TEXT, font=f(19, "bold"), anchor="w"
        ).pack(side="left")
        button(row, "清空", self.clear, font_size=9).pack(side="right")
        tk.Label(
            head,
            text="记录获取链接、下载开始/结束和错误信息",
            bg=BG,
            fg=MUTED,
            font=f(9),
            anchor="w",
        ).pack(anchor="w", pady=(3, 0))
        body = tk.Frame(self, bg=WHITE, highlightbackground=BORDER, highlightthickness=1)
        body.pack(fill="both", expand=True, padx=22, pady=(8, 10))
        self.text = tk.Text(
            body,
            wrap="word",
            font=("Consolas", 9),
            bg=WHITE,
            fg="#374151",
            bd=0,
            padx=12,
            pady=10,
        )
        scrollbar = ttk.Scrollbar(
            body, orient="vertical", command=self.text.yview, style="Demo.Vertical.TScrollbar"
        )
        self.text.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.text.pack(side="left", fill="both", expand=True)
        self.text.configure(state="disabled")

    def append(self, message):
        self.text.configure(state="normal")
        self.text.insert("end", message + "\n")
        lines = int(self.text.index("end-1c").split(".")[0])
        if lines > 1200:
            self.text.delete("1.0", "200.0")
        self.text.see("end")
        self.text.configure(state="disabled")

    def clear(self):
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.configure(state="disabled")


