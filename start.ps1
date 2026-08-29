[CmdletBinding()]
param(
    [switch]$SkipInstall
)

$ErrorActionPreference = 'Stop'
$projectRoot = $PSScriptRoot
$backendRoot = Join-Path $projectRoot 'backend'
$frontendRoot = Join-Path $projectRoot 'frontend'
$envFile = Join-Path $projectRoot '.env'
$logRoot = Join-Path $projectRoot 'logs'
$backendLog = Join-Path $logRoot 'backend.log'
$backendErrorLog = Join-Path $logRoot 'backend-error.log'
$frontendLog = Join-Path $logRoot 'frontend.log'
$frontendErrorLog = Join-Path $logRoot 'frontend-error.log'
$backendProcess = $null
$frontendProcess = $null

function Write-Step {
    param([string]$Message)
    Write-Host "[ActMind] $Message" -ForegroundColor Cyan
}

function Resolve-CommandPath {
    param([string]$Name)
    $command = Get-Command $Name -ErrorAction SilentlyContinue
    if ($null -eq $command) {
        return $null
    }
    return $command.Source
}

function Stop-ActMindProcess {
    param($Process, [string]$Name)
    if ($null -ne $Process -and -not $Process.HasExited) {
        Write-Step "正在关闭$Name..."
        Stop-Process -Id $Process.Id -Force -ErrorAction SilentlyContinue
        $Process.WaitForExit(5000) | Out-Null
    }
}

try {
    Write-Host ''
    Write-Host '========================================' -ForegroundColor DarkGreen
    Write-Host '       ActMind 智能客服一键启动' -ForegroundColor Green
    Write-Host '========================================' -ForegroundColor DarkGreen
    Write-Host ''

    if (-not (Test-Path -LiteralPath $envFile)) {
        throw "未找到 $envFile。请先复制 .env.example 为 .env 并填写API Key。"
    }

    New-Item -ItemType Directory -Path $logRoot -Force | Out-Null

    $uvPath = Resolve-CommandPath 'uv'
    if ($null -eq $uvPath) {
        throw '未找到uv。请先安装uv并重新打开终端。'
    }

    $pnpmPath = Resolve-CommandPath 'pnpm'
    if ($null -eq $pnpmPath) {
        throw '未找到pnpm。请先安装pnpm并重新打开终端。'
    }

    $nodePath = Resolve-CommandPath 'node'
    if ($null -eq $nodePath) {
        $nodeCandidates = @(
            (Join-Path $env:ProgramFiles 'nodejs\node.exe'),
            (Join-Path $env:LOCALAPPDATA 'Programs\nodejs\node.exe'),
            (Join-Path (Split-Path $pnpmPath -Parent) '..\..\node\bin\node.exe')
        )
        $nodePath = $nodeCandidates |
            Where-Object { Test-Path -LiteralPath $_ } |
            ForEach-Object { (Resolve-Path -LiteralPath $_).Path } |
            Select-Object -First 1
    }
    if ($null -eq $nodePath) {
        throw '未找到Node.js。请确认node --version可以在新PowerShell中执行。'
    }

    $backendPython = Join-Path $backendRoot '.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $backendPython)) {
        if ($SkipInstall) {
            throw '后端虚拟环境不存在，且指定了-SkipInstall。'
        }
        Write-Step '首次运行：正在创建Python环境并同步后端依赖...'
        & $uvPath sync --project $backendRoot
        if ($LASTEXITCODE -ne 0) {
            throw '后端依赖同步失败。'
        }
    }

    $frontendModules = Join-Path $frontendRoot 'node_modules'
    if (-not (Test-Path -LiteralPath $frontendModules)) {
        if ($SkipInstall) {
            throw '前端依赖不存在，且指定了-SkipInstall。'
        }
        Write-Step '首次运行：正在安装前端依赖...'
        & $pnpmPath --dir $frontendRoot install
        if ($LASTEXITCODE -ne 0) {
            throw '前端依赖安装失败。'
        }
    }

    $viteEntry = Join-Path $frontendRoot 'node_modules\vite\bin\vite.js'
    if (-not (Test-Path -LiteralPath $viteEntry)) {
        throw '未找到Vite入口，请在frontend目录重新执行pnpm install。'
    }

    Write-Step '正在启动FastAPI后端...'
    $backendProcess = Start-Process `
        -FilePath $backendPython `
        -ArgumentList @('-m', 'uvicorn', 'actmind.main:app', '--host', '127.0.0.1', '--port', '8000') `
        -WorkingDirectory $backendRoot `
        -WindowStyle Hidden `
        -RedirectStandardOutput $backendLog `
        -RedirectStandardError $backendErrorLog `
        -PassThru

    Write-Step '正在启动React前端...'
    $frontendProcess = Start-Process `
        -FilePath $nodePath `
        -ArgumentList @($viteEntry, '--host', '127.0.0.1', '--port', '5173') `
        -WorkingDirectory $frontendRoot `
        -WindowStyle Hidden `
        -RedirectStandardOutput $frontendLog `
        -RedirectStandardError $frontendErrorLog `
        -PassThru

    Start-Sleep -Seconds 2

    if ($backendProcess.HasExited) {
        throw "后端启动失败，请查看 $backendErrorLog"
    }
    if ($frontendProcess.HasExited) {
        throw "前端启动失败，请查看 $frontendErrorLog"
    }

    Write-Host ''
    Write-Host 'ActMind启动成功' -ForegroundColor Green
    Write-Host '前端页面：  http://127.0.0.1:5173' -ForegroundColor White
    Write-Host 'API文档：   http://127.0.0.1:8000/docs' -ForegroundColor White
    Write-Host '健康检查：  http://127.0.0.1:8000/api/v1/health' -ForegroundColor White
    Write-Host "日志目录：  $logRoot" -ForegroundColor DarkGray
    Write-Host ''
    Write-Host '按 Ctrl+C 同时关闭前后端。' -ForegroundColor Yellow

    while (-not $backendProcess.HasExited -and -not $frontendProcess.HasExited) {
        Start-Sleep -Seconds 1
    }

    if ($backendProcess.HasExited) {
        throw "后端进程已退出，请查看 $backendErrorLog"
    }
    if ($frontendProcess.HasExited) {
        throw "前端进程已退出，请查看 $frontendErrorLog"
    }
}
catch {
    Write-Host ''
    Write-Host "启动失败：$($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
finally {
    Stop-ActMindProcess $frontendProcess '前端'
    Stop-ActMindProcess $backendProcess '后端'
}
