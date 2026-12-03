> **历史记录提示（2026-12-03）**：本文保留编写时的方案、状态和验收记录，不代表当前运行模式或数据状态。项目所有者已将现有内容统一作为正式数据；当前开发进度见 [41_当前开发进度](../delivery/41_当前开发进度.md)（交付目录文档）与 [部署说明](../delivery/32_从零复现与部署运维.md)。

# Sprint 3 实施记录：审核证据检索与问答安全降级

**执行日期：** 2026-11-15  
**阶段状态：** 部分实现，未通过 Sprint 3 验收。当前实现可验证审核后 FTS5 检索、急症/个人医疗请求拦截和无证据拒答；未接入 Chroma/Embedding 或 LLM provider，也未生成模型医学回答。  
**前置状态：** G1 未通过；当前 24 条图谱种子仍为 draft，没有 approved 检索片段。该记录不把空索引称为 RAG 命中或真实问答成果。

## 1. 任务与需求追踪

| 任务 / 需求 | 本次实现 | 验收限制 |
|---|---|---|
| S3-01 / FR-07 / BE-09、BE-10 / TC-006 | 新增 `KnowledgeChunk` Pydantic 类型、SQLite FTS5 索引、中文双字词关键词匹配、canonical entity 过滤及 `scripts.build_index`。只有 chunk、来源和引用实体均为 `approved` 且 chunk URL 与来源记录一致时才进入索引；索引版本由已审核内容 hash 生成。 | 本机真实数据 `approvedChunkCount=0`。FTS5 算法用独立临时 fixture 验证；没有真实医学片段的检索命中。Chroma/Embedding 未实现，`queryMode=lexical_only`。 |
| S3-02 / FR-08–10 / BE-11、BE-12 / TC-008、TC-009 | `safety.py` 对中英文一般教育、当前急症、个人诊断/治疗问句作确定性分类；急症答复不查询图谱/索引，个人医疗请求不进入模型。当前没有模型客户端，也没有外发请求。 | 规则过滤有误判/漏判可能，不是医疗安全认证；未完成模型超时、断网或 provider 脱敏验收。 |
| S3-03 / FR-08、FR-14 / BE-12、BE-13 / TC-007、TC-012 | `POST /api/v1/assistant/explain` 仅在审核资料索引有结果时返回 citation；无证据时返回 `insufficient_evidence`；已有证据时因 LLM disabled 返回 `degraded` 摘录状态，不生成或扩写医学结论。 | 当前 `data/knowledge_chunks.jsonl` 不存在/为空，真实 API 始终无 evidence；未整合 Neo4j 图路径、citation 输出白名单校验或 LLM JSON 输出校验。 |
| S3-04 / P0 八页 / TC-014 阶段性 | 新增 Vue `/assistant` 页面：500 字输入、状态分支、引用区域、隐私边界和通用急症提示；输入发往本机 API，本版本不持久化也不发送给模型。 | 页面路径和安全降级可运行，但没有已审核证据或模型回答；P0 主闭环未完成。 |

## 2. 变更文件

- 后端：`backend/app/retrieval.py`、`backend/app/safety.py`、`backend/app/content.py`、`backend/app/contracts.py`、`backend/app/main.py`、`backend/scripts/build_index.py`、`backend/scripts/verify_openapi_contract.py`；测试 `backend/tests/test_s3_retrieval.py`、`backend/tests/test_s0.py`。
- 契约/数据目录：`contracts/openapi.yaml`、`contracts/scene_catalog.schema.json`、`contracts/README.md`、`data/README.md`、`data/scenes/README.md`、`data/teaching/README.md`。
- 前端：`frontend/src/api/graph.ts`、`frontend/src/router.ts`、`frontend/src/App.vue`、`frontend/src/styles.css`、`frontend/src/views/AssistantView.vue`、`MechanismView.vue`、`PresentationView.vue`、`frontend/scripts/s3-browser-smoke.mjs`。
- 文档：`README.md`、`CHANGELOG.md`、`docs/delivery/31_实施任务与Sprint计划.md`、`32_从零复现与部署运维.md`、`35_需求模块接口测试追踪矩阵.md`、`38_Sprint2_实施记录.md` 与本文。

## 3. 实际验证

