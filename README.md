# CardioAtlas v1.3 — 冠心病症状交互可视化与知识图谱智能问答系统

> **交付类型**：规格与实现并行的开发仓库。当前 Sprint 0 基线已实现并通过 G0 素材审计；后续 Sprint 仍在开发中。规格冻结日期：2026-11-14。
>
> **课程定位**：医学垂直领域；3D 可视化 + 知识图谱 + 关键词/向量混合 RAG + 受控大模型；不训练临床诊断模型，不采集患者数据。

## 0. 一句话定义

用户从冠心病相关症状、冠状动脉、血管狭窄机制或医学问题进入系统；系统把**知识关系**转换为**结构定位/病理剖面演示**，再提供**有证据的解释**，供医学生学习、医护人员演示一般性健康知识。**不用于诊断、分诊或个体化治疗。**

## 1. 交付内容

| 入口 | 用途 |
|---|---|
| [`AGENTS.md`](AGENTS.md) / [`AGENT_START_PROMPT.md`](AGENT_START_PROMPT.md) | 给开发 Agent 的最高优先级约束及可直接复制的启动指令 |
| [`docs/product/`](docs/product/) | 01 立项、02 需求、03 业务流程、04 页面/视觉、05 讲解脚本、06 实用性验证 |
| [`docs/architecture/`](docs/architecture/) | 07 总体架构、08 数据与协议、09 决策记录、10 模型与视觉资产 |
| [`docs/backend/`](docs/backend/) | 11 后端模块总表、12 API、13 图谱、14 检索、15 AI/安全、16 场景联动、17 讲解/卡片、18 内容管理、19 存储与运行、20 异常与日志、20B 模块级 DoD |
| [`docs/frontend/`](docs/frontend/) | 21 页面规格、22 组件与状态、23 3D 交互、24 设计规范/无障碍 |
| [`docs/data/`](docs/data/) | 25 数据种子与内容审校、26 来源授权、27 演示数据与用例 |
| [`docs/quality/`](docs/quality/) | 28 测试计划、29 评分映射、30 安全与内容审校 |
| [`docs/delivery/`](docs/delivery/) | 01 全项目交付开发计划、31 Sprint 任务、32 本地部署与复现、33 终期报告与视频、34 交付验收清单、35 需求追踪矩阵、36–41 阶段实施记录与当前进度 |
| [`contracts/`](contracts/) | OpenAPI 结构性参考、JSON Schema、场景目录；运行接口逐步实现并按已实现路径做契约比对 |
| [`examples/`](examples/) | 仅作约定的种子/输出样例，不是医学病例、真实临床数据或实测结果 |
| [`archive/v1.2/`](archive/v1.2/) | **完整保留** v1.2 的 9 份原文档与 README/CHANGELOG，用于版本追踪；**不得按旧接口开发** |

## 2. 最先读的六份

1. `AGENTS.md`；2. `docs/product/01_项目立项书.md`；3. `docs/product/02_需求分析.md`；4. `docs/architecture/07_总体架构与技术选型.md`；5. `docs/backend/12_API接口契约.md`；6. `docs/delivery/31_实施任务与Sprint计划.md`。

随后由后端 Agent 阅读整个 `docs/backend/`，前端 Agent 阅读整个 `docs/frontend/`，知识/素材负责人阅读 `docs/data/` 与 `docs/quality/`。

## 3. 冻结的 P0 页面（8 个）

`/` 首页、`/explore` 3D 解剖、`/symptoms` 症状交互、`/mechanism` 冠脉狭窄机制、`/graph` 关系图谱、`/assistant` AI 讲解、`/atlas` 医学百科、`/present` 医护宣教工作台。`/circulation` 作为 P1 导览（旧版独立页合并到探索/专题内容），`/quiz` P1。**不能为了页面数量复刻后台管理界面。**

## 4. 真正的端到端闭环（验收重点）

`症状卡选择（非本人症状自检） → 获取可追溯的关联关系 → 在 3D 心脏定位已建模冠脉 → 打开独立 2D/简化 3D 狭窄剖面动画 → 检索医学知识证据 → 生成受控解释 → 输出带来源的宣教卡片`。

> **医疗边界**：胸痛、呼吸困难等非冠心病特异；不得出现“你患有冠心病”“根据症状判断严重程度”等结论；对于用户描述正在发生的急性症状优先展示通用急救提示，**不调用 LLM 做诊断/分诊**。

## 5. P0 技术依赖

- 前端：Vue 3、TypeScript、Vite、Vue Router、Pinia、Three.js、Cytoscape.js、Element Plus（表单/对话框/下拉框等组件优先使用成熟组件）、Lucide icons。
- 后端：Python 3.11、FastAPI、Pydantic v2、Neo4j Community 5.x、SQLite FTS5、Chroma 持久化向量库、中文 Embedding、小型配置驱动的 LLM Adapter。
- **运行不需要 GPU**；LLM 可配置远端或本地兼容接口。离线时 **P0 的 3D、图谱、症状关联、机制动画、专题讲解应继续可用**；AI 问答明确降级为来源摘录/固定 FAQ，不能伪装成 LLM 已回答。
- 具体依赖版本需在首次真实集成时锁定并提交锁文件；现有文档不谎称已安装/执行成功。

