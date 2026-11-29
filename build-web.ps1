$ErrorActionPreference = "Stop"
$env:PYTHONIOENCODING = "utf-8"

$root = $PSScriptRoot
Set-Location $root

$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) {
    throw "未找到 .venv\Scripts\python.exe，请先创建虚拟环境并安装依赖。"
}

& $python -c "import PyInstaller, webview" *> $null
if ($LASTEXITCODE -ne 0) {
    throw "未安装依赖，请先运行：.\.venv\Scripts\python.exe -m pip install -r requirements-web.txt pyinstaller"
}

$web = Join-Path $root "webapp\web"
$scripts = Join-Path $root "scripts"
$assets = Join-Path $root "assets"
$manifest = Join-Path $root "app.manifest"
$distDir = Join-Path $root "dist-web"
$releaseDir = Join-Path $root "release-web\软件下载器"
$releaseZip = Join-Path $root "release-web\软件下载器.zip"

foreach ($dir in @("build-web", $distDir)) {
    $path = Join-Path $root $dir
    if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path -Recurse -Force }
}

& $python tools\make_version_file.py (Join-Path $root "build-web\version_info.txt")
if ($LASTEXITCODE -ne 0) { throw "生成版本资源失败。" }
$versionFile = Join-Path $root "build-web\version_info.txt"

& $python -m PyInstaller `
    --noconfirm --clean --onefile --windowed `
    --name "软件下载器" `
    --manifest $manifest `
    --version-file $versionFile `
    --hidden-import platform `
    --hidden-import PIL.ImageFont `
    --hidden-import webview.platforms.edgechromium `
    --collect-submodules webview `
    --add-data "$web;webapp\web" `
    --add-data "$scripts;scripts" `
    --add-data "$assets;assets" `
    --distpath $distDir `
    --workpath (Join-Path $root "build-web") `
    --specpath (Join-Path $root "build-web") `
    (Join-Path $root "webapp\main.py")

if ($LASTEXITCODE -ne 0) { throw "PyInstaller 打包失败。" }

if (Test-Path -LiteralPath $releaseDir) { Remove-Item -LiteralPath $releaseDir -Recurse -Force }
New-Item -ItemType Directory -Path $releaseDir -Force | Out-Null
Copy-Item -LiteralPath (Join-Path $distDir "软件下载器.exe") -Destination $releaseDir -Force
Copy-Item -LiteralPath (Join-Path $root "docs\使用说明.txt") -Destination $releaseDir -Force

if (Test-Path -LiteralPath $releaseZip) { Remove-Item -LiteralPath $releaseZip -Force }
Compress-Archive -LiteralPath $releaseDir -DestinationPath $releaseZip -CompressionLevel Optimal

$exe = Get-Item (Join-Path $releaseDir "软件下载器.exe")
Write-Host ""
Write-Host ("打包完成：Web UI 版 {0:N2} MB" -f ($exe.Length / 1MB))
Write-Host "  $($exe.FullName)"
Write-Host "  $releaseZip"
