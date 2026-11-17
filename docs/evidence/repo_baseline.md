# 仓库与运行环境初始基线

**核查日期：** 2026-11-16  
**快照说明：** 本文的源码/环境盘点最初在本轮内容扩展前完成；当前数据计数与复测结果以 [`post_content_retest_2026-11-16.md`](post_content_retest_2026-11-16.md) 和 [`41_当前开发进度.md`](../delivery/41_当前开发进度.md) 为准。  
**核查范围：** `CardioAtlas_v1.3_Agent_交付包/` 当前源码、配置、前端依赖目录和本机 Neo4j 只读连通性。  
**安全边界：** 连接版本核查本身为只读；之后后端集成测试幂等导入扩展后的 draft seed，并验证重复导入后数量稳定。未清空或删除 Neo4j 数据，没有读取或记录密码值。

## 1. Git 与工作区

- 项目工作目录是 `CardioAtlas_v1.3_Agent_交付包/`；外层 `CardioAtlas/` 不是 Git 仓库。
- v1.3 子目录已初始化 Git，当前分支为 `main`，但尚无任何 commit，也没有配置 remote。
- 因为没有已跟踪的基线，项目源码、规格和新增文件都显示为 untracked；无法用常规 `git diff` 区分历史内容和本轮变更。
- 未运行清理、重置、提交或推送操作。现有文件均予以保留。

## 2. 源码与配置现状

- 前端源码、`package-lock.json`、`node_modules/` 和已有 `dist/` 均存在；`node_modules/` 与 `dist/` 在 Git 忽略规则内。
- 后端 FastAPI 源码、`pyproject.toml`、`uv.lock`、种子数据、脚本和测试目录均存在。
- `backend/.env` 已存在并被 `.gitignore` 忽略；其中的敏感值不在本报告中保存。`.env.example` 配置了 loopback Neo4j 地址和默认用户名。
- `backend/.venv/bin/python` 是指向缺失目标的断链，不能用于启动后端。
- 项目要求 Python `>=3.11,<3.12`，锁定文件指定 Python 3.11.16；当前可发现的本机 uv Python 是 3.12.16、3.14.10 和系统 3.9.6，没有可用的 3.11 解释器。

## 3. 当前工具版本

| 工具 | 本机核查结果 | 项目要求/备注 |
|---|---|---|
| Node.js | 24.22.3 | `.nvmrc` 为 24.22.1；`package.json` 要求 24.22.x，当前处于兼容范围内但补丁版本不一致 |
| npm | 11.19.1 | `package.json` 要求 11.19.x，符合范围 |
| uv | 0.13.8 | 可执行；默认缓存目录写入受 sandbox 限制 |
| Python | `/private/tmp/cardioatlas-backend-venv` 使用 3.11.16 | 项目内 `backend/.venv` 仍为断链；本轮临时环境按 `uv.lock` 安装依赖，未替换项目内环境 |
| Docker | 当前 shell 未找到 `docker` 命令 | `compose.yaml` 中锁定的 Neo4j Compose 镜像路径尚不可在此环境验证 |

前端依赖目录存在，但本次没有运行类型检查或生产构建。

## 4. Neo4j 只读核查

- 连接目标来自被忽略的本机配置，解析为 loopback 地址；提供的本机凭据已与该配置对应。
- 使用现有 Neo4j Python Driver 执行 `verify_connectivity()`，随后只查询服务器组件版本和 edition。
- **结果：连接成功，Neo4j 2026.10.2 Community。** 本次未创建 schema、seed、删除或更新任何图数据。
- 项目 `compose.yaml` 的目标镜像为 `neo4j:5.26.33-community-ubi10`；因此这次本机连通性结果不能替代 Compose 目标版本复现。
- sandbox 默认网络权限曾阻止 loopback socket；只读核查在经授权的本地连接执行中完成。

## 5. 内容扩展前后状态

**初始快照（扩展前）：**

- 3 个 Source、6 个 Statement、9 个 Entity、6 条领域关系；24 条记录均为 `draft`。
- Approved Scene、Topic、KnowledgeChunk 均为 0；公开图谱和审核后检索索引为空。
- SQLite FTS5 已实现，但没有 approved chunk 可供索引；Chroma/Embedding 未配置。
- LLM provider disabled；应用健康状态为 `graph=ok`、`content=awaiting_review`、`retrieval=empty`、整体 `degraded`。
- GLB 审计与 3D 基础交互有历史运行证据；冠脉语义映射仍为 draft。

**当前复核状态（扩展后）：** 7 Source、23 Entity、23 Statement、20 Relation、23 KnowledgeChunk、1 Scene、3 Topic；100 条候选全部 draft。Neo4j 一致性检查通过，当前索引仍为空，未产生公开内容。

## 6. 测试证据口径

- 内容扩展前初始复跑结果见 [`baseline_test_results.md`](baseline_test_results.md)：21 个测试通过。
- 扩展后完整后端测试 **23/23 通过**，包括本机 Neo4j 集成；计数为 23 Entity、7 Source、23 Statement、20 条领域关系，重复导入稳定且未清库/删除。
- 扩展后 OpenAPI 比对 **19/19 通过**；内容校验通过，100 条候选全部 draft；FTS5 可构建，approved chunk 为 0。
- 前端类型检查和生产构建通过，输出写入 `/private/tmp/cardioatlas-frontend-dist`。Vite 对 597.17 kB 的 ExploreView chunk 发出大 chunk 提示；Starlette 提示 `httpx` TestClient 后端未来弃用。
- S1/S2/S3 浏览器 smoke 通过；机制图四阶段通过本地 Playwright fixture smoke。当前内容仍为空态，fixture 不能代表 approved 场景下的真实内容 E2E。
- 当前测试明细见 [`post_content_retest_2026-11-16.md`](post_content_retest_2026-11-16.md)。

## 7. 已发现的状态冲突与下一步

- `AGENTS.md` 的过期空白工程描述已修正；全套内容候选已导出人工审核包，但仍需真实审核人员逐条签核。
- v1.3 Git 子仓库没有提交和 remote，全部文件未跟踪；本轮未执行 commit/push。
- 本机 Neo4j 与临时 Python 3.11.16 环境可用；Docker 缺失，Compose 目标版本、完整业务 E2E、A4 打印和人工用户任务仍需独立验收。
- 内容和 mesh 映射必须保持 draft，直到审核流程提供真实审核记录；不得由开发 Agent 自行批准。

