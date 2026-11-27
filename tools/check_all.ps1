# 一键校验：语法 + 静态检查 + 核心单元测试 + 界面布局 + 续传回归 + 全部脚本取链
$ErrorActionPreference = "Stop"
$root = $PSScriptRoot | Split-Path -Parent
Set-Location $root

$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) {
    throw "未找到 .venv\Scripts\python.exe，请先创建虚拟环境。"
}

$failed = @()

function Invoke-Step {
    param([string]$Name, [scriptblock]$Action)
    Write-Host "== $Name" -ForegroundColor Cyan
    & $Action
    if ($LASTEXITCODE -ne 0) { $script:failed += $Name }
}

Invoke-Step "1/6 语法编译" {
    & $python -m py_compile app.py
}

$files = Get-ChildItem -LiteralPath "ui", "download", "core", "tools" -Recurse -File -Filter "*.py" |
    ForEach-Object { $_.FullName }
Invoke-Step "1b/6 模块编译" {
    & $python -m py_compile @files
}

Invoke-Step "2/6 pyflakes" {
    & $python -m pyflakes app.py ui download core tools scripts
}

Invoke-Step "3/6 核心单元测试" {
    & $python tools\test_core.py
}

Invoke-Step "4/6 界面布局回归" {
    & $python tools\test_layout.py
}

Invoke-Step "5/6 续传回归" {
    & $python tools\test_resume.py
}

Invoke-Step "6/6 脚本取链" {
    & $python tools\check_scripts.py --jobs 12
}

if ($failed.Count -gt 0) {
    Write-Host ""
    Write-Host ("失败项: " + ($failed -join ", ")) -ForegroundColor Red
    exit 1
}
Write-Host ""
Write-Host "全部检查通过" -ForegroundColor Green
exit 0
