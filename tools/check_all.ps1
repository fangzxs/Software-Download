# 一键校验：语法 + 静态检查 + 续传回归 + 全部脚本取链
$ErrorActionPreference = "Stop"
$root = $PSScriptRoot | Split-Path -Parent
Set-Location $root

$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) {
    throw "未找到 .venv\Scripts\python.exe，请先创建虚拟环境。"
}

$failed = @()

Write-Host "== 1/4 语法编译" -ForegroundColor Cyan
& $python -m py_compile app.py
if ($LASTEXITCODE -ne 0) { $failed += "py_compile" }

$files = Get-ChildItem -LiteralPath "ui", "download", "core", "tools" -Recurse -File -Filter "*.py" |
    ForEach-Object { $_.FullName }
& $python -m py_compile @files
if ($LASTEXITCODE -ne 0) { $failed += "py_compile(modules)" }

Write-Host "== 2/4 pyflakes" -ForegroundColor Cyan
& $python -m pyflakes app.py ui download core tools scripts
if ($LASTEXITCODE -ne 0) { $failed += "pyflakes" }

Write-Host "== 3/4 续传回归" -ForegroundColor Cyan
& $python tools\test_resume.py
if ($LASTEXITCODE -ne 0) { $failed += "test_resume" }

Write-Host "== 4/4 脚本取链" -ForegroundColor Cyan
& $python tools\check_scripts.py --jobs 12
if ($LASTEXITCODE -ne 0) { $failed += "check_scripts" }

if ($failed.Count -gt 0) {
    Write-Host ""
    Write-Host ("失败项: " + ($failed -join ", ")) -ForegroundColor Red
    exit 1
}
Write-Host ""
Write-Host "全部检查通过" -ForegroundColor Green
exit 0
