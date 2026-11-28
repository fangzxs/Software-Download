"""把脚本目录里误存成 SVG 的 icon.png 转成真正的 PNG。

用法：
    python tools/fix_svg_icons.py            # 扫描 scripts/ 下所有脚本
    python tools/fix_svg_icons.py 路径 ...   # 只处理指定目录
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

try:
    import resvg_py
    from PIL import Image
except ImportError as exc:  # pragma: no cover - 依赖缺失时给出提示
    raise SystemExit(f"需要 Pillow 与 resvg-py：{exc}") from exc

ICON_NAME = "icon.png"
SIZE = 128
SVG_MARKS = (b"<?xml", b"<svg", b"<!DOCTYPE svg")


def is_svg(path: Path) -> bool:
    try:
        head = path.read_bytes()[:64].lstrip()
    except OSError:
        return False
    return head.startswith(SVG_MARKS)


def render(svg_text: str) -> Image.Image:
    raw = resvg_py.svg_to_bytes(svg_string=svg_text, width=SIZE * 2, height=SIZE * 2)
    return Image.open(io.BytesIO(bytes(raw))).convert("RGBA")


def fix_icon(folder: Path) -> bool:
    icon = folder / ICON_NAME
    if not icon.is_file() or not is_svg(icon):
        return False

    image = render(icon.read_text(encoding="utf-8", errors="replace"))
    image.thumbnail((SIZE, SIZE), Image.LANCZOS)
    canvas = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    canvas.paste(image, ((SIZE - image.width) // 2, (SIZE - image.height) // 2), image)
    canvas.save(icon)
    print(f"fixed  {folder.relative_to(ROOT)}/{ICON_NAME}  {icon.stat().st_size} bytes")
    return True


def iter_folders(base: Path):
    for path in sorted(base.iterdir()):
        if path.is_dir() and (path / "main.py").is_file():
            yield path


def main(argv: list[str]) -> int:
    if argv:
        folders = [Path(arg).resolve() for arg in argv]
    else:
        scripts = ROOT / "scripts"
        folders = [
            sub
            for category in sorted(scripts.iterdir())
            if category.is_dir()
            for sub in iter_folders(category)
        ]

    changed = sum(1 for folder in folders if fix_icon(folder))
    print(f"{changed} 个图标已转成 PNG")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
