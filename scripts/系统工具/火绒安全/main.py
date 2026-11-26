import sys
from pathlib import Path

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import filename_of, resolve, version_from

NAME = "火绒安全"
INDEX = "https://www.huorong.cn/product/downloadHr60.php?pro=hr60"


def fetch():
    final = resolve(INDEX)
    filename = filename_of(final)
    if not filename.lower().endswith(".exe"):
        raise RuntimeError("火绒下载入口没有返回安装包")
    return {
        "name": NAME,
        "version": version_from(filename, [r"sysdiag-all-x64-([\d.]+)-"]),
        "url": final,
        "filename": filename,
    }


if __name__ == "__main__":
    print(fetch())
