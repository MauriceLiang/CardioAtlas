Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
Push-Location $repoRoot
try {
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { throw '未找到 Docker CLI。请安装并启动 Docker Desktop（含 Compose）。' }
    docker compose version | Out-Null
    if ($LASTEXITCODE -ne 0) { throw '未找到 Docker Compose 插件。请升级 Docker Desktop。' }
    docker info | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Docker 服务当前不可用。请启动 Docker Desktop 后重试。' }

    $envPath = Join-Path $repoRoot '.env'
    $createdEnv = -not (Test-Path $envPath)
    if ($createdEnv) {
        Copy-Item (Join-Path $repoRoot '.env.example') $envPath
        $randomBytes = New-Object byte[] 24
        $random = [System.Security.Cryptography.RandomNumberGenerator]::Create()
        try { $random.GetBytes($randomBytes) } finally { $random.Dispose() }
        $password = [BitConverter]::ToString($randomBytes).Replace('-', '').ToLowerInvariant()
        $envText = [System.IO.File]::ReadAllText($envPath)
        $envText = [regex]::Replace($envText, '(?m)^NEO4J_PASSWORD=replace-this-with-a-strong-local-password$', "NEO4J_PASSWORD=$password")
        $envText = [regex]::Replace($envText, '(?m)^CARDIOATLAS_DEMO_MODE=false$', 'CARDIOATLAS_DEMO_MODE=true')
        [System.IO.File]::WriteAllText($envPath, $envText, [System.Text.UTF8Encoding]::new($false))
    }

    $envLines = [System.Collections.Generic.List[string]]::new()
    $envLines.AddRange([string[]][System.IO.File]::ReadAllLines($envPath))
    if (-not ($envLines | Where-Object { $_ -match '^CARDIOATLAS_DEMO_MODE=' })) { $envLines.Add('CARDIOATLAS_DEMO_MODE=true') }
    if (-not ($envLines | Where-Object { $_ -match '^LLM_ENABLED=' })) { $envLines.Add('LLM_ENABLED=false') }
    if (-not $createdEnv) { [System.IO.File]::WriteAllLines($envPath, $envLines, [System.Text.UTF8Encoding]::new($false)) }
    $mode = (($envLines | Where-Object { $_ -match '^CARDIOATLAS_DEMO_MODE=' } | Select-Object -Last 1) -split '=', 2)[1]
    $neoPasswordLine = $envLines | Where-Object { $_ -match '^NEO4J_PASSWORD=' } | Select-Object -Last 1
    $neoPassword = if ($neoPasswordLine) { ($neoPasswordLine -split '=', 2)[1] } else { '' }
    if ($mode -ne 'true') { throw '现有 .env 将 CARDIOATLAS_DEMO_MODE 设为非 true；为保留现有配置，未自动覆盖。请将该值改为 true 后重试。' }
    if ([string]::IsNullOrWhiteSpace($neoPassword) -or $neoPassword -eq 'replace-this-with-a-strong-local-password') { throw '现有 .env 的 NEO4J_PASSWORD 为空或仍为示例值。请设置本地密码后重试。' }

    $composeIds = @(docker compose ps -q)
    foreach ($port in @(8080, 8001, 7474, 7687)) {
        $listeners = @(Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue)
        foreach ($listener in $listeners) {
            $publishedIds = @(docker ps --filter "publish=$port" --format '{{.ID}}')
            $ours = @($publishedIds | Where-Object { $composeIds -contains $_ })
            if ($ours.Count -eq 0) {
                $process = Get-Process -Id $listener.OwningProcess -ErrorAction SilentlyContinue
                $name = if ($process) { $process.ProcessName } else { 'unknown' }
                throw "端口 $port 已被占用（PID $($listener.OwningProcess)，进程 $name）。请确认并释放后重试；脚本不会结束未知进程。"
            }
        }
    }

    docker compose config --quiet
    if ($LASTEXITCODE -ne 0) { throw 'docker compose config 校验失败。' }
    docker compose up --build --detach --wait
    if ($LASTEXITCODE -ne 0) { throw 'Docker Compose 服务启动失败。' }
    docker compose exec --no-TTY backend uv run --locked python -m scripts.migrate
    if ($LASTEXITCODE -ne 0) { throw '数据库迁移失败。' }
    docker compose exec --no-TTY backend uv run --locked python -m scripts.seed_graph
    if ($LASTEXITCODE -ne 0) { throw 'Neo4j 种子导入失败。' }
    docker compose exec --no-TTY backend uv run --locked python -m scripts.validate_course_content
    if ($LASTEXITCODE -ne 0) { throw '课程内容校验失败。' }
    docker compose exec --no-TTY backend uv run --locked python -m scripts.build_course_index
    if ($LASTEXITCODE -ne 0) { throw '课程 FTS5 索引构建失败。' }

    $ready = $false
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        try {
            $health = Invoke-RestMethod 'http://127.0.0.1:8001/api/v1/health' -TimeoutSec 5
            if ($health.data.services.content -eq 'course_demo' -and $health.data.services.graph -eq 'ok' -and $health.data.services.retrieval -eq 'ready') { $ready = $true; break }
        } catch { Start-Sleep -Seconds 2 }
        Start-Sleep -Seconds 2
    }
    if (-not $ready) { throw 'API 健康检查未通过。' }
    Invoke-WebRequest 'http://127.0.0.1:8080/' -UseBasicParsing | Out-Null
    Write-Host '课程演示已启动：http://127.0.0.1:8080/'
    Write-Host 'API 健康检查：http://127.0.0.1:8001/api/v1/health'
    Write-Host '停止服务：./scripts/stop-course-demo.ps1'
} finally {
    Pop-Location
}
