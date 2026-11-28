"""下载核心：任务状态、分段下载、断点续传、低速重连、取消与清理。"""

import os
import re
import shutil
import threading
import time
import logging
from concurrent.futures import FIRST_EXCEPTION, ThreadPoolExecutor, wait
from pathlib import Path
from urllib.parse import unquote
from urllib.request import ProxyHandler, Request, build_opener, urlopen

import requests

from core import checkpoint, proxy
from core.constants import UA
from core.utils import safe_name

logger = logging.getLogger(__name__)


class Cancelled(Exception):
    """用户取消了下载任务。"""


class RangeUnsupported(Exception):
    """服务器不支持 Range 分段下载。"""


class Stalled(RuntimeError):
    """连接还在但速度过低，交给调度器重试（会从断点继续）。"""


class _SpeedGuard:
    """连续一段时间速度过低就判定为卡死。"""

    def __init__(self, window=15.0, min_speed=8 * 1024, grace=8.0):
        # 允许脚本 / 测试覆盖阈值
        self.window = window
        self.min_speed = min_speed
        self.grace = grace
        self.started = time.monotonic()
        self._mark = self.started
        self._bytes = 0

    @classmethod
    def for_task(cls, task):
        info = task.info or {}
        try:
            window = float(info.get("stall_window", 15.0))
        except (TypeError, ValueError):
            window = 15.0
        try:
            min_speed = float(info.get("stall_min_speed", 8 * 1024))
        except (TypeError, ValueError):
            min_speed = 8 * 1024
        try:
            grace = float(info.get("stall_grace", 8.0))
        except (TypeError, ValueError):
            grace = 8.0
        return cls(window=max(1.0, window), min_speed=max(0.0, min_speed), grace=max(0.0, grace))

    def feed(self, count):
        self._bytes += count
        now = time.monotonic()
        elapsed = now - self._mark
        if elapsed < self.window:
            return
        if now - self.started < self.grace:
            self._mark = now
            self._bytes = 0
            return
        speed = self._bytes / elapsed
        self._mark = now
        self._bytes = 0
        if speed < self.min_speed:
            raise Stalled(
                f"下载速度过低（{speed / 1024:.0f}KB/s），正在重试"
            )


class DownloadTask:
    def __init__(self, idx, info, out_dir):
        self.idx = idx
        self.info = info
        self.out_dir = Path(out_dir)
        self.url = info["url"]
        self.name = info.get("name", "")
        self.filename = info.get("filename", self.name)
        self.dest: Path | None = None
        self.tmp: Path | None = None
        # 是否由本次下载真正生成/覆盖了成品文件；取消清理时只删这种文件，
        # 避免误删用户原本就已存在、本次尚未写入的目标文件。
        self.created_dest = False
        # 本次是否用到了已有的 .part（用于日志提示）
        self.resumed = False
        # 退出程序时置 True：取消但保留 .part，下次启动继续
        self.keep_files = False

        # 状态: waiting / running / paused / done / failed / cancelled
        self.status = "waiting"
        self.done_bytes = 0
        self.total_bytes = 0
        self.speed = 0.0
        self.eta = 0
        self.error = ""
        self.result_path: Path | None = None
        self._sample_time = 0.0
        self._sample_bytes = 0

        self.pause_event = threading.Event()
        self.pause_event.set()
        self.cancel_event = threading.Event()
        # 保护 status / cancel_event 的“取消 or 完成”竞争，避免取消瞬间又标记成功
        self.lock = threading.Lock()
        # 分段并发数（1 表示逐段顺序下载）与进度回调锁
        try:
            workers = int(info.get("segment_workers", 4))
        except (TypeError, ValueError):
            workers = 4
        self.workers = max(1, min(8, workers))
        self._progress_lock = threading.Lock()


def clean_task_files(task: DownloadTask, keep_part: bool = False):
    """清理临时文件。

    keep_part=True 时保留 .part 与断点信息，供失败后继续下载；
    取消或成功后调用默认参数彻底清理。
    """
    if not keep_part:
        for path in checkpoint.part_files(task):
            try:
                if path.exists():
                    path.unlink()
            except OSError as exc:
                # Keep cleanup best-effort, but preserve diagnostics in app logs.
                logger.warning("无法清理临时文件 %s: %s", path, exc)
    if task.dest and task.created_dest:
        try:
            if task.dest.exists():
                task.dest.unlink()
        except OSError:
            pass


def _drop_part(task: DownloadTask):
    """成功后只清理 .part 与断点信息，成品文件保留。"""
    for path in checkpoint.part_files(task):
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass


def _check_cancel(task: DownloadTask):
    if task.cancel_event.is_set():
        raise Cancelled("用户已取消下载")


