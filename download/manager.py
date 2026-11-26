"""下载任务调度器：并发执行、队列、暂停/继续、取消与进度采样。"""

import queue
import threading
import time

from .downloader import Cancelled, clean_task_files, download_file

MAX_ATTEMPTS = 3


class DownloadManager:
    def __init__(self, max_concurrent=2):
        self.max_concurrent = max(1, int(max_concurrent))
        self.tasks = {}
        self.events = queue.Queue()
        self._queue = []
        self._threads = {}
        self._cond = threading.Condition()
        self._stop = False
        self._paused = False
        self._dispatcher = threading.Thread(target=self._dispatch, daemon=True)
        self._dispatcher.start()

    # ---------- 对外接口 ----------

    def submit(self, task):
        """加入任务；同一 idx 正在运行时拒绝。"""
        with self._cond:
            old = self.tasks.get(task.idx)
            if old is not None and old.status in ("waiting", "running", "paused"):
                return False
            task.status = "waiting"
            task.speed = 0.0
            task.eta = 0
            task.error = ""
            task.retry_count = 0
            self.tasks[task.idx] = task
            self._queue.append(task)
            self._cond.notify()
        self.events.put(("queued", task.idx))
        return True

    def pause(self, idx):
        task = self.tasks.get(idx)
        if not task:
            return False
        with task.lock:
            if task.status != "running":
                return False
            task.pause_event.clear()
            task.status = "paused"
            task.speed = 0.0
            task.eta = 0
            task._sample_time = 0
        self.events.put(("paused", idx))
        with self._cond:
            self._cond.notify_all()
        return True

    def resume(self, idx):
        task = self.tasks.get(idx)
        if not task:
            return False
        with task.lock:
            if task.status != "paused":
                return False
            task.pause_event.set()
            task.status = "running"
            task._sample_time = 0
        self.events.put(("resumed", idx))
        with self._cond:
            self._cond.notify_all()
        return True

    def cancel(self, idx):
        task = self.tasks.get(idx)
        if not task:
            return False
        with task.lock:
            if task.status not in ("waiting", "running", "paused"):
                return False
            task.cancel_event.set()
            task.pause_event.set()
            task.status = "cancelled"
            task.speed = 0.0
            task.eta = 0
        self.events.put(("cancelled", idx))
        with self._cond:
            self._cond.notify_all()
        return True

    def pause_all(self):
        with self._cond:
            self._paused = True
            self._cond.notify_all()
        for idx in list(self.tasks):
            self.pause(idx)

    def resume_all(self):
        with self._cond:
            self._paused = False
            self._cond.notify_all()
        for idx in list(self.tasks):
            self.resume(idx)

    def cancel_all(self):
        with self._cond:
            self._paused = False
        for idx in list(self.tasks):
            self.cancel(idx)

    def set_max_concurrent(self, value):
        value = max(1, min(8, int(value)))
        with self._cond:
            self.max_concurrent = value
            self._cond.notify_all()

    def active_count(self):
        """Number of worker threads still present (including shutdown workers)."""
        with self._cond:
            return len(self._threads)

    def wait_for_idle(self, timeout=4.0):
        """Wait until all task workers have stopped; return whether they did."""
        deadline = time.monotonic() + max(0.0, timeout)
        with self._cond:
            while self._threads and time.monotonic() < deadline:
                self._cond.wait(timeout=min(0.1, deadline - time.monotonic()))
            return not self._threads

    def waiting_count(self):
        with self._cond:
            return len(self._queue)

    def is_idle(self):
        with self._cond:
            return not self._threads and not self._queue

    def shutdown(self, timeout=2.0):
        self.cancel_all()
        with self._cond:
            self._stop = True
            self._cond.notify_all()
        self._dispatcher.join(timeout)
        threads = []
        with self._cond:
            threads = list(self._threads.values())
        for thread in threads:
            thread.join(timeout=0.2)

    # ---------- 调度 ----------

    def _running_count(self):
        return sum(
            1
            for idx in self._threads
            if self.tasks.get(idx) is not None
            and self.tasks[idx].status == "running"
        )

    def _dispatch(self):
        while True:
            with self._cond:
                while not self._stop and (
                    self._paused
                    or not self._queue
                    or self._running_count() >= self.max_concurrent
                ):
                    self._cond.wait(timeout=0.5)
                if self._stop:
                    return
                task = self._queue.pop(0)
                if task.cancel_event.is_set():
                    task.status = "cancelled"
                    self.events.put(("cancelled", task.idx))
                    continue
                task.status = "running"
                task._sample_time = time.monotonic()
                task._sample_bytes = task.done_bytes
                thread = threading.Thread(
                    target=self._run, args=(task,), daemon=True
                )
                self._threads[task.idx] = thread
            self.events.put(("started", task.idx))
            thread.start()

    def _finish_cancelled(self, task):
        with task.lock:
            already = task.status == "cancelled"
            task.status = "cancelled"
        # 退出续传时保留 .part
        clean_task_files(task, keep_part=task.keep_files)
        task.speed = 0.0
        task.eta = 0
        if not already:
            self.events.put(("cancelled", task.idx))

    def _wait_retry(self, task, delay):
        deadline = time.monotonic() + delay
        while time.monotonic() < deadline:
            if task.cancel_event.is_set():
                return False
            time.sleep(0.1)
        return not task.cancel_event.is_set()

    def _run(self, task):
        module = task.info.get("_module")
        refresher = getattr(module, "refresh", None)

        def refresh_link():
            if not callable(refresher):
                return
            try:
                updated = refresher(dict(task.info))
                if isinstance(updated, dict):
                    task.info = {**task.info, **updated}
                    if updated.get("url"):
                        task.url = updated["url"]
                    if updated.get("filename"):
                        task.filename = updated["filename"]
            except Exception as e:
                self.events.put(("refresh_failed", task.idx, str(e)))

        def on_progress(done, total):
            task.done_bytes = done
            task.total_bytes = total
            now = time.monotonic()
            if task._sample_time <= 0:
                task._sample_time = now
                task._sample_bytes = done
                return
            elapsed = now - task._sample_time
            if elapsed < 0.25:
                return
            speed = max(0.0, (done - task._sample_bytes) / elapsed)
            # 简单平滑，避免数字乱跳
            task.speed = speed if task.speed <= 0 else task.speed * 0.35 + speed * 0.65
            remaining = max(0, total - done)
            task.eta = int(remaining / task.speed) if task.speed > 1 else 0
            task._sample_time = now
            task._sample_bytes = done

        attempt = 0
        try:
            while True:
                attempt += 1
                task.retry_count = max(0, attempt - 1)
                if task.cancel_event.is_set():
                    self._finish_cancelled(task)
                    return

                # 重试/暂停期间也保持在当前线程内等待，避免额外占用下载槽位
                while not task.pause_event.is_set():
                    if task.cancel_event.is_set():
                        self._finish_cancelled(task)
                        return
                    time.sleep(0.1)

                if task.cancel_event.is_set():
                    self._finish_cancelled(task)
                    return
                refresh_link()
                try:
                    path = download_file(task, on_progress)
                except Cancelled:
                    self._finish_cancelled(task)
                    return
                except Exception as e:
                    if task.cancel_event.is_set():
                        self._finish_cancelled(task)
                        return
                    task.error = str(e)
                    # 失败时保留 .part 与断点信息，重试可以续传
                    clean_task_files(task, keep_part=True)
                    task.speed = 0.0
                    task.eta = 0
                    task.retry_count = attempt
                    non_retryable = any(
                        marker in str(e)
                        for marker in ("磁盘空间不足", "拒绝访问", "Permission denied")
                    )
                    if attempt >= MAX_ATTEMPTS or non_retryable:
                        with task.lock:
                            task.status = "failed"
                        self.events.put(("failed", task.idx, str(e)))
                        return

                    # 保留已下载进度用于续传，只在重试时重置速度采样
                    task._sample_time = 0
                    task._sample_bytes = task.done_bytes
                    self.events.put(
                        ("retrying", task.idx, attempt, MAX_ATTEMPTS, str(e))
                    )
                    if not self._wait_retry(
                        task, min(4, 2 ** (attempt - 1))
                    ):
                        self._finish_cancelled(task)
                        return
                    continue

                with task.lock:
                    cancelled = task.cancel_event.is_set()
                    task.status = "cancelled" if cancelled else "done"
                if cancelled:
                    clean_task_files(task, keep_part=task.keep_files)
                    self.events.put(("cancelled", task.idx))
                else:
                    task.error = ""
                    task.result_path = path
                    task.done_bytes = task.total_bytes or task.done_bytes
                    task.speed = 0.0
                    task.eta = 0
                    self.events.put(("done", task.idx, path))
                return
        finally:
            with self._cond:
                self._threads.pop(task.idx, None)
                self._cond.notify_all()
                idle = not self._threads and not self._queue
            if idle:
                self.events.put(("idle",))
