#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "$0")" && pwd)/course-demo-common.sh"
cd "$COURSE_DEMO_ROOT"
course_demo_require_docker

confirmation='DELETE_CARDIOATLAS_COURSE_DATA'
echo "此操作会删除 Compose 数据卷中的 Neo4j 数据及 SQLite 索引。"
read -r -p "输入 ${confirmation} 继续：" answer
if [[ "$answer" != "$confirmation" ]]; then
  echo "未确认，未执行重置。"
  exit 1
fi
docker compose down --volumes --remove-orphans
echo "课程演示数据卷已删除。根目录 .env 和源码未删除。"
