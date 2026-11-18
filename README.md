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
| [`docs/delivery/`](docs/delivery/) | 01 全项目交付开发计划、31 Sprint 任务、32 本地部署与复现、33 终期报告与视频、34 交付验收清单、35 需求追踪矩阵、36–42 阶段记录与当前进度/未实现清单 |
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
- 后端：Python 3.11、FastAPI、Pydantic v2、Neo4j Community 5.x、SQLite FTS5，以及可选的 OpenAI-compatible Embedding + SQLite 精确 cosine/RRF；小型配置驱动的 LLM Adapter 可独立关闭。当前选型及规模边界见 [ADR-009](docs/architecture/09_架构决策记录_ADR.md)。
- **运行不需要 GPU**；LLM 可配置远端或本地兼容接口。离线时 **P0 的 3D、图谱、症状关联、机制动画、专题讲解应继续可用**；AI 问答明确降级为来源摘录/固定 FAQ，不能伪装成 LLM 已回答。
- Python、Node/npm、前后端依赖与 Neo4j Compose tag 已固定；Docker Compose 的本机运行仍需在具备 Docker 的机器上实测。

## 5.1 课程展示模式（非医疗应用）

课程展示版的功能验收标准见 [44_课程展示版完整功能修复与Agent验收任务](docs/delivery/44_课程展示版完整功能修复与Agent验收任务.md)。

**默认行为不变**：正式 API 只能展示 `approved` 资料，全部 100 条候选记录仍是 `draft`。为了课堂上能够展示真实 Neo4j 关系、检索、专题和机制，新增一个**手动开启的本地预览模式**。预览直接读取当前候选种子、场景与专题（无需篡改其状态），不等于医学审核通过；本模式**不得对外提供医疗服务**。

启用步骤：在前后端运行前，在 `backend/.env`（本地启动）或仓库根目录 `.env`（Docker Compose）添加：

```env
CARDIOATLAS_DEMO_MODE=true
```

本地 Neo4j 数据库需正常启动并按下面的命令执行 `scripts.migrate`、`scripts.seed_graph`。重新启动后端进程后，`/api/v1/health` 中 `services.content` 应为 `course_demo`，前端全站显示“课程演示模式”提示。Neo4j 中候选记录仍为 `draft`，课程预览的 SQLite FTS5 索引单独存放于 `data/index/cardioatlas-demo.sqlite3`；关闭该开关并重启后恢复原审核门禁。

演示模式可在本地预览既有的知识关系、专题和冠脉网格定位，但这些内容仍属于待专业审查的候选资料：来源措辞、授权、解剖映射和客观准确性不可宣称已被医学专家验证。问答可使用检索证据/摘录，不配置 LLM 也能使用；模型调用必须真实成功才能标记为生成回答。

## 6. 当前实现与本地启动

截至 2026-11-17，项目有 8 个 P0 路由、Neo4j 图谱接入、审核内容目录、固定专题/讲义 API、FTS5 关键词检索、急症/个人诊疗拦截和 `/assistant` 页面。本轮补齐症状关联、图谱节点与来源、百科来源详情、跨页深链、请求取消/过期保护、机制播放控制、LLM/Embedding adapter 与安全校验、可选 SQLite 向量检索，以及完整 Web/API/Neo4j Compose 和 GitHub Actions 门禁。**当前 100 条候选内容、3 个专题、1 个场景和 2 个冠脉 mesh 映射仍待真实人员审核**；LLM/Embedding 没有凭据、向量索引未真实构建。八路由 503 重试 smoke 和一个合成跨页流程已通过；Metal/M1 Pro 浏览器运行报告 60 FPS，但目标设备/门槛及长时内存仍待验收。Docker 命令在本轮环境不可用，完整 Compose 和干净环境复现尚未在本机验证。真实 approved 内容主流程与目标用户任务仍阻塞发布；各门项与本轮日志见 [`docs/evidence/release/2026-11-17-be4de5c/`](docs/evidence/release/2026-11-17-be4de5c/) 和 [`docs/delivery/41_当前开发进度.md`](docs/delivery/41_当前开发进度.md)。

