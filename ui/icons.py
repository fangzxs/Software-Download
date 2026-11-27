"""图标加载与缓存：脚本图标、首字母兜底图标、窗口图标。"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageTk

from .theme import app_icon_path

FALLBACK_COLORS = ("#3B82F6", "#10B981", "#F59E0B", "#EF4444", "#8B5CF6")


def fallback_image(name: str) -> Image.Image:
    """生成带首字母的圆角方块图标。"""
    color = FALLBACK_COLORS[sum(ord(ch) for ch in name) % len(FALLBACK_COLORS)]
    image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((2, 2, 62, 62), radius=14, fill=color)
    text = (name[:1] or "?").upper()
    try:
        from PIL import ImageFont

        font = ImageFont.truetype("msyh.ttc", 30)
    except OSError:
        font = None
    draw.text((32, 32), text, fill="white", font=font, anchor="mm")
    return image


class IconStore:
    """按 (来源, 尺寸) 缓存 PhotoImage，避免重复解码。"""

    def __init__(self):
        self._cache = {}

    def get(self, source, size):
        key = (str(source), size)
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        path = Path(str(source)) if source else None
        name = Path(str(source)).stem if source else "?"
        try:
            if path and path.is_file():
                image = Image.open(path).convert("RGBA")
            else:
                image = fallback_image(name)
        except (OSError, ValueError):
            image = fallback_image(name)
        image = image.resize((size, size), Image.LANCZOS)
        photo = ImageTk.PhotoImage(image)
        self._cache[key] = photo
        return photo


def apply_window_icon(window) -> None:
    """设置任务栏/窗口图标；失败时保持默认。"""
    try:
        path = app_icon_path()
        if not path:
            return
        image = Image.open(path).convert("RGBA")
        photo = ImageTk.PhotoImage(image)
        window._app_icon = photo  # 保持引用，避免被回收
        window.iconphoto(True, photo)
    except (OSError, ValueError):
        return


def app_icon_source():
    """侧边栏品牌图标来源；没有图标时返回 None，由兜底图标接手。"""
    try:
        return app_icon_path()
    except (OSError, ValueError):
        return None
