"""Offline regression test for stream/range resume and app task restoration."""

from __future__ import annotations

import http.server
import json
import os
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from core.session import active_record, has_valid_part, load, save  # noqa: E402
from download.downloader import Cancelled, DownloadTask, download_file, _verify_final_size  # noqa: E402


class PayloadHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    payload = b""
    ranges = []
    wrong_range_start = None
    truncate_to = None

    def log_message(self, *_args):
        pass

    def do_GET(self):
        range_value = self.headers.get("Range")
        type(self).ranges.append(range_value or "FULL")
        if range_value:
            start_text, end_text = range_value.removeprefix("bytes=").split("-", 1)
            start = int(start_text)
            end = int(end_text) if end_text else len(self.payload) - 1
            body = self.payload[start : end + 1]
            if type(self).truncate_to is not None:
                body = body[: type(self).truncate_to]
            self.send_response(206)
            response_start = (
                type(self).wrong_range_start
                if type(self).wrong_range_start is not None
                else start
            )
            self.send_header(
                "Content-Range",
                f"bytes {response_start}-{end}/{len(self.payload)}",
            )
        else:
            body = self.payload
            self.send_response(200)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            for offset in range(0, len(body), 32 * 1024):
                self.wfile.write(body[offset : offset + 32 * 1024])
                self.wfile.flush()
                time.sleep(0.004)
        except OSError:
            # The test intentionally interrupts requests to model process close.
            return


def make_partial(url: str, out: Path, range_size: int = 0):
    info = {
        "name": "Resume Test",
        "version": "1.0",
        "filename": f"resume-{range_size}.bin",
        "url": url,
        "segment_workers": 2,
        "stall_window": 60,
    }
    if range_size:
        info["range_size"] = range_size
    task = DownloadTask(0, info, out)

    def interrupt():
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline and task.done_bytes < 2 * 1024 * 1024:
            time.sleep(0.01)
        task.keep_files = True
        task.cancel_event.set()
        task.pause_event.set()

    stopper = threading.Thread(target=interrupt, daemon=True)
    stopper.start()
    try:
        download_file(task, lambda _done, _total: None)
    except Cancelled:
        pass
    stopper.join(timeout=2)
    if not task.tmp or not has_valid_part(active_record(task)):
        raise AssertionError("partial file/sidecar was not persisted")
    return task


def resume(task, state_path: Path, expected: bytes):
    record = active_record(task)
    if not save(state_path, [record], []):
        raise AssertionError("session state write failed")
    active, completed = load(state_path)
    if completed or len(active) != 1 or not has_valid_part(active[0]):
        raise AssertionError("session load did not preserve the active part")
    if not active[0].get("item_name") or not isinstance(active[0].get("idx"), int):
        raise AssertionError("saved record lost its script folder name/index")

    restored = DownloadTask(task.idx, task.info, task.out_dir)
    restored.tmp = Path(active[0]["part"])
    restored.dest = Path(active[0]["dest"])
    restored.done_bytes = int(active[0]["done_bytes"])
    restored.total_bytes = int(active[0]["total_bytes"])
    restored.pause_event.set()
    restored.status = "running"

    before = len(PayloadHandler.ranges)
    path = download_file(restored, lambda _done, _total: None)
    continuation = PayloadHandler.ranges[before:]
    if not any(value.startswith("bytes=") and value != "bytes=0-0" for value in continuation):
        raise AssertionError(f"no resume Range request observed: {continuation}")
    if path.read_bytes() != expected:
        raise AssertionError("resumed file contents do not match source")
    return continuation


def main():
    PayloadHandler.payload = os.urandom(5 * 1024 * 1024)
    PayloadHandler.ranges = []
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), PayloadHandler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    root = Path(tempfile.mkdtemp(prefix="resume-test-"))
    out = root / "out"
    out.mkdir()
    state_path = root / "tasks.json"
    url = f"http://127.0.0.1:{server.server_address[1]}/payload.bin"
    try:
        for range_size in (0, 1024 * 1024):
            PayloadHandler.wrong_range_start = None
            PayloadHandler.truncate_to = None
            task = make_partial(url, out, range_size)
            continuation = resume(task, state_path, PayloadHandler.payload)
            print(f"mode={'ranges' if range_size else 'stream'} resumed via {continuation}")

        # A malformed future-dated cache or non-list task data must be ignored.
        active, completed = load(state_path)
        state_path.write_text(
            json.dumps({"active": {"bad": True}, "completed": None}),
            encoding="utf-8",
        )
        if load(state_path) != ([], []):
            raise AssertionError("malformed task state was not rejected")

        # A malformed sidecar must never make stale bytes look like a valid part.
        task = DownloadTask(
            2,
            {
                "name": "Resume Test",
                "filename": "invalid-sidecar.bin",
                "url": url,
                "stall_window": 60,
            },
            out,
        )
        task.tmp = out / "invalid-sidecar.bin.part"
        task.tmp.write_bytes(b"stale" * 512)
        task.tmp.with_name(task.tmp.name + ".json").write_text(
            "{bad json", encoding="utf-8"
        )
        malformed_record = active_record(task)
        if has_valid_part(malformed_record):
            raise AssertionError("malformed sidecar was accepted")

        # Server advertises a wrong offset: downloader must reject instead of
        # appending bytes to the wrong location.
        task.total_bytes = len(PayloadHandler.payload)
        task.tmp.with_name(task.tmp.name + ".json").write_text(
            json.dumps(
                {
                    "url": url,
                    "total": task.total_bytes,
                    "done": task.tmp.stat().st_size,
                    "mode": "stream",
                }
            ),
            encoding="utf-8",
        )
        PayloadHandler.wrong_range_start = 0
        try:
            download_file(task, lambda _done, _total: None)
        except RuntimeError as exc:
            if "范围不匹配" not in str(exc):
                raise
        else:
            raise AssertionError("mismatched Content-Range was accepted")
        finally:
            PayloadHandler.wrong_range_start = None

        # Final-size failure must not leave a misleading installer in the
        # destination directory, and must not delete a pre-existing file.
        existing = out / "pre-existing.bin"
        existing.write_bytes(b"keep-me")
        invalid_task = DownloadTask(
            3,
            {
                "name": "Resume Test",
                "filename": existing.name,
                "url": url,
            },
            out,
        )
        invalid_task.dest = existing
        invalid_task.total_bytes = len(PayloadHandler.payload)
        invalid_task.created_dest = False
        existing.write_bytes(b"keep-me")
        try:
            _verify_final_size(invalid_task, existing)
        except RuntimeError:
            pass
        else:
            raise AssertionError("mismatched final size was not detected")
        if existing.read_bytes() != b"keep-me":
            raise AssertionError("size validation must not remove pre-existing files")

        existing.write_bytes(b"bad-generated-file")
        invalid_task.created_dest = True
        invalid_task.total_bytes = len(PayloadHandler.payload) + 1
        try:
            _verify_final_size(invalid_task, existing)
        except RuntimeError:
            from download.downloader import clean_task_files

            clean_task_files(invalid_task)
        else:
            raise AssertionError("invalid generated file was not detected")
        if existing.exists():
            raise AssertionError("invalid generated file was not cleaned")

        print("RESUME AND STATE TESTS OK")
        return 0
    finally:
        server.shutdown()
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
