"""加载 scripts/*/main.py 子脚本。"""

import importlib.util
import sys
from pathlib import Path


def _has_scripts(root: Path) -> bool:
    """兼容旧结构 scripts/软件/main.py 和新结构 scripts/分类/软件/main.py。"""
    return any(root.glob("*/main.py")) or any(root.glob("*/*/main.py"))


def scripts_dir():
    """Resolve editable external scripts first, then bundled scripts."""
    if not getattr(sys, "frozen", False):
        return Path(__file__).resolve().parent.parent / "scripts"

    executable_dir = Path(sys.executable).resolve().parent
    external = executable_dir / "scripts"
    if external.is_dir() and _has_scripts(external):
        return external

    bundled_root = getattr(sys, "_MEIPASS", None)
    if bundled_root:
        bundled = Path(bundled_root) / "scripts"
        if bundled.is_dir() and _has_scripts(bundled):
            return bundled
    return external


SCRIPTS_DIR = scripts_dir()

IMAGE_EXTENSIONS = (".png", ".ico", ".jpg", ".jpeg", ".webp", ".bmp", ".gif")


def _script_icon(folder: Path):
    """只按扩展名找图标，不要求文件叫 icon.png / favicon.ico。"""
    try:
        candidates = [
            path
            for path in folder.iterdir()
            if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
        ]
    except OSError:
        return None
    candidates.sort(
        key=lambda path: (
            IMAGE_EXTENSIONS.index(path.suffix.lower()),
            path.name.lower(),
        )
    )
    return candidates[0] if candidates else None


def scripts_source():
    if not getattr(sys, "frozen", False):
        return "内置"
    bundled_root = getattr(sys, "_MEIPASS", None)
    if not bundled_root:
        return "外部"
    try:
        Path(SCRIPTS_DIR).resolve().relative_to(Path(bundled_root).resolve())
    except ValueError:
        return "外部"
    return "内置"


def load_scripts():
    """加载脚本。

    目录结构两种都支持：
        scripts/软件/main.py
        scripts/分类/软件/main.py

    使用分类文件夹时，分类名就是文件夹名，脚本里的 CATEGORY 会被忽略；
    旧的平铺结构继续使用脚本里的 CATEGORY。
    """
    items, errors = [], []
    if not SCRIPTS_DIR.is_dir():
        return items, [f"未找到脚本目录: {SCRIPTS_DIR}"]

    if str(SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPTS_DIR))

    paths = list(SCRIPTS_DIR.glob("*/main.py")) + list(
        SCRIPTS_DIR.glob("*/*/main.py")
    )
    paths.sort(key=lambda path: path.relative_to(SCRIPTS_DIR).parts)

    for py in paths:
        relative = py.relative_to(SCRIPTS_DIR)
        folder_name = py.parent.name
        category_folder = relative.parts[0] if len(relative.parts) == 3 else None
        module_name = f"script_{folder_name}"
        try:
            spec = importlib.util.spec_from_file_location(module_name, str(py))
            if spec is None or spec.loader is None:
                raise ImportError("无法创建模块加载器")
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
        except Exception as exc:  # noqa: BLE001 - isolate each user-editable script
            errors.append(f"[{relative.parent}] 加载失败: {exc}")
            continue

        if not callable(getattr(mod, "fetch", None)):
            errors.append(f"[{relative.parent}] 未定义 fetch()")
            continue
        category = (
            category_folder
            if category_folder is not None
            else str(getattr(mod, "CATEGORY", "其他"))
        )
        items.append(
            {
                "name": folder_name,
                "module": mod,
                "icon": _script_icon(py.parent),
                "category": category,
                "source": scripts_source(),
            }
        )
    return items, errors

