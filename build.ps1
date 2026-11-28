$ErrorActionPreference = "Stop"
$env:PYTHONIOENCODING = "utf-8"

$root = $PSScriptRoot
Set-Location $root

$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) {
    throw "未找到 .venv\Scripts\python.exe，请先创建虚拟环境并安装依赖。"
}

& $python -c "import PyInstaller" *> $null
if ($LASTEXITCODE -ne 0) {
    throw "未安装 PyInstaller，请先运行：.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt"
}

$srcScripts = Join-Path $root "scripts"
$srcAssets = Join-Path $root "assets"
$manifest = Join-Path $root "app.manifest"
$releaseDir = Join-Path $root "release\软件下载器"
$releaseZip = Join-Path $root "release\软件下载器.zip"

foreach ($dir in @("build", "dist")) {
    $path = Join-Path $root $dir
    if (Test-Path -LiteralPath $path) {
        Remove-Item -LiteralPath $path -Recurse -Force
    }
}

& $python tools\make_version_file.py (Join-Path $root "build\version_info.txt")
if ($LASTEXITCODE -ne 0) {
    throw "生成版本资源失败。"
}
$versionFile = Join-Path $root "build\version_info.txt"

& $python -m PyInstaller `
    --noconfirm --clean --onefile --windowed `
    --name "软件下载器" `
    --manifest $manifest `
    --version-file $versionFile `
    --hidden-import platform `
    --hidden-import PIL.ImageFont `
    --add-data "$srcScripts;scripts" `
    --add-data "$srcAssets;assets" `
    --distpath (Join-Path $root "dist") `
    --workpath (Join-Path $root "build") `
    --specpath (Join-Path $root "build") `
    (Join-Path $root "app.py")

if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller 打包失败。"
}

if (Test-Path -LiteralPath $releaseDir) {
    Remove-Item -LiteralPath $releaseDir -Recurse -Force
}
New-Item -ItemType Directory -Path $releaseDir -Force | Out-Null

Copy-Item -LiteralPath (Join-Path $root "dist\软件下载器.exe") -Destination $releaseDir -Force
Copy-Item -LiteralPath (Join-Path $root "docs\使用说明.txt") -Destination $releaseDir -Force

if (Test-Path -LiteralPath $releaseZip) {
    Remove-Item -LiteralPath $releaseZip -Force
}
Compress-Archive -LiteralPath $releaseDir -DestinationPath $releaseZip -CompressionLevel Optimal

Write-Host ""
Write-Host "打包完成："
Write-Host "  $releaseDir\软件下载器.exe"
Write-Host "  $releaseZip"
