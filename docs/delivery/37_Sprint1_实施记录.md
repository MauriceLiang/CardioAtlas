> **历史记录提示（2026-12-03）**：本文保留编写时的方案、状态和验收记录，不代表当前运行模式或数据状态。项目所有者已将现有内容统一作为正式数据；当前开发进度见 [41_当前开发进度](../delivery/41_当前开发进度.md)（交付目录文档）与 [部署说明](../delivery/32_从零复现与部署运维.md)。

# Sprint 1 实施记录：知识基础与真实 API

**执行日期：** 2026-11-15  
**阶段结论：** S1-02、S1-04 的代码与运行验收通过；S1-01、S1-03 部分完成。**G1 阶段门未通过**：医学内容和 3D 语义映射尚无医护审核，无法验证已发布知识与 3D 的完整正常路径。  
**仓库状态：** 未暂存、未提交、未推送。交付包没有已有 Git commit 基线，工作文件仍显示为 untracked。  
**运行环境：** macOS 本机 Neo4j `2026.10.2 Community`，Python Driver `6.4.1`；本地前端 `127.0.0.1:5174`、后端 `127.0.0.1:8001`。

## 1. 需求与模块追踪

| 任务 / 需求 | 实施内容 | 实际验收与当前状态 |
|---|---|---|
| S1-01 / FR-13、FR-16 / BE-15 / TC-011 | 建立 3 条 NHLBI 来源元数据、6 条原创中文短摘要、9 个实体、6 条有向领域关系；所有记录有来源 ID、修订与审核状态。 | Schema、ID、引用与方向校验通过。24 条记录全部是 `draft`；来源页面、摘要、解剖范围及语义关系仍需医护审核。**部分完成，不可发布。** |
| S1-02 / FR-06、FR-13、FR-16 / BE-07、BE-08、BE-15 / TC-005、TC-011 | Neo4j 唯一约束、碰撞检查、幂等 seed、`Statement-[:SUPPORTED_BY]->Source` 溯源、图谱统计/邻域/有向路径、来源完整性检查；拒绝种子中的 `SUPPORTED_BY` 实体边及“症状→疾病”方向；公共查询只读取 approved 且来源闭合的内容。 | 本机 Neo4j 实测：两次 seed 后节点与领域关系计数稳定；6 条领域关系均可追溯到 Statement/Source；悬空来源、来源边和关系证据均为 0。**通过。** |
| S1-03 / FR-03、FR-06、FR-13、FR-14、FR-15 / BE-03、BE-06、BE-07 / TC-005、TC-011 | 完成目录、来源、视觉清单、图谱 API；视觉清单只返回审核通过的 mesh mapping。 | 9 条实现路径通过 OpenAPI 对比。当前 `/visual/manifest` 返回空映射；Explore 页面仍将本地映射作为明确标记的待审核预览，3D 映射与 approved API 尚未连成生产发布路径。**部分完成。** |
| S1-04 / FR-03、FR-06、FR-14、FR-15 / BE-03、BE-07 / TC-005、TC-011 | `/atlas`、`/graph` 页面、Cytoscape 真实 API 数据源、结构 ID 深链；直接打开带 `entityId` 的图谱 URL 会自动请求对应邻域。 | 浏览器实测深链已发出查询；由于目标实体仍是 draft，服务按约返回 `404 CONTENT_NOT_APPROVED`。路径与审核门禁通过，已审核图谱的正常展示暂不可验。**代码完成，内容路径受审核阻塞。** |

**阶段门判断：** 图谱存储与接口的技术基线已真实运行；目录和图谱当前公开数量为 0。S1-01 内容审核及 S1-03 的已审核 3D 映射路径未完成，因此不能把 Sprint 1 整体标为通过，也不自动批准任何种子。

## 2. 修改文件

