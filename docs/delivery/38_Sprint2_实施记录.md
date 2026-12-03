> **历史记录提示（2026-12-03）**：本文保留编写时的方案、状态和验收记录，不代表当前运行模式或数据状态。项目所有者已将现有内容统一作为正式数据；当前开发进度见 [41_当前开发进度](../delivery/41_当前开发进度.md)（交付目录文档）与 [部署说明](../delivery/32_从零复现与部署运维.md)。

# Sprint 2 实施记录：安全内容列表与页面骨架

**执行日期：** 2026-11-15  
**阶段状态：** Sprint 2 进行中，未完成验收。增加场景/专题内容目录、引用审核门禁、双版本专题/讲义投影和场景步骤深链；生产数据仍为空，未增加或批准医学事实。  
**关联 Sprint 1：** G1 仍未通过；24 条种子知识保持 `draft`，因此本记录不把空态 UI 表述为症状关联、机制动画或宣教业务闭环。

## 1. 任务与追踪

| 任务 / 需求 | 已完成内容 | 当前限制 |
|---|---|---|
| S2-01 / FR-04 / BE-04 / TC-003、TC-011 | `GET /api/v1/symptoms` 只读取已审核的 symptom 实体；关联 API 保持有向 `MAY_PRESENT_WITH` 并返回 `nonDiagnostic=true`；页面显示服务端安全说明，不设置个人症状输入框。 | 本机图谱的症状仍为 draft，关联 API 真实返回 `404 CONTENT_NOT_APPROVED`；approved 后的有向结果路径尚未可验。 |
| S2-02 / FR-05 / BE-05、BE-06 / TC-004、TC-011 | 场景目录只发布来源/实体/动作目标均审核通过的记录；机制 API 和 `/visual/scenes/{id}` 投影审核场景；`/mechanism?sceneId=...&step=...` 支持场景步骤深链。 | 无真实 approved scene，线上 API 仍返回 404；临床场景、真实动画和患者病灶路径未验。不能将步骤导航计为动画完成。 |
| S2-03 / FR-11、FR-12 / BE-14、BE-15 / TC-010、TC-011 | `/present` 支持审核专题选择、患者/专业语体、步骤切换、Teach-back、来源查看和打印 A4；API 将同一事实 ID 投影到两种语体，handout 只取审核事实/来源。 | 当前无 approved 专题；真实页面维持审核空态，浏览器未执行真实医学讲义打印。合成单元 fixture 只验证结构和门禁，不代表医疗内容验收。 |
| S2-04 / P0 页面 / TC-014 阶段性 | `/symptoms`、`/mechanism`、`/present` 已接入数据 API；8 个 P0 路由均可启动，`/assistant` 在 Sprint 3 实现。 | 真实症状/场景/专题数据未审核，主闭环不可完成；页面数量不等于 P0 验收通过。 |

## 2. 修改文件

- 后端：`backend/app/contracts.py`、`backend/app/content.py`、`backend/app/main.py`、`backend/app/graph.py`、`backend/scripts/verify_openapi_contract.py`、`backend/tests/test_s0.py`、`backend/tests/test_s1_neo4j.py`、`backend/tests/test_s3_retrieval.py`。
- 机器契约与内容目录：`contracts/openapi.yaml`、`contracts/topic.schema.json`、`contracts/scene_catalog.schema.json`、`data/scenes/README.md`、`data/teaching/README.md`、`docs/backend/12_API接口契约.md`、`docs/backend/20_异常监控与安全降级.md`。
- 前端：`frontend/src/api/graph.ts`、`frontend/src/App.vue`、`frontend/src/router.ts`、`frontend/src/styles.css`；`frontend/src/views/SymptomsView.vue`、`MechanismView.vue`、`PresentationView.vue`、`AssistantView.vue`；`frontend/scripts/s2-browser-smoke.mjs`、`s3-browser-smoke.mjs`。
- 交付：`README.md`、`CHANGELOG.md`、`docs/delivery/32_从零复现与部署运维.md`、本文及 `docs/evidence/s2-browser-results.json`、`s2-symptoms.png`、`s2-mechanism.png`、`s2-present.png`。

## 3. 实测结果

| 命令 / 操作 | 结果 |
|---|---|
| `uv run --env-file .env --locked python -m unittest discover -s tests -v`（`backend/`） | **PASS：21/21，0.394 秒**；包含本机 Neo4j 集成、审核内容 fixture API 路由/投影、draft 与引用门禁、FTS5 source/entity 过滤、安全问句拦截及 422 输入校验。fixture 文案是测试占位，不是医学内容验收。Starlette `httpx` 弃用提示仍存在。 |
| `uv run --locked python -m scripts.verify_openapi_contract`（`backend/`） | **PASS：19/19 个操作**；唯一前缀 `/api/v1`，机器契约和运行 schema/请求体一致。 |
| `npm run build`（`frontend/`） | **PASS**：`vue-tsc --noEmit` + Vite 完成；`ExploreView` 597.17 kB、`GraphView` 440.60 kB chunk 提示仍在。 |
| `node scripts/s2-browser-smoke.mjs`（`frontend/`，前后端运行中） | **PASS：2026-11-15T10:51:42Z**：三页面 API 返回 200，0 已审核内容，无个人输入字段，急症提示可见，页面异常 0，390 px 均无横向溢出。 |

## 4. 截图

- [`docs/evidence/s2-symptoms.png`](../evidence/s2-symptoms.png)
- [`docs/evidence/s2-mechanism.png`](../evidence/s2-mechanism.png)
- [`docs/evidence/s2-present.png`](../evidence/s2-present.png)
- 自动化结果：[`docs/evidence/s2-browser-results.json`](../evidence/s2-browser-results.json)

## 5. 仍未完成与接口口径冲突

- 症状关联图、审核后机制动画和真实宣教专题/打印结果尚未运行；实现了代码路径和门禁，不能据此宣称内容闭环完成。
- 24 条图谱 seed 仍为 draft、没有 approved topics/scenes/chunks；G1 未过，需专业内容审核与素材语义映射审核。
- Sprint 3 AI 页面已有，但当前没有 LLM provider、向量索引或模型配置；参见 [`39_Sprint3_实施记录.md`](39_Sprint3_实施记录.md)。
- 实施时发现旧契约用 HTTP 400、运行时使用 422。用户选择统一为 422；参数错误的契约和文档已对齐，19 个运行时操作通过机器契约比对。
- NHLBI 来源为官方页面，仓库仅保存元数据和原创短摘要；专业审核与重用许可边界待确认，不能发布医学内容。