| 命令 / 操作 | 真实结果 |
|---|---|
| `uv run --env-file .env --locked python -m unittest discover -s tests -v`（`backend/`） | **PASS：21/21，0.394 秒**。包含本机 Neo4j 集成；临时非医学 fixture 验证 FTS5 中文子词、source/entity 状态过滤、双版本同事实 ID、场景/手册 API schema、draft 内容门禁；API 急症/个人医疗拦截、无证据拒答和 422 参数拒绝。Starlette `httpx` 弃用提示仍存在。 |
| `uv run --locked python -m scripts.verify_openapi_contract`（`backend/`） | **PASS：19/19 个实现操作**；请求体、响应 schema、唯一 `/api/v1` 前缀通过比对。 |
| `uv run --locked python -m scripts.build_index`（`backend/`） | **PASS**：`indexVersion=fts5-8975d851e15849d1`、`approvedChunkCount=0`、`queryMode=lexical_only`、`vectorIndex=not_configured`。该结果是空索引构建，不是召回质量结果。 |
| `npm run build`（`frontend/`） | **PASS**：`vue-tsc --noEmit` 与 Vite production build 完成；仍有 `ExploreView` 597.17 kB、`GraphView` 440.60 kB chunk warning。 |
| `node scripts/s2-browser-smoke.mjs`（前后端运行中） | **PASS，2026-11-15T10:51:42Z**：`/symptoms`、`/mechanism`、`/present` API 200；审核数量为 0；无个人症状输入、无页面异常；390 px 无横向溢出。 |
| `node scripts/s3-browser-smoke.mjs`（前后端运行中） | **PASS，2026-11-15T10:51:40Z**：一般知识无证据→`insufficient_evidence`；当前急症→`blocked` 且显示当地急救提示；个人诊断问句→`blocked`；API 200×3、外部请求 0、页面异常 0；1366 px 与 390 px 均无横向溢出。 |

## 4. 浏览器证据

- 无审核证据状态：[`docs/evidence/s3-assistant-insufficient-evidence.png`](../evidence/s3-assistant-insufficient-evidence.png)
- 当前急症安全拦截：[`docs/evidence/s3-assistant-urgent-block.png`](../evidence/s3-assistant-urgent-block.png)
- 390 px 页面：[`docs/evidence/s3-assistant-mobile.png`](../evidence/s3-assistant-mobile.png)
- 1366 px 页面：[`docs/evidence/s3-assistant-1366.png`](../evidence/s3-assistant-1366.png)
- 实际运行结果 JSON：[`docs/evidence/s3-browser-results.json`](../evidence/s3-browser-results.json)
- 同期症状/机制/宣教截图见 [`docs/evidence/s2-browser-results.json`](../evidence/s2-browser-results.json) 与相邻 PNG 文件。

## 5. 复现命令

```bash
cd backend
uv run --env-file .env --locked python -m scripts.build_index
uv run --env-file .env --locked python -m unittest discover -s tests -v
uv run --locked python -m scripts.verify_openapi_contract
```

浏览器验收要求先启动本机 Neo4j、API 和 Vite：

```bash
cd frontend
npm run build
node scripts/s2-browser-smoke.mjs
node scripts/s3-browser-smoke.mjs
```

## 6. 未完成与风险

- **医学内容门槛：** NHLBI 原创摘要、症状关系、场景和宣教脚本仍需具备资格的审核人核对；不得把测试 fixture 或旧 schema 示例转为生产数据。
- **检索：** Chroma/Embedding 尚未实现。`BAAI/bge-small-zh-v1.5` 候选许可及下载未核验；当前不能称为向量或混合 RAG。
- **大模型：** `LLM_ENABLED=false`；没有 provider、外发请求、模型断网/超时或提示注入实测。当前 `/assistant` 是受控检索与安全状态页，不是已完成 AI 生成。
- **规则安全：** 规则只覆盖已测试的中英文模式；真实自由文本识别可能漏拦/误拦，不能将其表述为分诊、安全认证或诊断能力。
- **完整闭环：** 缺少 approved 内容、视觉映射审核和模型生成，因此症状→证据→场景→引用解释→A4 宣教主链无法真实完成。
- **许可：** 本次未新增外部数据/素材；NHLBI 内容重用边界、GLB 映射审阅仍按 G1/S2 记录待处理。

## 7. 阶段判断

Sprint 3 目前只完成了**可验证的本地关键词检索与安全降级骨架**。在 G1 医学审核、Embedding 许可与 provider 边界未解决前，不启用外部模型，不制造正向医学问答截图，也不标记 S3-01 至 S3-04 验收完成。
