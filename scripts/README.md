# 脚本编写说明

每个软件一个目录，目录名就是软件名：

```text
scripts/
├─ _net.py              # 公共请求工具（脚本共用，不是软件）
├─ 通讯社交/
│  ├─ QQ/
│  │  ├─ main.py
│  │  └─ icon.png
│  └─ 微信/
└─ 音乐视频/
   └─ 网易云音乐/
```

- 第一层目录 = 分类名
- 第二层目录 = 软件名
- 目录里放 `main.py`，图标放任意 `png / ico / jpg / webp`，按扩展名识别

## 最小脚本

```python
import sys
from pathlib import Path

for _base in Path(__file__).resolve().parents:
    if (_base / "_net.py").is_file():
        sys.path.insert(0, str(_base))
        break

from _net import get

NAME = "示例软件"
URL = "https://example.com/setup.exe"


def fetch():
    with get(URL, stream=True) as r:
        r.raise_for_status()
    return {
        "name": NAME,
        "version": "latest",
        "url": URL,
        "filename": "setup.exe",
    }
```

`fetch()` 必须返回 `name / version / url / filename`，其中 `url` 必须是 http(s)。

## 可选字段

| 字段 | 作用 |
|---|---|
| `headers` | 下载时需要额外携带的请求头，如 B 站需要 `Referer` |
| `range_size` | 启用分段下载，值为每段字节数（如 `8 * 1024 * 1024`） |
| `segment_workers` | 分段并发连接数，`1~8`，默认 4 |
| `unsigned_url` | 保留未签名地址，供 `refresh()` 重新签名 |

## 可选函数

```python
def refresh(info):
    """下载前刷新链接。返回新的 info，_version_changed 会用于日志。"""
    fresh = fetch()
    fresh["_version_changed"] = fresh.get("version") != info.get("version")
    return fresh
```

带签名或带时效的接口（飞书、QQ、Bandizip）必须实现 `refresh()`，下载前会重新取一次。

## 直接运行

```powershell
.\.venv\Scripts\python.exe scripts\办公协作\飞书\main.py
```

脚本开头的 `for _base in ...` 就是为这个准备的：直接运行时也能找到 `scripts/_net.py`。

## 校验

```powershell
.\.venv\Scripts\python.exe tools\check_scripts.py
.\.venv\Scripts\python.exe tools\check_scripts.py --filter 飞书
```

会并发跑一遍所有 `fetch()`，输出每个脚本的版本、文件名和耗时，失败时返回非 0。

## _net.py 常用函数

| 函数 | 说明 |
|---|---|
| `get(url, **kw)` | 带 UA 和 3 次重试的 GET |
| `get_text(url)` | 取文本 |
| `resolve(url)` | 跟随重定向，返回最终地址 |
| `resolve_meta(url)` | 返回 `(最终地址, 响应头)` |
| `filename_of(url)` | 从地址取文件名 |
| `pick(text, patterns)` | 正则取第一个分组 |
| `version_from(text, patterns)` | 取版本号，自动去掉尾部点号 |
| `github_asset(repo, include, exclude)` | 从 GitHub Releases 取资产地址 |
