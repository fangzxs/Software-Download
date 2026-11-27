"""打包后自检：能否取链接并真实下载一个小文件。"""

import json
import sys
import tempfile
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

import ui  # noqa: E402


def main():
    tmp = Path(tempfile.mkdtemp(prefix="selftest-"))
    out = tmp / "out"
    out.mkdir()

    settings = {"out_dir": str(out), "auto_fetch": False}
    try:
        current = json.loads(
            Path.home()
            .joinpath(".software_downloader_settings.json")
            .read_text(encoding="utf-8")
        )
        if isinstance(current, dict):
            settings.update(current)
    except (OSError, ValueError):
        pass
    settings["out_dir"] = str(out)
    settings["auto_fetch"] = False
    settings_path = tmp / "settings.json"
    settings_path.write_text(json.dumps(settings, ensure_ascii=False), encoding="utf-8")

    orig = ui.App._load_settings
    ui.App._load_settings = lambda self: dict(orig(self), out_dir=str(out), auto_fetch=False)
    ui.App.tasks_file = tmp / "tasks.json"

    app = ui.App()
    # 隔离真实设置，避免测试把临时目录写进用户配置
    app.settings_file = settings_path
    app.update_idletasks()
    app.update()
    app.fetch_cache_file = tmp / "cache.json"
    print("items:", len(app.items))

    idx = next(i for i, item in enumerate(app.items) if item["name"] == "Steam")
    app.fetch_one(idx)
    end = time.time() + 40
    while time.time() < end and idx not in app.results:
        app.update()
        time.sleep(0.05)
    print("fetch:", idx in app.results, app.results.get(idx, {}).get("url", "")[:60])
    if idx not in app.results:
        print("FETCH FAILED")
        return 1

    app.pages["software"].select_ids({idx})
    app.start_download()
    task = None
    end = time.time() + 120
    while time.time() < end:
        app.update()
        task = app.manager.tasks.get(idx)
        if task and task.status in ("done", "failed", "cancelled"):
            break
        time.sleep(0.05)
    print("task:", None if task is None else (task.status, task.error, task.done_bytes))
    files = [(p.name, p.stat().st_size) for p in out.iterdir()]
    print("files:", files)
    ok = task is not None and task.status == "done" and files
    print("SELFTEST", "OK" if ok else "FAIL")
    app._alive = False
    app.destroy()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
