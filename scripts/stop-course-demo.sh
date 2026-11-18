#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "$0")" && pwd)/course-demo-common.sh"
cd "$COURSE_DEMO_ROOT"
course_demo_require_docker
docker compose stop
echo "课程演示服务已停止；Neo4j 数据卷和索引已保留。"
