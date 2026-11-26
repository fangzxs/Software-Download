"""批量校验 scripts 下的脚本：能否加载、能否获取链接。

用法：
    .\.venv\Scripts\python.exe tools\check_scripts.py
    .\.venv\Scripts\python.exe tools\check_scripts.py --jobs 8
    .\.venv\Scripts\python.exe tools\check_scripts.py --filter 飞书
"""

import argparse
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from core.script_loader import load_scripts  # noqa: E402


REQUIRED = ("name", "version", "url", "filename")


def check(item):
    started = time.perf_counter()
    try:
        info = item["module"].fetch()
        missing = [key for key in REQUIRED if not str(info.get(key) or "").strip()]
        if missing:
            return item, None, f"缺少字段: {', '.join(missing)}", time.perf_counter() - started
        if not str(info["url"]).startswith(("http://", "https://")):
            return item, info, "下载地址不是 http(s)", time.perf_counter() - started
        return item, info, "", time.perf_counter() - started
    except Exception as exc:  # noqa: BLE001
        return item, None, f"{type(exc).__name__}: {exc}", time.perf_counter() - started


def main():
    parser = argparse.ArgumentParser(description="校验所有下载脚本")
    parser.add_argument("--jobs", type=int, default=6, help="并发数，默认 6")
    parser.add_argument("--filter", default="", help="只检查名称或分类包含该关键字的脚本")
    args = parser.parse_args()

    items, errors = load_scripts()
    if args.filter:
        keyword = args.filter.lower()
        items = [
            item
            for item in items
            if keyword in item["name"].lower() or keyword in item["category"].lower()
        ]

    print(f"共 {len(items)} 个脚本，并发 {args.jobs}")
    if errors:
        for message in errors:
            print(f"  加载警告: {message}")

    results = []
    with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        for row in pool.map(check, items):
            results.append(row)

    failed = 0
    print()
    for item, info, error, cost in sorted(results, key=lambda r: (r[0]["category"], r[0]["name"])):
        if error:
            failed += 1
            print(f"  [失败] {item['category']}/{item['name']}  {error}")
            continue
        print(
            f"  [正常] {item['category']}/{item['name']:<14} "
            f"{str(info.get('version'))[:16]:<16} {str(info.get('filename'))[:46]:<46} {cost:.1f}s"
        )

    total = len(results)
    print()
    print(f"结果：{total - failed}/{total} 正常，{failed} 失败")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