def _wait_if_paused(task: DownloadTask):
    """暂停时等待；等待过程中也能立即响应取消，避免暂停后被取消卡死。"""
    while not task.pause_event.is_set():
        _check_cancel(task)
        task.pause_event.wait(0.1)
    _check_cancel(task)


def _apply_response_headers(task: DownloadTask, headers):
    cd = headers.get("Content-Disposition", "")
    m = re.search(r'filename\*?=(?:UTF-8\'\'|")?([^";]+)', cd, re.IGNORECASE)
    if m:
        task.filename = unquote(m.group(1).strip('"'))
    try:
        task.total_bytes = int(headers.get("Content-Length") or 0)
    except (TypeError, ValueError):
        task.total_bytes = 0


def _prepare_paths(task: DownloadTask):
    # Restored tasks already carry the exact destination and .part paths.
    # Preserve them; recomputing here would silently restart into another file.
    if task.dest is None:
        task.dest = task.out_dir / safe_name(task.filename)
    if task.tmp is None:
        task.tmp = task.dest.with_suffix(task.dest.suffix + ".part")
    return task.dest, task.tmp


def _ensure_disk_space(task: DownloadTask):
    if not task.total_bytes:
        return
    try:
        free = shutil.disk_usage(task.out_dir).free
    except OSError:
        return
    if free < task.total_bytes + 32 * 1024 * 1024:
        raise RuntimeError(
            f"磁盘空间不足：需要 {task.total_bytes / 1024 / 1024:.0f}MB，"
            f"剩余 {free / 1024 / 1024:.0f}MB"
        )


def _verify_final_size(task: DownloadTask, dest: Path):
    if task.total_bytes <= 0 or not dest.exists():
        return
    actual = dest.stat().st_size
    if actual != task.total_bytes:
        raise RuntimeError(
            f"文件大小校验失败：期望 {task.total_bytes} 字节，实际 {actual} 字节"
        )


def _request_headers(task: DownloadTask):
    """默认 UA + 脚本可选提供的额外请求头（如 B 站需要的 Referer）。"""
    headers = {"User-Agent": UA}
    extra = task.info.get("headers")
    if isinstance(extra, dict):
        for key, value in extra.items():
            if isinstance(key, str) and isinstance(value, str):
                headers[key] = value
    return headers


def _content_range_start(value):
    match = re.search(r"bytes\s+(\d+)-(\d+)/(\d+)", value or "", re.IGNORECASE)
    return int(match.group(1)) if match else -1


def _content_range_total(value):
    match = re.search(r"bytes\s+\d+-\d+/(\d+)", value or "", re.IGNORECASE)
    return int(match.group(1)) if match else 0


# ---------- 单连接下载 / 续传 ----------


def _download_with_requests(task: DownloadTask, progress_cb):
    dest, tmp = _prepare_paths(task)
    offset = 0

    # 只有 sidecar 证明这是同一个 URL、同一个总大小的 stream 断点时才续传。
    if tmp.exists() and tmp.stat().st_size > 0:
        headers = _request_headers(task)
        headers["Range"] = "bytes=0-0"
        with requests.get(
            task.url,
            headers=headers,
            stream=True,
            timeout=(10, 60),
            proxies=proxy.system_proxies() or None,
        ) as probe:
            if probe.status_code == 206:
                total = _content_range_total(probe.headers.get("Content-Range"))
                meta = checkpoint.load(task.tmp, task.url, total)
                try:
                    saved = int(meta.get("done") or 0)
                except (TypeError, ValueError):
                    saved = 0
                actual_size = tmp.stat().st_size
                if (
                    total > 0
                    and meta.get("mode") == "stream"
                    and 0 < saved <= actual_size
                    and saved < total
                ):
                    offset = saved
                    task.total_bytes = total
                    task.resumed = True

    headers = _request_headers(task)
    if offset:
        headers["Range"] = f"bytes={offset}-"

    guard = _SpeedGuard.for_task(task)
    with requests.get(
        task.url,
        headers=headers,
        stream=True,
        timeout=(10, 60),
        proxies=proxy.system_proxies() or None,
    ) as response:
        response.raise_for_status()
        if offset and response.status_code != 206:
            # Server ignored Range. Restart from byte zero with this response.
            offset = 0
            task.resumed = False
        elif offset:
            range_start = _content_range_start(response.headers.get("Content-Range"))
            if range_start != offset:
                raise RuntimeError(
                    f"续传范围不匹配：请求 {offset}，服务器返回 {range_start}"
                )

        _apply_response_headers(task, response.headers)
        if offset:
            response_total = _content_range_total(response.headers.get("Content-Range"))
            if response_total:
                task.total_bytes = response_total
        _ensure_disk_space(task)
        _check_cancel(task)

        mode = "ab" if offset else "wb"
        task.done_bytes = offset
        if offset:
            progress_cb(offset, task.total_bytes)

        last_save = offset
        last_save_at = time.monotonic()
        try:
            with open(tmp, mode) as handle:
                for chunk in response.iter_content(chunk_size=256 * 1024):
                    _wait_if_paused(task)
                    if not chunk:
                        continue
                    handle.write(chunk)
                    task.done_bytes += len(chunk)
                    progress_cb(task.done_bytes, task.total_bytes)
                    guard.feed(len(chunk))
                    # 每 2 MiB 或每 2 秒落一次断点：强制结束进程最多丢约 2 秒进度
                    now = time.monotonic()
                    if (
                        task.done_bytes - last_save >= 2 * 1024 * 1024
                        or now - last_save_at >= 2.0
                    ):
                        handle.flush()
                        checkpoint.save(
                            task.tmp, task.url, task.total_bytes, task.done_bytes
                        )
                        last_save = task.done_bytes
                        last_save_at = now
                handle.flush()
                os.fsync(handle.fileno())
        finally:
            if task.done_bytes > last_save:
                checkpoint.save(task.tmp, task.url, task.total_bytes, task.done_bytes)

    _check_cancel(task)
    os.replace(tmp, dest)
    task.created_dest = True
    try:
        _verify_final_size(task, dest)
    except Exception:
        clean_task_files(task)
        raise
    task.done_bytes = task.total_bytes or task.done_bytes
    progress_cb(task.done_bytes, task.total_bytes or task.done_bytes)
    _drop_part(task)
    return dest


