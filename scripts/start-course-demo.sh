#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "$0")" && pwd)/course-demo-common.sh"
cd "$COURSE_DEMO_ROOT"

course_demo_require_docker
course_demo_prepare_env
course_demo_check_ports
docker compose config --quiet
docker compose up --build --detach --wait
docker compose exec --no-TTY backend uv run --locked python -m scripts.migrate
docker compose exec --no-TTY backend uv run --locked python -m scripts.seed_graph
docker compose exec --no-TTY backend uv run --locked python -m scripts.validate_course_content
docker compose exec --no-TTY backend uv run --locked python -m scripts.build_course_index
course_demo_health_check

echo "课程演示已启动： http://127.0.0.1:8080/"
echo "API 健康检查：    http://127.0.0.1:8001/api/v1/health"
echo "停止服务：        ./scripts/stop-course-demo.sh"