- 后端：`backend/app/contracts.py`、`backend/app/graph.py`、`backend/app/main.py`；`backend/scripts/seed_graph.py`、`assert_consistency.py`、`validate_content.py`、`export_cypher_evidence.py`、`verify_openapi_contract.py`；`backend/tests/test_s0.py`、`test_s1_neo4j.py`、`test_s1_seed_validation.py`。
- 契约与种子：`contracts/openapi.yaml`、`contracts/source.schema.json`、`contracts/statement.schema.json`；`data/seeds/sources.jsonl`、`statements.jsonl`、`entities.jsonl`、`relations.jsonl`。
- 前端：`frontend/src/api/graph.ts`、`frontend/src/App.vue`、`frontend/src/router.ts`、`frontend/src/styles.css`；`frontend/src/views/HomeView.vue`、`ExploreView.vue`、`AtlasView.vue`、`GraphView.vue`；`frontend/scripts/s1-browser-smoke.mjs`、`capture-s1-cypher-report.mjs`。
- 交付：`README.md`、`CHANGELOG.md`、`docs/delivery/31_实施任务与Sprint计划.md`、`32_从零复现与部署运维.md`、本文，以及 `docs/evidence/s1-review-report.json`、`s1-browser-results.json`、`s1-cypher-results.json`、`s1-cypher-report.html`、`s1-cypher-screenshot-results.json` 和以下截图。

## 3. 实际运行与测试结果

| 命令 / 操作 | 真实结果 |
|---|---|
| `uv run --env-file .env --locked python -m unittest discover -s tests -v`（`backend/`） | **PASS：13/13，0.994 秒**。包含真实 Neo4j 导入与查询、重复 seed、来源追溯、草稿访问拦截、反向诊断关系拒绝、机器契约和历史 G0 检查。Starlette 输出 `httpx` TestClient 弃用提示，不影响测试通过。 |
| `uv run --env-file .env --locked python -m scripts.seed_graph`（`backend/`） | **PASS**：Neo4j `2026.10.2`；seedHash `ae7409c10d619966d200b7a2dfb616645221c5107db4ddc6a153a31253dbcc40`；graphVersion `graph-ae7409c10d61`；3 source、6 statement、9 entity、6 domain relation；24 条记录全为 `draft`。 |
| `uv run --env-file .env --locked python -m scripts.assert_consistency`（`backend/`） | **PASS**：9 entity、3 source、6 statement、6 domain relation；`entitiesWithMissingSources=0`、`statementsWithMissingSourceLinks=0`、`relationsWithMissingEvidence=0`。另有 6 条 Statement→Source 支持边。 |
| `uv run --locked python -m scripts.verify_openapi_contract`（`backend/`） | **PASS**：检查 9 个已实现操作；仍有 10 条契约路径未实现。 |
| `uv run --locked python -m scripts.validate_content --output ../docs/evidence/s1-review-report.json`（`backend/`） | **PASS（结构校验）**：引用与 Schema 有效；`publicationEligible=false`，24 条记录待人工审核。该命令不审批内容。 |
| `npm run build`（`frontend/`） | **PASS**：`vue-tsc --noEmit` 与 Vite production build 完成。Vite 提示 `ExploreView` chunk 597.17 kB 超过 500 kB；构建未失败，分包优化未做。 |
| `node scripts/s1-browser-smoke.mjs`（`frontend/`，前后端运行中） | **PASS**：Chrome 1440×900；Atlas/Graph 实页；公开实体和关系计数为 0；draft 访问 404 `CONTENT_NOT_APPROVED`；非法 depth 422 `INVALID_INPUT`；图谱深链自动查询并被 draft 门禁拦截；0 页面异常、0 非预期 HTTP 错误。 |
| `uv run --env-file .env --locked python -m scripts.export_cypher_evidence` 与 `node scripts/capture-s1-cypher-report.mjs` | **PASS**：直接由 Neo4j Driver 执行 Cypher 返回 6 行，均有 Statement/Source 且保持 draft；浏览器渲染 6 行与状态，0 页面异常。截图来自真实 Driver 结果页。 |
| 实际 `/api/v1/health` 与 Graph API | **PASS**：Neo4j `ok`、内容 `awaiting_review`、资产 `verified`，整体 `degraded`；目录为空，stats 为 0/0/0；draft 实体返回 404；`depth=3` 返回 422。 |

开发中曾有一次测试将 6 条领域关系与 6 条来源支持边混为 12 条领域关系；根据真实图谱查询修正了断言口径，最新完整测试为 13/13 通过。曾尝试用 Neo4j Browser UI 截图，但本机 Browser 扩展调用未支持的 `dbms.licenseAgreementDetails` 后显示无活动数据库；未据此伪称 UI 通过，改用 Python Driver 真实查询及本地 HTML 渲染形成上方证据。

