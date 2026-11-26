"""官网软件下载器入口。"""

import ctypes
import sys

from ui import App

_MUTEX = None


def _activate_existing():
    global _MUTEX
    if sys.platform != "win32":
        return False
    kernel32 = ctypes.windll.kernel32
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    _MUTEX = kernel32.CreateMutexW(
        None, False, "Local\\SoftwareDownloader_SingleInstance"
    )
    if kernel32.GetLastError() != 183:
        return False
    user32 = ctypes.windll.user32
    user32.FindWindowW.restype = ctypes.c_void_p
    hwnd = user32.FindWindowW(None, "官网软件下载器")
    if hwnd:
        user32.ShowWindow(hwnd, 9)
        user32.SetForegroundWindow(hwnd)
    return True


def main():
    if _activate_existing():
        return
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
