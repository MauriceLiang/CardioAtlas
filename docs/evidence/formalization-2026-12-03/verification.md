# 正式数据化与移除模式验收记录 — 2026-12-03

> 本记录中的测试输出和 Neo4j 未同步说明是首次验收时的历史快照。随后发现本机 Neo4j 仍保存旧 `draft` 状态，已完成数据同步与全量详情复核；当前状态以 [正式资料恢复记录](content-recovery-2026-12-03.md) 为准。

## 变更范围

- 当前 674 条 JSON/JSONL 顶层内容记录和 2 条网格映射均使用 `approved`；QA 案例沿用自身 `status` 字段，其余内容使用 `reviewStatus`。
- 已移除课程内容 manifest、预览分支、演示专用索引与启动器、环境开关、横幅和横幅样式。
- SQLite FTS5 与 FAISS 索引均按 92 个正式 KnowledgeChunk 重建；旧 `cardioatlas-demo` 索引已删除。
- Neo4j 本机服务未运行，本次未向图数据库写入；集成测试跳过 3 项。

## 实际命令与结果

| 命令/检查 | 结果 |
|---|---|
| `LLM_ENABLED=false VECTOR_SEARCH_ENABLED=false CHAT_DATABASE_PATH=/tmp/cardioatlas-verification-chat.sqlite3 UV_CACHE_DIR=/tmp/cardioatlas-uv-cache uv run --locked python -m unittest discover -s tests -v`（`backend/`） | 110 项；107 PASS、3 项因本机 Neo4j 未运行而跳过。原始日志见 `backend-unittest.log`。 |
| `UV_CACHE_DIR=/tmp/cardioatlas-uv-cache uv run --locked python -m scripts.validate_content --output ../docs/evidence/formalization-2026-12-03/content-validation.json`（`backend/`） | PASS；627 条内容记录与 2 条映射均为 `approved`，无未发布记录。 |
| `UV_CACHE_DIR=/tmp/cardioatlas-uv-cache uv run --locked python -m scripts.validate_corpus --output ../docs/evidence/formalization-2026-12-03/corpus-validation.json`（`backend/`） | PASS；14 份来源组织稿、引用与 92 个 chunk 均通过结构和来源链检查。 |
| `UV_CACHE_DIR=/tmp/cardioatlas-uv-cache uv run --locked python -m scripts.verify_openapi_contract`（`backend/`） | PASS；23 个接口操作已实现。结果见 `openapi-contract.json`。 |
| `UV_CACHE_DIR=/tmp/cardioatlas-uv-cache uv run --locked python -m scripts.verify_asset`（`backend/`） | PASS；模型 SHA-256 `738f4ef251728c2d52e9abb00191efa0e7d1f1b4079dc0a5451855130b49a946`、51 个网格。结果见 `asset-verification.json`。 |
| `npm run test:unit`（`frontend/`） | 30/30 PASS；原始日志见 `frontend-unit.log`。 |
| `npm run build`（`frontend/`） | 类型检查与生产构建通过；存在单个大于 500 KB 的分包提示，未影响构建。原始日志见 `frontend-build.log`。 |
| `node scripts/g0-browser-smoke.mjs`（`frontend/`，本地隔离服务 8002/5175） | PASS；横幅缺席、3D 资产、冠脉选择/Canvas 拾取、十轮重置、路由释放与恢复均通过；结果和实际截图/录屏见 `g0/`。 |

正式 FTS 索引版本为 `fts5-d20b31540e0c6e0d`，FAISS 向量索引版本为 `faiss-64973970338caaea`，均包含 92 个 chunk。向量模型来自本机已固定的 `BAAI/bge-small-zh-v1.5` 文件；未下载模型。

## 限制

- 三项 Neo4j 集成测试跳过，当前本机 Neo4j 未同步；恢复数据库后需运行部署文档中的迁移与种子导入命令。
- G0 使用 Headless Chrome + SwiftShader，记录到 8 FPS；不代表目标 GPU 性能。全站 Neo4j 旅程、Safari、低端 GPU、用户研究和临床有效性评估未完成。
- `approved` 表示项目发布状态，不表示医护审核或临床验证。
