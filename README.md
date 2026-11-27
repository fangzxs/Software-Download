# 官网软件下载器

Windows 桌面软件下载工具：内置 57 个官方下载脚本，按分类浏览、批量选择、
多线程下载，支持断点续传、低速重连与退出后恢复。

界面使用 Tkinter，下载核心与脚本均在本地运行，不上传任何数据。

## 功能

- **软件库**：分类折叠、搜索、全选/反选、图标、版本与本地状态
- **下载**：并发队列、暂停/继续/取消、失败自动重试、分段并发
- **续传**：`.part` + sidecar 断点，关闭程序后重启继续；默认每 3 秒落盘
- **已完成**：记录持久化，重启后可继续打开
- **获取链接**：并发获取、可取消、结果缓存 10 分钟、后台静默刷新
- **设置**：下载目录、并发数、启动自动获取、完成提示
- **运行日志**：界面查看并写入 `%LOCALAPPDATA%\SoftwareDownloader\app.log`

## 快速开始

```powershell
# 运行（需要 Python 3.10+ 和已安装依赖）
.\.venv\Scripts\python.exe app.py

# 打包为单文件 exe（输出到 release\）
.\build.ps1
```

依赖：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
```

## 目录结构

```text
app.py                 入口（单实例 + 启动）
ui/                    界面：主窗口、软件库、下载、设置、日志、图标、控件、主题
download/              下载核心：调度器 manager、下载器 downloader
core/                  基础设施：脚本加载、设置、缓存、断点、任务持久化、工具、常量
scripts/分类/软件/      每个软件一个 main.py + 任意图片图标
tools/                 校验与测试脚本
docs/                  使用说明、开发说明、截图
release/               打包产物（不入库）
```

打包出的 exe 在“属性 → 详细信息”里显示版本号（当前 1.1.0），版本号来自
`core/constants.py` 的 `APP_VERSION`。

## 校验与测试

一条命令跑完静态检查、核心单元测试、界面布局回归、续传回归和全部脚本取链：

```powershell
.\tools\check_all.ps1
```

单独运行：

```powershell
.\.venv\Scripts\python.exe tools\check_scripts.py   # 57 个脚本能否取链
.\.venv\Scripts\python.exe tools\test_resume.py     # 单流/分段续传回归
.\.venv\Scripts\python.exe tools\test_core.py       # 设置/缓存/断点/会话
.\.venv\Scripts\python.exe tools\test_layout.py     # 下载列表对齐与图标
.\.venv\Scripts\python.exe tools\self_test.py       # 打包后自检
```

## 自定义脚本

在 exe 同目录新建 `scripts` 文件夹即可覆盖内置脚本：

```text
scripts\通讯社交\QQ\main.py
scripts\通讯社交\QQ\icon.png
```

写法见 [scripts/README.md](scripts/README.md)。

## 运行数据

| 用途 | 位置 |
|---|---|
| 设置 | `%USERPROFILE%\.software_downloader_settings.json` |
| 下载历史 | `%USERPROFILE%\.software_downloader_history.json` |
| 获取缓存 | `%USERPROFILE%\.software_downloader_fetch.json` |
| 任务与断点 | `%USERPROFILE%\.software_downloader_tasks.json` |
| 默认下载目录 | `%USERPROFILE%\Downloads\SoftwareDownloader` |

更细的开发说明见 [docs/开发说明.md](docs/开发说明.md)，用户手册见
[docs/使用说明.txt](docs/使用说明.txt)。
