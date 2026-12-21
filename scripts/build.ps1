# 打包脚本：生成 exe + 安装包（需先执行一次 pip install -r requirements.txt pyinstaller）
# 用法（在 desktop_calendar 目录下）：powershell -ExecutionPolicy Bypass -File scripts\build.ps1

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { throw "未找到虚拟环境：$py" }

Write-Host "[1/4] 生成图标..." -ForegroundColor Cyan
& $py "scripts\make_ico.py"

Write-Host "[2/4] PyInstaller 打包..." -ForegroundColor Cyan
# 关键：--onedir + --noconfirm 在输出目录已存在时不会刷新内嵌的 PYZ 字节码，
# 会导致旧代码被打进新安装包。构建前彻底删除旧产物，强制全新生成。
foreach ($stale in @("dist\光年日历", "build\光年日历", "光年日历.spec")) {
    if (Test-Path $stale) { Remove-Item -Recurse -Force $stale }
}
$pycache = Join-Path $env:LOCALAPPDATA "pyinstaller"
if (Test-Path $pycache) { Remove-Item -Recurse -Force $pycache }
& $py -m PyInstaller --noconfirm --clean --windowed --onedir `
    --name "光年日历" `
    --icon "build\app.ico" `
    --exclude-module tkinter `
    --exclude-module unittest `
    --exclude-module pydoc `
    --collect-submodules lunar_python `
    --add-data "resources\monthly;monthly" `
    "main.py"

if (-not (Test-Path "dist\光年日历\光年日历.exe")) { throw "打包失败：未生成 exe" }
Write-Host "      exe: dist\光年日历\光年日历.exe" -ForegroundColor Green

Write-Host "[3/4] 查找 Inno Setup 编译器..." -ForegroundColor Cyan
$iscc = @(
    "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    "C:\Program Files\Inno Setup 6\ISCC.exe",
    (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe")
) | Where-Object { Test-Path $_ } | Select-Object -First 1

if (-not $iscc) {
    Write-Host "      未安装 Inno Setup，跳过安装包生成。可执行：winget install -e --id JRSoftware.InnoSetup" -ForegroundColor Yellow
    exit 0
}

Write-Host "[4/4] 编译安装包..." -ForegroundColor Cyan
& $iscc "installer\setup.iss"
Write-Host "完成：dist_installer" -ForegroundColor Green
