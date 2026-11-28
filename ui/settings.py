"""设置页面。"""

import tkinter as tk
from tkinter import filedialog, ttk

from core.constants import APP_VERSION
from .theme import BG, WHITE, BORDER, TEXT, MUTED, f
from .widgets import ScrollFrame, button


class SettingsPage(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=BG)
        self.app = app
        self.dir_var = tk.StringVar(value=app.out_dir)
        self.concurrency_var = tk.StringVar(
            value=str(app.settings.get("max_concurrent", 2))
        )
        self._check_vars = []
        self._build()

    def _section(self, title):
        frame = tk.Frame(
            self.scroll.inner,
            bg=WHITE,
            highlightbackground=BORDER,
            highlightthickness=1,
        )
        frame.pack(fill="x", pady=(0, 10))
        tk.Label(
            frame, text=title, bg=WHITE, fg=TEXT, font=f(11, "bold"), anchor="w"
        ).pack(fill="x", padx=18, pady=(12, 6))
        return frame

    def _build(self):
        head = tk.Frame(self, bg=BG)
        head.pack(fill="x", padx=28, pady=(18, 0))
        tk.Label(
            head, text="设置", bg=BG, fg=TEXT, font=f(19, "bold"), anchor="w"
        ).pack(anchor="w")
        tk.Label(
            head,
            text="下载目录、并发数、脚本与界面选项",
            bg=BG,
            fg=MUTED,
            font=f(9),
            anchor="w",
        ).pack(anchor="w", pady=(3, 0))

        self.scroll = ScrollFrame(self, bg=BG)
        self.scroll.pack(fill="both", expand=True, padx=22, pady=(12, 8))

        location = self._section("保存位置")
        row = tk.Frame(location, bg=WHITE)
        row.pack(fill="x", padx=18, pady=(0, 12))
        entry = tk.Entry(
            row,
            textvariable=self.dir_var,
            bg="#F8FAFC",
            fg=TEXT,
            relief="flat",
            font=f(9),
            highlightbackground=BORDER,
            highlightthickness=1,
        )
        entry.pack(side="left", fill="x", expand=True, ipady=6)
        button(
            row, "选择", self.choose_dir, kind="secondary", font_size=9
        ).pack(side="left", padx=(8, 0))
        button(
            row, "打开", self.app.open_dir, kind="secondary", font_size=9
        ).pack(side="left", padx=(6, 0))

        download = self._section("下载")
        row = tk.Frame(download, bg=WHITE)
        row.pack(fill="x", padx=18, pady=(0, 8))
        tk.Label(
            row,
            text="同时下载任务数",
            bg=WHITE,
            fg=TEXT,
            font=f(9),
            width=18,
            anchor="w",
        ).pack(side="left")
        combo = ttk.Combobox(
            row,
            textvariable=self.concurrency_var,
            values=("1", "2", "3", "4", "5", "6", "7", "8"),
            state="readonly",
            width=10,
            font=f(9),
            style="Demo.TCombobox",
        )
        combo.pack(side="left")
        combo.bind(
            "<<ComboboxSelected>>",
            lambda _e: self.app.set_concurrency(self.concurrency_var.get()),
        )
        self._check(download, "使用系统代理（Windows 设置）", "use_system_proxy", True)
        self._check(download, "下载完成后提示", "notify_done", True)
        self._check(download, "完成后打开下载目录", "open_after_done", False)

        launch = self._section("启动")
        self._check(launch, "启动时自动获取链接", "auto_fetch", True)
        tk.Label(
            launch,
            text="关闭后需要在软件库点“获取最新链接”手动获取。",
            bg=WHITE,
            fg=MUTED,
            font=f(8),
            anchor="w",
        ).pack(fill="x", padx=18, pady=(0, 12))

        scripts = self._section("脚本")
        self.script_label = tk.Label(
            scripts,
            text="",
            bg=WHITE,
            fg=MUTED,
            font=f(9),
            anchor="w",
        )
        self.script_label.pack(fill="x", padx=18, pady=(0, 8))
        buttons = tk.Frame(scripts, bg=WHITE)
        buttons.pack(fill="x", padx=18, pady=(0, 12))
        button(
            buttons, "打开脚本目录", self.app.open_scripts_dir, font_size=9
        ).pack(side="left")
        button(
            buttons, "重新加载脚本", self.app.reload_scripts, font_size=9
        ).pack(side="left", padx=(6, 0))

        ui = self._section("界面")
        tk.Label(
            ui,
            text="当前版本固定使用高 DPI 适配。",
            bg=WHITE,
            fg=MUTED,
            font=f(9),
            anchor="w",
        ).pack(fill="x", padx=18, pady=(0, 12))

        about = self._section("关于")
        tk.Label(
            about,
            text=(
                f"官网软件下载器 v{APP_VERSION}\n"
                "下载核心、脚本与界面均为本地运行。"
            ),
            bg=WHITE,
            fg=MUTED,
            font=f(9),
            justify="left",
            anchor="w",
        ).pack(fill="x", padx=18, pady=(0, 12))

    def _check(self, parent, label, key, default):
        var = tk.BooleanVar(value=bool(self.app.settings.get(key, default)))
        self._check_vars.append(var)
        row = tk.Frame(parent, bg=WHITE)
        row.pack(fill="x", padx=18, pady=(0, 6))
        tk.Checkbutton(
            row,
            text=label,
            variable=var,
            command=lambda: self.app.set_setting(key, var.get()),
            bg=WHITE,
            fg=TEXT,
            activebackground=WHITE,
            activeforeground=TEXT,
            selectcolor=WHITE,
            font=f(9),
            bd=0,
            highlightthickness=0,
        ).pack(side="left")

    def choose_dir(self):
        directory = filedialog.askdirectory(
            initialdir=self.dir_var.get() or self.app.out_dir,
            title="选择保存目录",
        )
        if directory:
            self.dir_var.set(directory)
            self.app.set_out_dir(directory)

    def refresh(self):
        self.dir_var.set(self.app.out_dir)
        self.concurrency_var.set(str(self.app.settings.get("max_concurrent", 2)))
        if self.app.items:
            sources = {}
            for item in self.app.items:
                sources[item.get("source", "本地")] = (
                    sources.get(item.get("source", "本地"), 0) + 1
                )
            parts = " · ".join(f"{key} {value} 个" for key, value in sources.items())
            self.script_label.configure(text=f"当前脚本：{parts}")
        else:
            self.script_label.configure(text="当前没有可用脚本")


