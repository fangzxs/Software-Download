"""下载核心与任务调度。"""

from .downloader import (
    Cancelled,
    DownloadTask,
    RangeUnsupported,
    clean_task_files,
    download_file,
)
from .manager import MAX_ATTEMPTS, DownloadManager

__all__ = [
    "Cancelled",
    "DownloadManager",
    "DownloadTask",
    "MAX_ATTEMPTS",
    "RangeUnsupported",
    "clean_task_files",
    "download_file",
]
