# CardioAtlas v1.3 — 冠心病症状交互可视化与知识图谱智能问答系统

> **交付类型**：CardioAtlas v1.3 课程展示包。课程版以 2026-11-18 的 C1–C6 验收记录为准；生产版仍保留正式审核门禁和后续风险项。规格冻结日期：2026-11-14。
>
> **课程定位**：医学垂直领域；3D 可视化 + 知识图谱 + 关键词/向量混合 RAG + 受控大模型；不训练临床诊断模型，不采集患者数据。

## 快速启动（macOS 本地运行，不使用 Docker）

前置条件：本机已安装并初始化 Neo4j Community，`neo4j` 命令可用；仓库根目录 `.env` 已设置 `CARDIOATLAS_DEMO_MODE=true`，并且 `NEO4J_PASSWORD` 与本机 Neo4j 密码一致。首次运行会安装锁定的前后端依赖、启动本机 Neo4j（若尚未启动）、执行迁移和幂等种子导入、构建课程检索索引，然后启动 API 与网页。

在仓库根目录执行：

```bash
./scripts/start-course-demo-local.sh
```

浏览器入口：<http://127.0.0.1:5174/>；API 健康检查：<http://127.0.0.1:8001/api/v1/health>。按 `Ctrl+C` 停止 API 和前端；本机 Neo4j 会继续运行。API 和前端运行日志保存在脚本打印的临时目录中。密钥只从被 Git 忽略的本机 `.env` 读取，不要提交或截图。

