"""界面主题、颜色与字体。"""

import ctypes
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
ASSETS = BASE / "assets"

if sys.platform == "win32":
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

BG = "#F4F6FA"
WHITE = "#FFFFFF"
SIDEBAR = "#FFFFFF"
BORDER = "#E5EAF1"
TEXT = "#1F2937"
MUTED = "#4B5563"
SUBTLE = "#64748B"
BLUE = "#3B82F6"
BLUE_DARK = "#2563EB"
BLUE_LIGHT = "#EFF6FF"
NAV_ACTIVE = "#EAF2FF"
HOVER = "#F7FAFF"
GREEN = "#10B981"
RED = "#EF4444"
FONT = "Microsoft YaHei UI"


def f(size=10, weight="normal"):
    """统一字体：整体比原来大 1px，提升可读性。"""
    return (FONT, size + 1, weight)


def app_icon_path():
    """程序图标优先 PNG，也支持 ICO。"""
    for name in ("app_icon.png", "app_icon.ico"):
        path = ASSETS / name
        if path.is_file():
            return path
    return None
