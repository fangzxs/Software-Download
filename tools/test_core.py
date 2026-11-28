"""无网络的核心单元测试：设置、缓存、断点 sidecar、会话持久化。"""

from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from core import checkpoint, fetch_cache, proxy, session, settings_store  # noqa: E402


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def test_settings():
    root = Path(tempfile.mkdtemp(prefix="settings-test-"))
    path = root / "settings.json"
    defaults = settings_store.load(path)
    check(defaults["max_concurrent"] == 2, "default concurrency")
    check(defaults["auto_fetch"] is True, "default auto_fetch")

    settings_store.save(
        path,
        {
            "out_dir": str(root),
            "max_concurrent": 99,
            "notify_done": False,
            "open_after_done": True,
            "auto_fetch": False,
        },
    )
    loaded = settings_store.load(path)
    check(loaded["max_concurrent"] == 8, "concurrency clamped")
    check(loaded["notify_done"] is False, "notify_done persisted")
    check(loaded["open_after_done"] is True, "open_after_done persisted")

    path.write_text("{broken", encoding="utf-8")
    check(settings_store.load(path)["max_concurrent"] == 2, "corrupt settings fall back")

    temp_dir = Path(tempfile.gettempdir()) / "sd-gone-dir"
    check(
        settings_store.sanitize_out_dir(str(temp_dir)).endswith("SoftwareDownloader"),
        "missing temp dir falls back to default",
    )
    check(
        settings_store.sanitize_out_dir(str(root)) == str(root.resolve()),
        "normal dir kept",
    )


def test_fetch_cache():
    root = Path(tempfile.mkdtemp(prefix="cache-test-"))
    path = root / "cache.json"
    fetch_cache.save(path, {"Git": {"url": "https://x", "filename": "git.exe"}})
    items, saved_at = fetch_cache.load(path)
    check(items and saved_at > 0, "cache round-trip")

    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["saved_at"] = time.time() - fetch_cache.TTL_SECONDS - 1
    path.write_text(json.dumps(payload), encoding="utf-8")
    check(fetch_cache.load(path) == ({}, 0.0), "expired cache ignored")

    path.write_text('{"saved_at": "yesterday", "items": {}}', encoding="utf-8")
    check(fetch_cache.load(path) == ({}, 0.0), "bad timestamp ignored")

    path.write_text("{broken", encoding="utf-8")
    check(fetch_cache.load(path) == ({}, 0.0), "corrupt cache ignored")

    info = {"url": "https://x", "filename": "a.exe", "_module": object()}
    check("_module" not in fetch_cache.strip_internal(info), "internal field stripped")


def test_checkpoint():
    root = Path(tempfile.mkdtemp(prefix="checkpoint-test-"))
    tmp = root / "payload.bin.part"
    tmp.write_bytes(b"x" * 1024)
    url = "https://example.com/f"

    checkpoint.save(tmp, url, 4096, 1024)
    loaded = checkpoint.load(tmp, url, 4096)
    check(loaded.get("mode") == "stream" and loaded.get("done") == 1024, "stream sidecar")
    check(checkpoint.load(tmp, "https://other", 4096) == {}, "url mismatch rejected")
    check(checkpoint.load(tmp, url, 2048) == {}, "size mismatch rejected")

    record = {"part": str(tmp), "url": url, "total_bytes": 4096}
    check(checkpoint.valid(record), "valid stream record")
    record["url"] = "https://other"
    check(not checkpoint.valid(record), "invalid url record rejected")

    checkpoint.save(tmp, url, 4096, [[0, 1023], [1024, 2047]])
    ranges_record = {"part": str(tmp), "url": url, "total_bytes": 4096}
    check(checkpoint.valid(ranges_record), "valid ranges record")
    check(
        checkpoint.completed_ranges(
            {"done": [[0, 1023], [9999, 10000]]}, [(0, 1023), (1024, 2047)]
        )
        == {(0, 1023)},
        "only known segments kept",
    )

    checkpoint.save(tmp, url, 4096, [[0, 1023], ["bad"]])
    check(not checkpoint.valid(ranges_record), "malformed ranges rejected")

    checkpoint.reset(tmp, 4096)
    check(tmp.stat().st_size == 4096, "reset preallocates part")
    check(not checkpoint.meta_path(tmp).exists(), "reset removes sidecar")

    check(checkpoint.part_files(object()) == [], "task without part has no files")


def test_session():
    root = Path(tempfile.mkdtemp(prefix="session-test-"))
    path = root / "tasks.json"
    check(session.save(path, [{"name": "a"}], [{"name": "b"}]), "session save")
    active, completed = session.load(path)
    check(active == [{"name": "a"}] and completed == [{"name": "b"}], "session round-trip")

    path.write_text('{"active": {"bad": 1}, "completed": null}', encoding="utf-8")
    check(session.load(path) == ([], []), "malformed lists rejected")

    path.write_text("{broken", encoding="utf-8")
    check(session.load(path) == ([], []), "corrupt session rejected")

    missing = root / "nested" / "tasks.json"
    check(session.save(missing, [], []), "creates parent dirs")
    check(missing.is_file(), "state file written")


def test_proxy():
    check(proxy.parse_proxy_server("") == {}, "empty proxy")
    check(
        proxy.parse_proxy_server("127.0.0.1:7890")
        == {"http": "http://127.0.0.1:7890", "https": "http://127.0.0.1:7890"},
        "single proxy server",
    )
    check(
        proxy.parse_proxy_server("127.0.0.1")["http"] == "http://127.0.0.1:80",
        "default port added",
    )
    parsed = proxy.parse_proxy_server("http=10.0.0.1:8080;https=10.0.0.1:8443;ftp=x")
    check(parsed["http"] == "http://10.0.0.1:8080", "http entry")
    check(parsed["https"] == "http://10.0.0.1:8443", "https entry")
    check(parsed["ftp"] == "http://x:80", "ftp entry normalised")

    proxy.set_enabled(False)
    check(proxy.system_proxies(use_cache=False) == {}, "disabled proxy returns empty")
    proxy.set_enabled(True)


def main():
    for test in (test_settings, test_fetch_cache, test_checkpoint, test_session, test_proxy):
        test()
        print(f"ok  {test.__name__}")
    print("CORE TESTS OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