本地工具版本固定为 Node `24.22.1`（[`frontend/.nvmrc`](frontend/.nvmrc)）、npm `11.19.1`、Python `3.11.16`、uv `0.13.8`；前后端依赖通过 `frontend/package-lock.json` 和 `backend/uv.lock` 锁定。Compose Neo4j 镜像固定为 `neo4j:5.26.33-community-ubi10`。本机 Neo4j `2026.10.2 Community` 集成测试通过；Compose 版本路径需等 Docker 可用后复核。

本地 Neo4j 连接配置存放于 `backend/.env`。已有 `.env` 时不要覆盖；首次安装按以下步骤准备环境、校验并导入草稿种子，然后启动后端：

```bash
cd backend
uv sync --locked
test -f .env || cp .env.example .env
# 在本机编辑 .env，填写 Neo4j URI、用户名、密码与数据库名
uv run --env-file .env --locked python -m scripts.migrate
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

前端纯函数单元检查：`cd frontend && npm run test:unit`；类型与生产构建：`npm run build`。浏览器回归需前后端服务已启动：`g0-browser-smoke.mjs`、`s1-browser-smoke.mjs`、`s2-browser-smoke.mjs`、`s3-browser-smoke.mjs`、`s4-mechanism-diagram-smoke.mjs`、`s5-presentation-fixture-smoke.mjs`、`s6-recovery-accessibility-smoke.mjs`、`s7-review-flow-fixture-smoke.mjs`。s4/s5/s7 使用隔离 fixture；s6 对八个路由注入一次临时失败并检查页面重试、首个键盘焦点、可访问名称与窄屏溢出，不是完整 WCAG 审计。s7 用合成关联、实体和来源检查症状→百科→图谱→HRA 的 UI 路由，不是医学内容验收。打印 PDF 不能替代真实审核专题的打印验收。当前 `build_index` 会构建空 FTS5 索引，因为所有 23 个 KnowledgeChunk 均为 draft；可选向量索引与 LLM Provider adapter 已有代码和 Fake 测试，缺少真实服务凭据，因此没有真实 Embedding/LLM 调用证据。真实 Neo4j 查询证据：`cd backend && uv run --env-file .env --locked python -m scripts.export_cypher_evidence`；结果与截图保存在 `docs/evidence/`。

完整 Compose 启动 Web、API 和 Neo4j。首次使用时从仓库根目录复制示例配置并替换本地 Neo4j 密码：

```bash
cp .env.example .env
# 编辑 .env，设置强 NEO4J_PASSWORD；LLM/Embedding 默认关闭
docker compose config --quiet
docker compose up --build --detach --wait
docker compose exec --no-TTY backend uv run --locked python -m scripts.migrate
docker compose exec --no-TTY backend uv run --locked python -m scripts.seed_graph
curl --fail http://127.0.0.1:8001/api/v1/health
curl --fail http://127.0.0.1:8080/api/v1/health
```

Web 入口为 `http://127.0.0.1:8080/`。本机 `.env` 不要提交。停止服务使用 `docker compose down`（保留数据卷）；不要加 `--volumes`，除非明确要删除图谱和本地索引。仓库提供 `scripts/backup-compose-data.sh` 和 `scripts/restore-compose-data.sh`，需先启动过 Compose stack，且备份目录必须在仓库外；恢复前要核对校验值并显式确认。完整命令与状态见 [`docs/delivery/32_从零复现与部署运维.md`](docs/delivery/32_从零复现与部署运维.md)。GitHub Actions 工作流位于 [quality.yml](.github/workflows/quality.yml)。医学内容和冠脉映射审核前，后端只发布 `approved` 内容；不得把 fixture 当作审核数据或真实临床数据。
