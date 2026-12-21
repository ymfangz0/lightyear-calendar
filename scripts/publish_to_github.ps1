<#
.SYNOPSIS
    将「光年日历」项目发布或更新到 GitHub（创建仓库 + 提交 + 推送）。

.DESCRIPTION
    你在提示时输入自己的 GitHub 个人访问令牌（PAT），脚本完成：
      1. 校验 PAT 并读取账号信息（自动配置为无隐私邮箱）
      2. 若仓库不存在则创建（公开），已存在则跳过
      3. 在项目根目录初始化 git（若尚未初始化）
      4. 设置提交身份、暂存全部文件、创建发布提交（提交信息自动读取版本号）
      5. 推送到 main 分支
      6. 推送后立即把 remote URL 还原为不含令牌的地址

    安全说明：
      - PAT 通过 -AsSecureString 读取，不回显、不写入任何文件
      - PAT 仅临时出现在推送用的 remote URL 中，finally 块保证清除
      - .gitignore 已排除 .venv / build / dist / dist_installer / __pycache__ / *.db

.PARAMETER Owner
    GitHub 用户名，默认 ymfangz0。

.PARAMETER Repo
    仓库名，默认 lightyear-calendar。

.PARAMETER Private
    加此开关则创建私有仓库；默认公开。

.EXAMPLE
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts\publish_to_github.ps1

.EXAMPLE
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts\publish_to_github.ps1 -Owner myname -Repo my-calendar -Private
#>

param(
    [string]$Owner = "ymfangz0",
    [string]$Repo  = "lightyear-calendar",
    [switch]$Private
)

$ErrorActionPreference = "Stop"
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}

# 定位项目根目录（脚本位于 scripts/ 下）
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
Write-Host "项目目录：$root" -ForegroundColor Cyan

# ---------- 1. 读取 PAT（安全输入，不回显） ----------
$secure = Read-Host "请输入 GitHub 个人访问令牌（PAT，需 repo 权限；输入内容不会显示）" -AsSecureString
$bstr = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
$token = [System.Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)
[System.Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
if ([string]::IsNullOrWhiteSpace($token)) {
    Write-Error "令牌为空，已中止。"; exit 1
}

$headers = @{
    Authorization              = "Bearer $token"
    Accept                     = "application/vnd.github+json"
    "X-GitHub-Api-Version"     = "2022-11-28"
    "User-Agent"               = "lightyear-calendar-publish"
}

# ---------- 2. 校验令牌并读取账号信息 ----------
try {
    $user = Invoke-RestMethod -Uri "https://api.github.com/user" -Headers $headers -Method Get
    $login = $user.login
    Write-Host "已认证账号：$login ($($user.name))" -ForegroundColor Green
} catch {
    Write-Error "令牌校验失败：$($_.Exception.Message)。请确认 PAT 有效且包含 repo 权限。"; exit 1
}
if ($Owner -eq "ymfangz0" -and $login -ne "ymfangz0") {
    Write-Host "检测到当前账号为 $login，使用账号自身作为 Owner。" -ForegroundColor Yellow
    $Owner = $login
}

# ---------- 3. 创建仓库（不存在时） ----------
try {
    Invoke-RestMethod -Uri "https://api.github.com/repos/$Owner/$Repo" -Headers $headers -Method Get | Out-Null
    Write-Host "仓库已存在：$Owner/$Repo（跳过创建）" -ForegroundColor Green
} catch {
    $status = 0
    if ($_.Exception.Response) { $status = [int]$_.Exception.Response.StatusCode }
    if ($status -eq 404) {
        $payload = @{
            name        = $Repo
            description = "光年日历 — 基于 PySide6 的 Windows 桌面日历，支持农历/黄历/天气/记事/待办/标记，纯本地离线数据"
            private     = [bool]$Private
            auto_init   = $false
        } | ConvertTo-Json -Compress
        try {
            Invoke-RestMethod -Uri "https://api.github.com/user/repos" -Headers $headers -Method Post -Body $payload | Out-Null
            Write-Host "仓库已创建：https://github.com/$Owner/$Repo" -ForegroundColor Green
        } catch {
            Write-Error "创建仓库失败：$($_.Exception.Message)。请确认 PAT 具备 repo（或 fine-grained 的 Administration:write + Contents:write）权限。"; exit 1
        }
    } else {
        Write-Error "检查仓库失败（HTTP $status）：$($_.Exception.Message)"; exit 1
    }
}

# ---------- 4. 初始化 git 与提交身份 ----------
if (-not (Test-Path ".git")) {
    git init -b main | Out-Null
    if ($LASTEXITCODE -ne 0) { Write-Error "git init 失败"; exit 1 }
    Write-Host "已初始化 git 仓库（main 分支）"
} else {
    Write-Host "检测到已有 git 仓库，将提交到当前分支"
}

$gitName  = if ($user.name) { $user.name } else { $login }
$gitEmail = "$($user.id)+$login@users.noreply.github.com"
git config user.name  $gitName
git config user.email $gitEmail
Write-Host "提交身份：$gitName <$gitEmail>"

# ---------- 5. 暂存、提交、推送（finally 清除令牌 URL） ----------
$branch = (git rev-parse --abbrev-ref HEAD).Trim()
$authRemote = "https://$login`:$token@github.com/$Owner/$Repo.git"
$plainRemote = "https://github.com/$Owner/$Repo.git"
$pushOk = $false

try {
    git remote remove origin 2>$null
    git remote add origin $authRemote

    git add -A
    if ($LASTEXITCODE -ne 0) { throw "git add 失败" }

    $staged = git diff --cached --name-only
    if ($staged) {
        $version = "1.7.6"
        $initFile = Join-Path $root "app\__init__.py"
        if (Test-Path $initFile) {
            $line = Get-Content $initFile -Encoding UTF8 |
                Where-Object { $_ -match '__version__\s*=\s*"([^"]+)"' } |
                Select-Object -First 1
            if ($line -and $Matches[1]) { $version = $Matches[1] }
        }
        $commitMessage = "发布：光年日历 $version 源码与文档"
        git commit -m $commitMessage | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "git commit 失败" }
        Write-Host "已创建发布提交：$commitMessage"
    } else {
        Write-Host "没有待提交的变更（可能已提交过）" -ForegroundColor Yellow
    }

    Write-Host "正在推送到 origin/$branch ..."
    git push -u origin $branch
    if ($LASTEXITCODE -ne 0) { throw "git push 失败" }
    $pushOk = $true
} catch {
    Write-Error "发布失败：$($_.Exception.Message)"
} finally {
    # 无论成功失败，都把 remote URL 还原为不含令牌的地址
    git remote set-url origin $plainRemote 2>$null
    $token = $null
}

if ($pushOk) {
    Write-Host ""
    Write-Host "========== 发布完成 ==========" -ForegroundColor Green
    Write-Host "仓库链接：https://github.com/$Owner/$Repo" -ForegroundColor Cyan
    Write-Host "绿色版与安装包仍保留在本地 dist_installer\，未上传（仓库只含源码与文档）。" -ForegroundColor Yellow
} else {
    exit 1
}
