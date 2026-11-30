# 2026-11-28 本机课程启动器改造与回归

## 范围

课程演示入口最初使用 Bash 脚本；用户反馈后已改为 Python 标准库实现，当前命令为 `python3 scripts/start-course-demo.py`。它作为单命令组合程序启动 FastAPI 与 Vite，连接已经运行且数据/索引已准备的本机 Neo4j，不启动、迁移或写入数据库。工作区基线为 `main`，本轮改动尚未提交。

## 实际命令与结果

| 命令 | 结果 |
|---|---|
| 早期中间版本：`bash -n scripts/start-course-demo.sh scripts/start-course-demo-local.sh`、`./scripts/start-course-demo.sh --help` | **PASS 后已废弃**；该 Bash 启动器已替换为 Python 版本，结果仅记录开发过程。 |
| `python3 -m py_compile scripts/start-course-demo.py` | **PASS**；Python 启动器语法有效。 |
| `python3 scripts/start-course-demo.py --help` | **PASS**；显示 Python 启动命令和禁用自动开浏览器选项。 |
| `env -u NEO4J_URI -u NEO4J_USERNAME -u NEO4J_PASSWORD UV_CACHE_DIR=/private/tmp/cardioatlas-uv-cache uv run --locked python -m unittest discover -s tests -v`（`backend/`） | **PASS：51 项，48 通过、3 项 Neo4j 集成测试跳过**。本轮刻意不从 `.env` 注入图数据库凭据；另有 Starlette/httpx 弃用提示。 |
| `UV_CACHE_DIR=/private/tmp/cardioatlas-uv-cache uv run --locked python -m scripts.seed_graph --dry-run`（`backend/`） | **PASS**；校验 7 Source、23 Statement、23 Entity、20 Relation；仅 dry-run，未连接或写入 Neo4j。 |
| `UV_CACHE_DIR=/private/tmp/cardioatlas-uv-cache uv run --locked python -m scripts.validate_course_content`（`backend/`） | **PASS**；7 Source、23 Statement、23 Entity、20 Relation、23 KnowledgeChunk、1 Scene、3 Topic；100 条候选仍为 `draft`，未允许审核状态变更。 |
| `npm run test:unit`（`frontend/`） | **PASS：6/6**。 |
| `npm run build`（`frontend/`） | **PASS**；TypeScript 检查和生产构建通过。`HeartCanvas` chunk 为 631.18 kB，仍触发 Vite 500 kB 提示。 |
| `shasum -a 256 -c MANIFEST.sha256` | **PASS：230/230（Python 入口改造前）**；清单随后会按 Python 入口更新并复核。 |
| 工作流 YAML 解析、`scripts/ci/start-neo4j.sh` Bash 语法、`git diff --check` | **PASS**；CI 工作流语法有效，Neo4j CI 启动脚本语法有效，diff 无空白错误。 |

## 未执行项与原因

本轮没有运行 Python 启动器完整启动，因此没有执行 Neo4j 迁移、图谱 seed、课程 FTS5 构建、API 健康检查或浏览器旅程，也没有修改根目录 `.env`。

Codex macOS 沙箱禁止 loopback socket 监听及连接。Python 本地 socket 自检返回 `PermissionError: [Errno 1] Operation not permitted`；沙箱无法连接当前系统中的 Neo4j Bolt 服务。完整启动与停止需在允许本机网络访问的目标终端执行，C1 实机启动仍标记为待验证。

新增 CI 本机 Neo4j 安装步骤已通过 Bash 语法和工作流 YAML 解析；由于当前任务环境无法联网启动本地数据库，发行包下载、校验和 GitHub Actions 实际执行仍待 CI 运行验证。

## 结果摘要

内容校验、后端离线单元测试、前端单测和生产构建在入口由 Bash 改为 Python 前已实际验证；后端/前端业务代码没有随入口转换而变更。Python 入口的编译、帮助输出、dotenv 解析和健康响应判断已验证。该结果不表示完成 Neo4j 集成启动，也不替代课程连续旅程或目标设备验收。

## Python 入口复核

| 命令/检查 | 结果 |
|---|---|
| `python3 -m py_compile scripts/start-course-demo.py` | **PASS**。 |
| `python3 scripts/start-course-demo.py --help` | **PASS**；显示 Python 命令和 `--no-browser` 选项。 |
| 临时配置烟测 | **PASS**；验证 `.env` 引号、注释和 `#`/`=` 读取，课程模式只覆盖子进程环境，并通过就绪/未就绪健康响应判断。真实 `.env` 未修改。 |
| 子进程退出烟测 | **PASS**；启动临时 Python 子进程并验证退出清理。 |
| 活动文档启动器引用审计、`git diff --check` | **PASS**；活动文档指向 Python 入口，无 whitespace 错误。 |
| `shasum -a 256 -c MANIFEST.sha256` | **PASS：229/229**；清单覆盖 Python 启动器、活动文档及本轮证据。 |

Python 启动器完整实机启动仍未执行，限制与原因见上节；本次仅验证脚本逻辑，不宣称本机 Neo4j/API/Web 联调通过。
