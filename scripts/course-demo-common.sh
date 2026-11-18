#!/usr/bin/env bash
set -euo pipefail

COURSE_DEMO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

course_demo_require_docker() {
  if ! command -v docker >/dev/null 2>&1; then
    echo "Docker CLI 未安装。请安装并启动 Docker Desktop（含 Compose），然后重试。" >&2
    return 1
  fi
  if ! docker compose version >/dev/null 2>&1; then
    echo "未找到 Docker Compose 插件。请升级 Docker Desktop 后重试。" >&2
    return 1
  fi
  if ! docker info >/dev/null 2>&1; then
    echo "Docker 服务当前不可用。请启动 Docker Desktop 后重试。" >&2
    return 1
  fi
}

course_demo_prepare_env() {
  cd "$COURSE_DEMO_ROOT"
  local created_env=false
  if [[ ! -f .env ]]; then
    if ! command -v openssl >/dev/null 2>&1; then
      echo "缺少 openssl，无法安全生成 Neo4j 密码。请安装 openssl 后重试。" >&2
      return 1
    fi
    cp .env.example .env
    created_env=true
    local password
    password="$(openssl rand -hex 24)"
    sed -i.bak "s/^NEO4J_PASSWORD=replace-this-with-a-strong-local-password$/NEO4J_PASSWORD=${password}/" .env
    sed -i.bak 's/^CARDIOATLAS_DEMO_MODE=false$/CARDIOATLAS_DEMO_MODE=true/' .env
    rm -f .env.bak
    chmod 600 .env
  fi

  if ! grep -qE '^CARDIOATLAS_DEMO_MODE=' .env; then
    printf '\nCARDIOATLAS_DEMO_MODE=true\n' >> .env
  fi
  if ! grep -qE '^LLM_ENABLED=' .env; then
    printf 'LLM_ENABLED=false\n' >> .env
  fi
  local mode password_value
  mode="$(grep -E '^CARDIOATLAS_DEMO_MODE=' .env | tail -n 1 | cut -d= -f2- | tr -d '\r' | tr '[:upper:]' '[:lower:]' || true)"
  password_value="$(grep -E '^NEO4J_PASSWORD=' .env | tail -n 1 | cut -d= -f2- | tr -d '\r' || true)"
  if [[ "$mode" != "true" ]]; then
    if [[ "$created_env" == true ]]; then
      echo "生成的 .env 未能设置课程模式。" >&2
    else
      echo "现有 .env 将 CARDIOATLAS_DEMO_MODE 设为非 true。为避免覆盖已有配置，未修改文件；请将该值改为 true 后重试。" >&2
    fi
    return 1
  fi
  if [[ -z "$password_value" || "$password_value" == "replace-this-with-a-strong-local-password" ]]; then
    echo "现有 .env 的 NEO4J_PASSWORD 为空或仍为示例值。请设置本地密码后重试。" >&2
    return 1
  fi
}

course_demo_check_ports() {
  cd "$COURSE_DEMO_ROOT"
  local compose_ids port pid owner_ids owner_id owned process_name
  compose_ids="$(docker compose ps -q 2>/dev/null | tr '\n' ' ')"
  for port in 8080 8001 7474 7687; do
    if ! command -v lsof >/dev/null 2>&1; then
      if command -v nc >/dev/null 2>&1 && nc -z 127.0.0.1 "$port" >/dev/null 2>&1; then
        echo "端口 $port 已被占用；请确认并释放后重试（脚本不会结束其他进程）。" >&2
        return 1
      fi
      continue
    fi
    pid="$(lsof -nP -iTCP:"$port" -sTCP:LISTEN -t 2>/dev/null | head -n 1 || true)"
    [[ -z "$pid" ]] && continue
    owner_ids="$(docker ps --filter "publish=$port" --format '{{.ID}}' 2>/dev/null || true)"
    owned=false
    for owner_id in $owner_ids; do
      if [[ -n "$compose_ids" && "$compose_ids" == *"$owner_id"* ]]; then
        owned=true
        break
      fi
    done
    if [[ "$owned" == true ]]; then
      continue
    fi
    process_name="$(ps -p "$pid" -o comm= 2>/dev/null | xargs || true)"
    echo "端口 $port 已被占用（PID $pid${process_name:+，进程 $process_name}）。请确认并释放后重试；脚本不会结束未知进程。" >&2
    return 1
  done
}

course_demo_health_check() {
  cd "$COURSE_DEMO_ROOT"
  local api_json attempt
  for attempt in $(seq 1 30); do
    api_json="$(curl --fail --silent --show-error http://127.0.0.1:8001/api/v1/health 2>/dev/null || true)"
    if [[ "$api_json" == *'"course_demo"'* && "$api_json" == *'"graph":"ok"'* && "$api_json" == *'"retrieval":"ready"'* ]]; then
      break
    fi
    sleep 2
  done
  if [[ "$api_json" != *'"course_demo"'* || "$api_json" != *'"graph":"ok"'* || "$api_json" != *'"retrieval":"ready"'* ]]; then
    echo "API 健康检查未通过：$api_json" >&2
    return 1
  fi
  curl --fail --silent --show-error --output /dev/null http://127.0.0.1:8080/
  echo "API 健康：通过（课程模式、Neo4j、课程 FTS5 均就绪）"
  echo "Web 首页：通过"
}
