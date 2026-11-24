#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="$PROJECT_ROOT/.env"
BACKEND_PID=""
FRONTEND_PID=""

fail() {
  echo "启动失败：$*" >&2
  exit 1
}

env_has_key() {
  grep -qE "^[[:space:]]*$1=" "$ENV_FILE"
}

port_is_open() {
  nc -z 127.0.0.1 "$1" >/dev/null 2>&1
}

cleanup() {
  trap - EXIT INT TERM
  if [[ -n "$FRONTEND_PID" ]]; then
    kill "$FRONTEND_PID" 2>/dev/null || true
  fi
  if [[ -n "$BACKEND_PID" ]]; then
    kill "$BACKEND_PID" 2>/dev/null || true
  fi
  if [[ -n "$FRONTEND_PID" ]]; then
    wait "$FRONTEND_PID" 2>/dev/null || true
  fi
  if [[ -n "$BACKEND_PID" ]]; then
    wait "$BACKEND_PID" 2>/dev/null || true
  fi
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

[[ -f "$ENV_FILE" ]] || fail "未找到仓库根目录 .env。请先从 .env.example 创建并配置课程模式与本机 Neo4j 密码。"
command -v uv >/dev/null 2>&1 || fail "需要安装 uv。"
command -v npm >/dev/null 2>&1 || fail "需要安装 Node.js/npm。"
command -v curl >/dev/null 2>&1 || fail "需要 curl。"
command -v nc >/dev/null 2>&1 || fail "需要 nc（macOS 自带）。"

demo_mode="$(awk -F= '$1 == "CARDIOATLAS_DEMO_MODE" { value = $2 } END { gsub(/[[:space:]\r]/, "", value); print tolower(value) }' "$ENV_FILE")"
[[ "$demo_mode" == "true" ]] || fail "请先在根目录 .env 将 CARDIOATLAS_DEMO_MODE 设为 true。"
awk -F= '$1 == "NEO4J_PASSWORD" && length($2) > 0 && $2 != "replace-this-with-a-strong-local-password" { found = 1 } END { exit !found }' "$ENV_FILE" \
  || fail "请先在根目录 .env 设置已初始化的本机 Neo4j 密码。"

# Local Neo4j connection defaults. Explicit shell variables and .env values take precedence.
if [[ -z "${NEO4J_URI:-}" ]] && ! env_has_key NEO4J_URI; then
  export NEO4J_URI="bolt://127.0.0.1:7687"
fi
if [[ -z "${NEO4J_USERNAME:-}" ]] && ! env_has_key NEO4J_USERNAME; then
  export NEO4J_USERNAME="neo4j"
fi
if [[ -z "${NEO4J_DATABASE:-}" ]] && ! env_has_key NEO4J_DATABASE; then
  export NEO4J_DATABASE="neo4j"
fi
configured_uri="${NEO4J_URI:-$(awk -F= '$1 == "NEO4J_URI" { value = $2 } END { gsub(/[[:space:]\r]/, "", value); print value }' "$ENV_FILE")}"
if [[ -n "$configured_uri" && "$configured_uri" != "bolt://127.0.0.1:7687" && "$configured_uri" != "bolt://localhost:7687" ]]; then
  fail "免 Docker 启动仅支持本机 Neo4j（bolt://127.0.0.1:7687）。"
fi

for port in 8001 5174; do
  port_is_open "$port" && fail "本地端口 $port 已占用；请先确认并停止占用进程。启动脚本不会结束未知进程。"
done

if ! port_is_open 7687; then
  command -v neo4j >/dev/null 2>&1 || fail "本机 Neo4j 未运行，且未找到 neo4j CLI。请安装并初始化 Neo4j Community。"
  neo4j start || fail "无法启动本机 Neo4j。"
  attempt=0
  until port_is_open 7687; do
    attempt=$((attempt + 1))
    [[ "$attempt" -lt 45 ]] || fail "等待本机 Neo4j Bolt 端口超时；请检查 Neo4j 服务状态。"
    sleep 2
  done
fi

LOG_DIR="$(mktemp -d "${TMPDIR:-/tmp}/cardioatlas-local.XXXXXX")"
echo "准备后端依赖与演示数据……"
(
  cd "$PROJECT_ROOT/backend"
  uv sync --locked
  uv run --env-file "$ENV_FILE" --locked python -m scripts.migrate
  uv run --env-file "$ENV_FILE" --locked python -m scripts.seed_graph --dry-run
  uv run --env-file "$ENV_FILE" --locked python -m scripts.seed_graph
  uv run --env-file "$ENV_FILE" --locked python -m scripts.validate_course_content
  uv run --env-file "$ENV_FILE" --locked python -m scripts.build_course_index
) || fail "后端准备或本机 Neo4j 认证失败。请确认 Neo4j 已初始化，且 .env 中密码与其一致。"

echo "准备前端依赖……"
if [[ ! -x "$PROJECT_ROOT/frontend/node_modules/.bin/vite" ]]; then
  (cd "$PROJECT_ROOT/frontend" && npm ci) || fail "前端依赖安装失败。"
fi

(
  cd "$PROJECT_ROOT/backend"
  exec uv run --env-file "$ENV_FILE" --locked uvicorn app.main:app --host 127.0.0.1 --port 8001
) >"$LOG_DIR/backend.log" 2>&1 &
BACKEND_PID=$!

api_json=""
attempt=0
while [[ "$attempt" -lt 45 ]]; do
  api_json="$(curl --fail --silent http://127.0.0.1:8001/api/v1/health 2>/dev/null || true)"
  if [[ "$api_json" == *'"course_demo"'* && "$api_json" == *'"graph":"ok"'* && "$api_json" == *'"retrieval":"ready"'* ]]; then
    break
  fi
  kill -0 "$BACKEND_PID" 2>/dev/null || fail "后端提前退出。日志：$LOG_DIR/backend.log"
  attempt=$((attempt + 1))
  sleep 2
done
[[ "$api_json" == *'"course_demo"'* && "$api_json" == *'"graph":"ok"'* && "$api_json" == *'"retrieval":"ready"'* ]] \
  || fail "API 健康检查未通过。日志：$LOG_DIR/backend.log"

(
  cd "$PROJECT_ROOT/frontend"
  exec ./node_modules/.bin/vite --host 127.0.0.1 --port 5174 --strictPort
) >"$LOG_DIR/frontend.log" 2>&1 &
FRONTEND_PID=$!

attempt=0
until curl --fail --silent --output /dev/null http://127.0.0.1:5174/; do
  kill -0 "$FRONTEND_PID" 2>/dev/null || fail "前端提前退出。日志：$LOG_DIR/frontend.log"
  attempt=$((attempt + 1))
  [[ "$attempt" -lt 30 ]] || fail "前端首页启动超时。日志：$LOG_DIR/frontend.log"
  sleep 1
done

echo "课程演示已启动（本地 Neo4j + FastAPI + Vite，无 Docker）。"
echo "网页：http://127.0.0.1:5174/"
echo "API 健康检查：http://127.0.0.1:8001/api/v1/health"
echo "日志目录：$LOG_DIR"
echo "按 Ctrl+C 停止 API 和前端；Neo4j 保持运行。"
if command -v open >/dev/null 2>&1; then
  open http://127.0.0.1:5174/ >/dev/null 2>&1 || true
fi

wait "$BACKEND_PID"