## 4. 截图与证据

- Atlas 页面：[`docs/evidence/s1-atlas.png`](../evidence/s1-atlas.png)
- Graph 页面：[`docs/evidence/s1-graph.png`](../evidence/s1-graph.png)
- 实际 Neo4j Cypher 查询、来源追溯与 draft 状态：[`docs/evidence/s1-neo4j-cypher.png`](../evidence/s1-neo4j-cypher.png)
- 浏览器结果：[`docs/evidence/s1-browser-results.json`](../evidence/s1-browser-results.json)
- 内容待审校报告：[`docs/evidence/s1-review-report.json`](../evidence/s1-review-report.json)
- Driver 查询记录与截图渲染结果：[`docs/evidence/s1-cypher-results.json`](../evidence/s1-cypher-results.json)、[`docs/evidence/s1-cypher-screenshot-results.json`](../evidence/s1-cypher-screenshot-results.json)。

## 5. 启动与复现命令

```bash
cd backend
uv sync --locked
test -f .env || cp .env.example .env
# 在本机配置 Neo4j 连接值
uv run --env-file .env --locked python -m scripts.seed_graph --dry-run
uv run --env-file .env --locked python -m scripts.seed_graph
uv run --env-file .env --locked uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload
```

```bash
cd frontend
npm ci
npm run dev
npm run build
node scripts/s1-browser-smoke.mjs
```

执行测试与复查需在 `backend/`：

```bash
uv run --env-file .env --locked python -m unittest discover -s tests -v
uv run --env-file .env --locked python -m scripts.assert_consistency
uv run --locked python -m scripts.verify_openapi_contract
uv run --locked python -m scripts.validate_content
uv run --env-file .env --locked python -m scripts.export_cypher_evidence
```

## 6. 未完成项与风险

- **S1-01：** 三个来源地址及原创摘要完成初步来源核查，但冠脉供血区域、斑块与供血的关系、症状摘要及中文表述仍未由医护审核。指定审核人并逐条记录审核意见/日期前，所有记录必须维持 draft。
- **S1-03：** `/visual/manifest` 只返回 approved mesh mapping；当前结果为空。Explore 的本地映射文件仍作为待审核预览使用，尚未接通审核通过后的 manifest 发布路径；3D 与图谱完整双向业务联动未验收。
- OpenAPI 仍有 10 个契约路径未实现；症状与机制服务、FTS5/Chroma、RAG/LLM、安全拦截、固定讲解专题、打印工作台及剩余 P0 页面待后续 Sprint。
- 当时的启动配置预期 Neo4j `5.26.33`，本次只在本机 Neo4j `2026.10.2` 完成测试；空数据库、干净环境及预期版本尚未复现。
- 生产构建有 `ExploreView` 大 chunk 提示；TestClient 有 Starlette `httpx` 弃用提示。均如实记录，未隐藏或误报为失败。
- 3D 资产仍按 G0 记录标注 CC BY 4.0；资产映射、医学内容都不代表临床验证。没有录入真实病历或向模型发送个人健康描述。

## 7. 来源、许可与待确认事实

数据来源元数据指向 [NHLBI 心脏血流说明](https://www.nhlbi.nih.gov/health/heart/blood-flow)、[NHLBI 冠心病病因说明](https://www.nhlbi.nih.gov/health/coronary-heart-disease/causes) 与 [NHLBI 冠心病症状说明](https://www.nhlbi.nih.gov/health/coronary-heart-disease/symptoms)。仓库只保存来源元数据和原创短摘要，不复制原网页图片、视频或长段文字；内容许可/医学使用范围仍需人工审核并记录。

进入可发布路径前，需医护审核人确认：左右冠状动脉供血范围摘要是否准确；“斑块导致狭窄/狭窄可降低心肌血流”是否应按当前种子措辞表达；胸部不适与活动时气促的摘要是否保留充分的非特异性说明；GLB 网格到冠脉实体的语义映射是否可用于教学定位。在审核完成前的最小回退是只展示不带临床语义的原始网格名称、空的 approved 图谱及来源待审状态。