def _urlopen_with_proxy():
    """urllib 回退路径也要走系统代理。"""
    proxies = proxy.system_proxies()
    if not proxies:
        return urlopen
    handler = ProxyHandler({scheme: url for scheme, url in proxies.items()})
    return build_opener(handler).open


def _download_with_urllib(task: DownloadTask, progress_cb):
    req = Request(task.url, headers=_request_headers(task))
    guard = _SpeedGuard.for_task(task)
    opener = _urlopen_with_proxy()
    with opener(req, timeout=60) as r:
        _apply_response_headers(task, r.headers)
        _ensure_disk_space(task)
        _check_cancel(task)
        dest, tmp = _prepare_paths(task)

        chunk_size = 256 * 1024
        with open(tmp, "wb") as f:
            while True:
                _wait_if_paused(task)
                chunk = r.read(chunk_size)
                if not chunk:
                    break
                f.write(chunk)
                task.done_bytes += len(chunk)
                progress_cb(task.done_bytes, task.total_bytes)
                guard.feed(len(chunk))

        _check_cancel(task)
        os.replace(tmp, dest)
        task.created_dest = True
        try:
            _verify_final_size(task, dest)
        except Exception:
            clean_task_files(task)
            raise
        task.done_bytes = task.total_bytes or task.done_bytes
        progress_cb(task.done_bytes, task.total_bytes or task.done_bytes)
        _drop_part(task)
        return dest


# ---------- 分段下载 / 续传 ----------


