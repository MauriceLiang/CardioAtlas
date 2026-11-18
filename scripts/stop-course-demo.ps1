Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
Push-Location $repoRoot
try {
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { throw '未找到 Docker CLI。请安装并启动 Docker Desktop。' }
    docker compose version | Out-Null
    if ($LASTEXITCODE -ne 0) { throw '未找到 Docker Compose 插件。' }
    docker compose stop
    if ($LASTEXITCODE -ne 0) { throw 'Docker Compose 停止失败。' }
    Write-Host '课程演示服务已停止；Neo4j 数据卷和索引已保留。'
} finally {
    Pop-Location
}