## 6. 当前实现与本地启动

截至 2026-11-17，项目有 8 个 P0 路由、Neo4j 图谱接入、审核内容目录、固定专题/讲义 API、FTS5 关键词检索、急症/个人诊疗拦截和 `/assistant` 页面。本轮把用户提供的 Realistic Human Heart 接入首页和 `/explore` 默认外观模式，附带整体外形、贴图和内部结构范围的简要说明；原 BodyParts3D 留作同组的上一版对照，HRA 51 网格作为独立解剖定位入口。切换会等待新模型通过 hash 检查后淡入，并轻微缩放，不做不同网格之间的假变形。三份模型各有资产清单，写实模型按 CC BY 4.0 标示来源。种子图谱及 23 个 KnowledgeChunk、3 个 Topic、1 个 Scene 均未批准，FTS5 索引为空；向量检索与 LLM 未配置，医学内容人工审核、真实内容主流程、全链路 E2E、打印、用户任务、Compose 与干净环境复现仍未完成。本轮类型检查、生产构建、资产验证结果及首页浏览器验收状态更新在 [`docs/delivery/41_当前开发进度.md`](docs/delivery/41_当前开发进度.md)。历史验收证据见 [`docs/evidence/post_content_retest_2026-11-16.md`](docs/evidence/post_content_retest_2026-11-16.md) 和 [`docs/evidence/content_review_summary.md`](docs/evidence/content_review_summary.md)；阶段记录见 [`docs/delivery/36_Sprint0_G0实施记录.md`](docs/delivery/36_Sprint0_G0实施记录.md) 至 [`docs/delivery/40_Sprint4_实施记录.md`](docs/delivery/40_Sprint4_实施记录.md)。

本地工具版本固定为 Node `24.22.1`（[`frontend/.nvmrc`](frontend/.nvmrc)）、Python `3.11.16`（[`backend/.python-version`](backend/.python-version)）；前后端依赖通过 `frontend/package-lock.json` 和 `backend/uv.lock` 锁定。Compose Neo4j 镜像固定为 `neo4j:5.26.33-community-ubi10`。本次使用本机 Neo4j `2026.10.2 Community` 实测；Compose 版本路径尚未验证。

本地 Neo4j 连接配置存放于 `backend/.env`。已有 `.env` 时不要覆盖；首次安装按以下步骤准备环境、校验并导入草稿种子，然后启动后端：

```bash
cd backend
uv sync --locked
test -f .env || cp .env.example .env
# 在本机编辑 .env，填写 Neo4j URI、用户名、密码与数据库名
uv run --env-file .env --locked python -m scripts.seed_graph --dry-run
uv run --env-file .env --locked python -m scripts.seed_graph
uv run --env-file .env --locked uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload
```

另开终端启动前端：

```bash
cd frontend
npm ci
npm run dev
```

打开 `http://127.0.0.1:5174/`。健康接口为 `http://127.0.0.1:8001/api/v1/health`，OpenAPI 为 `http://127.0.0.1:8001/api/v1/openapi.json`。当前种子全部为 `draft`，不能据此宣称医学内容已审校或发布。

后端检查（需要本机 Neo4j 配置）：

```bash
cd backend
uv run --env-file .env --locked python -m unittest discover -s tests -v
uv run --env-file .env --locked python -m scripts.assert_consistency
uv run --locked python -m scripts.verify_openapi_contract
uv run --locked python -m scripts.validate_content
uv run --locked python -m scripts.build_index
```

前端类型与生产构建：`cd frontend && npm run build`。浏览器回归需前后端服务已启动：`node scripts/s1-browser-smoke.mjs`、`node scripts/s2-browser-smoke.mjs`、`node scripts/s3-browser-smoke.mjs`（均在 `frontend/`）。当前 `build_index` 会构建空 FTS5 索引，因为所有 23 个 KnowledgeChunk 均为 draft；只有 chunk、来源、Statement 和引用实体均审核通过后才可进入索引。语义向量索引和 LLM provider 尚未实现/配置。真实 Neo4j 查询证据：`cd backend && uv run --env-file .env --locked python -m scripts.export_cypher_evidence`；结果与截图保存在 `docs/evidence/`。

使用 Compose 时，镜像固定为 `neo4j:5.26.33-community-ubi10`。从 `backend/.env.example` 创建本地配置后运行 `docker compose up -d neo4j`。公开模型来源及许可详见 `docs/data/26_数据来源与素材授权.md` 和资产审计。素材网格名以本地 GLB 实测为准；冠脉语义映射和医学内容仍需人工审核，后端只发布 `approved` 内容，不得把示例数据当作审核内容或真实临床数据。Sprint 1 的逐项结果、未完成项及截图见 [`docs/delivery/37_Sprint1_实施记录.md`](docs/delivery/37_Sprint1_实施记录.md)。