def _download_with_ranges(task: DownloadTask, progress_cb):
    """按 Range 分段下载，支持多连接并发和断点续传。

    某些 CDN（如 QQ）连续传输时每 10MB 会停顿约 0.7 秒；改成
    每段单独请求后既不会出现这种停顿，进度也会稳定增长。
    """
    range_size = task.info.get("range_size")
    if not isinstance(range_size, int) or range_size <= 0:
        raise RangeUnsupported()
    range_size = min(max(range_size, 1024 * 1024), 64 * 1024 * 1024)

    # 先用 1 字节的 Range 请求确认服务器支持分段，并取得总大小
    headers = _request_headers(task)
    headers["Range"] = "bytes=0-0"
    try:
        with requests.get(
            task.url,
            headers=headers,
            stream=True,
            timeout=(10, 60),
            proxies=proxy.system_proxies() or None,
        ) as r:
            if r.status_code != 206:
                raise RangeUnsupported()
            total = _content_range_total(r.headers.get("Content-Range"))
            if total <= 0:
                raise RangeUnsupported()
            _apply_response_headers(task, r.headers)
            task.total_bytes = total
    except requests.RequestException as exc:
        raise RuntimeError(f"探测分段下载失败：{exc}") from exc

    _ensure_disk_space(task)
    _check_cancel(task)
    dest, tmp = _prepare_paths(task)

    segments = [
        (start, min(start + range_size, total) - 1)
        for start in range(0, total, range_size)
    ]

    meta = checkpoint.load(task.tmp, task.url, total)
    completed = set()
    if meta and meta.get("mode") == "ranges" and tmp.exists():
        completed = checkpoint.completed_ranges(meta, segments)
    if completed:
        task.resumed = True
        # Map the current worker/segment layout to the saved sidecar. The .part
        # is sparse-preallocated, so stat().st_size is NOT resume progress.
        checkpoint.save(task.tmp, task.url, total, sorted(completed))
    else:
        completed = set()
        checkpoint.reset(task.tmp, total)
    # On resume, discard segment markers for any incompatible layout so those
    # byte ranges are downloaded again rather than trusted accidentally.

    task.done_bytes = sum(end - start + 1 for start, end in completed)
    progress_cb(task.done_bytes, total)

    pending = [seg for seg in segments if seg not in completed]
    guard = _SpeedGuard.for_task(task)
    meta_lock = threading.Lock()

    def mark_done(start, end):
        with meta_lock:
            completed.add((start, end))
            checkpoint.save(task.tmp, task.url, total, sorted(completed))

    def download_segment(start, end):
        """下载一个分段；每段使用独立连接和独立文件句柄。"""
        expected = end - start + 1
        with open(tmp, "r+b") as handle:
            handle.seek(start)
            headers = _request_headers(task)
            headers["Range"] = f"bytes={start}-{end}"
            with requests.get(
                task.url,
                headers=headers,
                stream=True,
                timeout=(10, 60),
                proxies=proxy.system_proxies() or None,
            ) as resp:
                if resp.status_code != 206:
                    raise RuntimeError(f"分段下载失败：HTTP {resp.status_code}")
                expected_range = f"bytes {start}-{end}/"
                content_range = resp.headers.get("Content-Range", "")
                if not content_range.startswith(expected_range):
                    raise RuntimeError(
                        f"分段范围不匹配：请求 {start}-{end}，"
                        f"服务器返回 {content_range or '无 Content-Range'}"
                    )
                got = 0
                for chunk in resp.iter_content(chunk_size=256 * 1024):
                    _wait_if_paused(task)
                    _check_cancel(task)
                    if not chunk:
                        continue
                    if got + len(chunk) > expected:
                        chunk = chunk[: expected - got]
                    handle.write(chunk)
                    got += len(chunk)
                    with task._progress_lock:
                        task.done_bytes += len(chunk)
                        progress_cb(task.done_bytes, task.total_bytes)
                    guard.feed(len(chunk))
                    if got >= expected:
                        break
        if got != expected:
            raise RuntimeError(
                f"分段下载不完整：{start}-{end}，仅收到 {got} 字节"
            )
        mark_done(start, end)

    if task.workers <= 1 or len(pending) <= 1:
        for start, end in pending:
            _wait_if_paused(task)
            _check_cancel(task)
            download_segment(start, end)
    else:
        with ThreadPoolExecutor(max_workers=task.workers) as pool:
            futures = [
                pool.submit(download_segment, start, end)
                for start, end in pending
            ]
            done, _ = wait(futures, return_when=FIRST_EXCEPTION)
            for future in done:
                future.result()
            if task.cancel_event.is_set():
                raise Cancelled("用户已取消下载")

    _check_cancel(task)
    os.replace(tmp, dest)
    task.created_dest = True
    try:
        _verify_final_size(task, dest)
    except Exception:
        clean_task_files(task)
        raise
    task.done_bytes = task.total_bytes
    progress_cb(task.done_bytes, task.total_bytes)
    _drop_part(task)
    return dest


def download_file(task: DownloadTask, progress_cb):
    task.out_dir.mkdir(parents=True, exist_ok=True)
    try:
        _check_cancel(task)
        if task.info.get("range_size"):
            try:
                return _download_with_ranges(task, progress_cb)
            except RangeUnsupported:
                # 服务器不支持 Range 时退回普通单连接下载
                pass
        try:
            return _download_with_requests(task, progress_cb)
        except Cancelled:
            # 取消必须直接向上抛，绝不能进入 urllib 回退重新下载
            raise
        except Stalled:
            # 低速重连保留断点，交给调度器重试
            raise
        except requests.RequestException:
            # requests 在开始写数据前失败才回退；半途失败不从头重下
            if task.done_bytes:
                raise
        except OSError:
            # 本地磁盘/权限错误与网络无关，不能靠回退掩盖
            raise

        # 回退到 urllib 前清理 requests 这次留下的空/半截临时文件与计数
        for path in checkpoint.part_files(task):
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
        task.dest = None
        task.tmp = None
        task.done_bytes = 0
        task.total_bytes = 0
        task.created_dest = False
        _check_cancel(task)
        return _download_with_urllib(task, progress_cb)
    except Cancelled:
        # 退出续传时保留断点，普通取消则彻底清理
        clean_task_files(task, keep_part=task.keep_files)
        raise
