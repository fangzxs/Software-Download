"""生成 PyInstaller 版本资源文件，让 exe 属性显示版本号。"""

from __future__ import annotations

import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from core.constants import APP_NAME, APP_VERSION  # noqa: E402


def version_tuple(version: str):
    parts = [int(p) for p in version.split(".") if p.isdigit()][:4]
    parts += [0] * (4 - len(parts))
    return tuple(parts)


def build_text(version: str) -> str:
    filevers = version_tuple(version)
    return f"""VSVersionInfo(
  ffi=FixedFileInfo(
    filevers={filevers},
    prodvers={filevers},
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable('080404B0', [
        StringStruct('CompanyName', 'Software Downloader'),
        StringStruct('FileDescription', '{APP_NAME}'),
        StringStruct('FileVersion', '{version}'),
        StringStruct('InternalName', 'SoftwareDownloader'),
        StringStruct('OriginalFilename', 'SoftwareDownloader.exe'),
        StringStruct('ProductName', '{APP_NAME}'),
        StringStruct('ProductVersion', '{version}')
      ])
    ]),
    VarFileInfo([VarStruct('Translation', [2052, 1200])])
  ]
)
"""


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else BASE / "build" / "version_info.txt"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(build_text(APP_VERSION), encoding="utf-8-sig")
    print(f"版本资源: {target} ({APP_VERSION})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