如果你的电脑尚未安装或初始化 Neo4j，请先按 [本地运行说明](#6-当前实现与本地启动) 准备数据库。Docker Compose 的独立启动命令见后文。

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

## 3. 五个一级工作区与 P0 路由

首页 `/` 位于一级导航之外。五个导航入口分别是：

| 工作区 | 规范路由 | 主要任务 |
|---|---|---|
| 心脏探索 | `/explore` | 静态解剖浏览、网格定位与结构详情 |
| 血流演示 | `/flow?mode=whole\|coronary&phase=...` | 沿 HRA 参考模型查看全心或冠脉路径及原理讲解；阶段必须来自流动 manifest |
| 医学百科 | `/atlas`、`/atlas/symptoms`、`/atlas/topics` | 知识目录、一般症状关联学习、固定专题与讲义 |
| 知识图谱 | `/graph` | 浏览实体、关系和证据 |
| 智能问答 | `/assistant` | 查询教学资料、查看证据与安全拦截 |

旧路由保留兼容：`/symptoms` → `/atlas/symptoms`、`/present` → `/atlas/topics`、`/mechanism` → `/flow`；`/mechanism` 上明确有效的模式/阶段按 manifest 校验后保留。`/explore?mode=reference&demo=heart_flow` 及旧冠脉演示值统一转到 `/flow?mode=whole`。废弃的 `sceneId`、`mechanismId`、`step` 不恢复为不存在的仿真状态。`/circulation` 与 `/quiz` 仍属 P1。**不能为了页面数量复刻后台管理界面。**

## 4. 真正的端到端闭环（验收重点）

`症状卡选择（非本人症状自检） → 获取可追溯的关联关系 → 在同一 3D 工作区定位冠脉并观看机制步骤 → 检索医学知识证据 → 生成受控解释 → 输出带来源的宣教卡片`。

> **医疗边界**：胸痛、呼吸困难等非冠心病特异；不得出现“你患有冠心病”“根据症状判断严重程度”等结论；对于用户描述正在发生的急性症状优先展示通用急救提示，**不调用 LLM 做诊断/分诊**。

## 5. P0 技术依赖

- 前端：Vue 3、TypeScript、Vite、Vue Router、Pinia、Three.js、Cytoscape.js、Element Plus（表单/对话框/下拉框等组件优先使用成熟组件）、Lucide icons。
- 后端：Python 3.11、FastAPI、Pydantic v2、Neo4j Community 5.x、SQLite FTS5，以及可选的本地 FastEmbed/ONNX `BAAI/bge-small-zh-v1.5` + SQLite 精确 cosine/RRF；不调用 embedding API。小型配置驱动的聊天 LLM Adapter 可独立关闭。当前选型及规模边界见 [ADR-009 与 ADR-010](docs/architecture/09_架构决策记录_ADR.md)。
- **运行不需要 GPU**；LLM 可配置远端或本地兼容接口。离线时 **P0 的 3D、图谱、症状关联、机制动画、专题讲解应继续可用**；AI 问答明确降级为来源摘录/固定 FAQ，不能伪装成 LLM 已回答。
- Python、Node/npm、前后端依赖与 Neo4j Compose tag 已固定；Docker Compose 的本机运行仍需在具备 Docker 的机器上实测。

## 5.1 课程展示模式（非医疗应用）

课程展示版的功能验收标准见 [44_课程展示版完整功能修复与Agent验收任务](docs/delivery/44_课程展示版完整功能修复与Agent验收任务.md)。

**正式模式**仍只展示 `approved` 资料，当前课程演示记录保持 `draft`。课堂演示通过显式开关启用；仅 `data/demo/course_content_manifest.json` 列出的来源链完整资料可以展示，未经 allowlist 的数据不会因状态或数据库中存在而自动进入课程页面。课程展示不改变正式审核状态，也不提供医疗服务。

启用步骤：在前后端运行前配置 `CARDIOATLAS_DEMO_MODE=true`。使用本 README 的 macOS 本地一键脚本或 Docker Compose 时，配置放在仓库根目录 `.env`；若按下方手动启动后端，则配置放在 `backend/.env`：

```env
CARDIOATLAS_DEMO_MODE=true
```

课程 API 会校验课程 manifest；校验失败时健康状态为 `invalid`。重新启动后端进程后，`/api/v1/health` 中 `services.content` 应为 `course_demo`，前端显示课程教学演示用途提示。Neo4j 中演示记录仍为 `draft`，课程 SQLite FTS5 索引单独存放于 `data/index/cardioatlas-demo.sqlite3`；关闭该开关并重启后恢复正式审核门禁。

演示模式可展示 manifest 内的知识关系、专题和实际冠脉网格定位。课程页面使用官方来源链接及项目原创概述，不复制第三方整页内容、图像或 PDF。演示数据与正式发布内容隔离，问答无 LLM 时使用明确标注的检索摘录，不冒称大模型生成。医学安全边界、来源追踪和模型许可证要求仍适用。

## 6. 当前实现与本地启动

截至 2026-11-18，课程版提供 8 个路由、Neo4j 图谱、独立课程 FTS5 索引、固定专题和讲义 API、急症输入拦截及来源摘录。课程展示范围集中记录于 `data/demo/course_content_manifest.json`，100 条底层候选仍全部为 `draft`。本次 M1 Pro/Chrome 实测完成 Metal WebGL、G0 画布拾取、60 FPS、10 轮资源复位、连续课程旅程和六份 A4 PDF 检查；具体结果见 `docs/delivery/45_课程展示交付阻塞与完成清单.md` 和 `docs/evidence/course-demo/`。本机没有 Docker CLI，Compose 冷启动/停止和 Windows PowerShell 仍未测；当前分支 CI 需以提交后的实际 workflow 为准。旧的 G1/生产发布风险记录仅用于未来正式产品评估，不是课程演示的签收门槛。

2026-11-24 的前端信息架构重构将上述功能整理为五个一级工作区，并把医学百科拆为三个嵌套路由；`/explore` 只承担解剖浏览，血流演示使用独立 `/flow` 深链接。当前分支的浏览器验收结果和截图见 [`docs/evidence/course-demo/2026-11-24-five-workspaces/`](docs/evidence/course-demo/2026-11-24-five-workspaces/)。导航专用测试使用空数据 fixture；同目录另有真实 `course_demo` API/Neo4j 连续旅程、画布拾取、八路由恢复检查和六份新生成的 A4 PDF 证据。当前分支使用 SwiftShader 浏览器，Metal/目标设备性能未复测；所有候选医学内容仍为 `draft`，课程 allowlist 展示不代表正式批准或临床审核。

本地工具版本固定为 Node `24.22.1`（[`frontend/.nvmrc`](frontend/.nvmrc)）、npm `11.19.1`、Python `3.11.16`、uv `0.13.8`；前后端依赖通过 `frontend/package-lock.json` 和 `backend/uv.lock` 锁定。本次实测使用 Node `24.22.3`、npm `11.19.1`、Python `3.11.16`、uv `0.13.9`、Neo4j `2026.10.2 Community` 与 Chrome 158。Compose Neo4j 镜像固定为 `neo4j:5.26.33-community-ubi10`，本机因缺少 Docker CLI 未验证该容器版本路径。

手动启动时，Neo4j 连接配置存放于 `backend/.env`；使用前面的 macOS 本地一键脚本时，则从仓库根目录 `.env` 读取。已有 `.env` 时不要覆盖；首次手动安装按以下步骤准备环境、校验并导入草稿种子，然后启动后端：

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

前端纯函数单元检查：`cd frontend && npm run test:unit`；类型与生产构建：`npm run build`。浏览器回归需服务已启动，脚本列于 `frontend/package.json`，包括 G0–S7 smoke 和连续课程旅程。隔离 fixture 的成功结果不等于医学资料或目标设备验收。正式索引仅包含已发布资料；显式课程演示使用单独的 `data/index/cardioatlas-demo.sqlite3`，由 manifest 中的 KnowledgeChunk 构建。没有真实 Provider 凭据时问答使用带来源的检索摘录，不声称完成真实 LLM/Embedding 调用。Neo4j 查询证据使用 `cd backend && uv run --env-file .env --locked python -m scripts.export_cypher_evidence`，结果应保存在本次课程证据目录。

### 课程演示一键启动（Docker Compose）

需要 Docker Desktop（含 Compose）。在仓库根目录运行：

```bash
./scripts/start-course-demo.sh
```

Web 入口为 `http://127.0.0.1:8080/`，API 健康接口为 `http://127.0.0.1:8001/api/v1/health`。停止服务运行 `./scripts/stop-course-demo.sh`，该命令保留数据卷。数据重置运行 `./scripts/reset-course-demo.sh` 并按提示输入完整确认词；不要把重置当作普通停止步骤。已有 `.env` 不会被覆盖，密钥和个人配置不要提交。

本地开发可按下列说明手动运行前后端；Compose 入口不要求老师安装 Node 或 Python。本机启动状态与运行证据以 [`docs/delivery/course-demo/QUICK_START.md`](docs/delivery/course-demo/QUICK_START.md) 和 [`docs/evidence/course-demo/`](docs/evidence/course-demo/) 为准。GitHub Actions 工作流位于 [quality.yml](.github/workflows/quality.yml)。正式模式只展示 `approved` 内容；课程模式仅展示 manifest allowlist 中有来源链的数据，不得把 fixture 当作审核数据或真实临床数据。
