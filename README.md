# CardioAtlas — 冠心病症状交互可视化与知识图谱智能问答系统

> **交付类型**：CardioAtlas 课程展示包。课程版以 2026-11-18 的 C1–C6 验收记录为准；生产版仍保留正式审核门禁和后续风险项。规格冻结日期：2026-11-14。
>
> **课程定位**：医学垂直领域；3D 可视化 + 知识图谱 + 关键词/向量混合 RAG + 受控大模型；不训练临床诊断模型，不采集患者数据。

## 快速启动（macOS / Linux / WSL 本机运行）

前置条件：本机 Neo4j Community 已安装、正在运行，且课程图谱与索引已准备；另外需要 Node.js 24、npm 11、Python 3.11 和 uv。首次启动会创建本机 `.env` 并提示配置 Neo4j 密码。

在仓库根目录执行：

```bash
python3 scripts/start-course-demo.py
```

这条命令会检查依赖与端口，安装缺失依赖，然后同时启动 FastAPI 和 Vite。它连接你已运行的 Neo4j，不会启动、迁移或写入 Neo4j。浏览器入口：<http://127.0.0.1:5174/>；API 健康检查：<http://127.0.0.1:8001/api/v1/health>。按 `Ctrl+C` 同时停止 API 和前端；Neo4j 保持运行。运行日志保存在脚本打印的临时目录中。密钥只从被 Git 忽略的本机 `.env` 读取，不要提交或截图。

问答对话保存在本机 `data/chat/` 的 SQLite 数据库，可在对话列表中删除；浏览器使用本地匿名标识找回会话，不提供跨设备同步。可以描述症状，系统会先追问再给出相关知识；请勿输入姓名、联系方式、病历或检查报告，直接标识在写入前会被移除。

如果 API 健康检查显示图谱或检索未就绪，先确认 Neo4j 正在运行，并按[运维文档](docs/delivery/32_从零复现与部署运维.md)准备数据库、种子和课程索引；启动命令不会改动这些数据。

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
| 医学百科 | `/atlas` | 知识目录；疾病条目的常见表现与相关疾病主题内嵌在详情中，关系图以右侧抽屉展示 |
| 知识图谱 | `/graph` | 实时力导向网络：默认展示完整图谱，选择实体后查看 2 跳邻域；圆形节点、拖动牵引与回弹、缩放平移 |
| 智能问答 | `/assistant` | 查询教学资料、查看证据与安全拦截 |

旧路由保留兼容：`/symptoms?symptomId=...` → `/atlas?entityId=...`、`/present` → `/atlas`、`/mechanism` → `/flow`；`/mechanism` 上明确有效的模式/阶段按 manifest 校验后保留。`/explore?mode=reference&demo=heart_flow` 及旧冠脉演示值统一转到 `/flow?mode=whole`。废弃的 `sceneId`、`mechanismId`、`step` 不恢复为不存在的仿真状态。`/circulation` 与 `/quiz` 仍属 P1。**不能为了页面数量复刻后台管理界面。**

## 4. 真正的端到端闭环（验收重点）

`症状卡选择（非本人症状自检） → 获取可追溯的关联关系 → 在同一 3D 工作区定位冠脉并观看机制步骤 → 检索医学知识证据 → 生成受控解释 → 输出带来源的宣教卡片`。

> **医疗边界**：胸痛、呼吸困难等非冠心病特异；不得出现“你患有冠心病”“根据症状判断严重程度”等结论；对于用户描述正在发生的急性症状优先展示通用急救提示，**不调用 LLM 做诊断/分诊**。

## 5. P0 技术依赖

- 前端：Vue 3、TypeScript、Vite、Vue Router、Pinia、Three.js、Cytoscape.js、Element Plus（表单/对话框/下拉框等组件优先使用成熟组件）、Lucide icons。
- 后端：Python 3.11、FastAPI、Pydantic v2、Neo4j Community 5.x、SQLite FTS5，以及可选的本地 FastEmbed/ONNX `BAAI/bge-small-zh-v1.5` + SQLite 精确 cosine 或 FAISS 向量后端 + RRF；不调用 embedding API。小型配置驱动的聊天 LLM Adapter 可独立关闭。当前选型及规模边界见 [ADR-009、ADR-010 与 ADR-011](docs/architecture/09_架构决策记录_ADR.md)。
- **运行不需要 GPU**；LLM 可配置远端或本地兼容接口。离线时 **P0 的 3D、图谱、知识目录症状关联、机制动画应继续可用**；AI 问答明确降级为来源摘录/固定 FAQ，不能伪装成 LLM 已回答。
- Python、Node/npm、前后端依赖和本机 Neo4j 连接配置均有锁定或明确说明；Python 一键启动器位于 `scripts/start-course-demo.py`。

## 5.1 课程展示模式（非医疗应用）

课程展示版的功能验收标准见 [44_课程展示版完整功能修复与Agent验收任务](docs/delivery/44_课程展示版完整功能修复与Agent验收任务.md)。

**正式模式**仍只展示 `approved` 资料，当前课程演示记录保持 `draft`。课堂演示通过显式开关启用；仅 `data/demo/course_content_manifest.json` 列出的来源链完整资料可以展示，未经 allowlist 的数据不会因状态或数据库中存在而自动进入课程页面。课程展示不改变正式审核状态，也不提供医疗服务。

启用步骤：在前后端运行前配置 `CARDIOATLAS_DEMO_MODE=true`。使用一键启动脚本时，配置放在仓库根目录 `.env`；若按下方手动启动后端，则配置放在 `backend/.env`：

```env
CARDIOATLAS_DEMO_MODE=true
```

课程 API 会校验课程 manifest；校验失败时健康状态为 `invalid`。重新启动后端进程后，`/api/v1/health` 中 `services.content` 应为 `course_demo`，前端显示课程教学演示用途提示。Neo4j 中演示记录仍为 `draft`，课程 SQLite FTS5 索引单独存放于 `data/index/cardioatlas-demo.sqlite3`；关闭该开关并重启后恢复正式审核门禁。

演示模式可展示 manifest 内的知识关系与实际冠脉网格定位。课程页面使用官方来源链接及项目原创概述，不复制第三方整页内容、图像或 PDF。演示数据与正式发布内容隔离，问答无 LLM 时使用明确标注的检索摘录，不冒称大模型生成。医学安全边界、来源追踪和模型许可证要求仍适用。

## 6. 当前实现与本地启动

截至 2026-12-02，课程版提供 6 个路由、Neo4j 图谱、92 个 chunk 的 FTS5 + FAISS 混合检索、知识目录内嵌症状关联、急症输入拦截及来源摘录。课程展示范围集中记录于 `data/demo/course_content_manifest.json`，501 条底层候选仍全部为 `draft`；Neo4j 已导入当前语料，FAISS 与 SQLite 回退均可工作。M1 Pro/Chrome 的 Metal、拾取和连续课程旅程记录见 `docs/delivery/45_课程展示交付阻塞与完成清单.md` 和 `docs/evidence/`；本轮最终成品证据见 `docs/evidence/final-product-2026-12-01/`。启动方式现统一为本机 Neo4j、FastAPI 和 Vite；旧的 G1/生产发布风险记录仅用于未来正式产品评估，不是课程演示的签收门槛。

2026-11-24 的前端信息架构重构将上述功能整理为五个一级工作区，并把医学百科拆为三个嵌套路由；`/explore` 只承担解剖浏览，血流演示使用独立 `/flow` 深链接。当前分支的浏览器验收结果和截图见 [`docs/evidence/course-demo/2026-11-24-five-workspaces/`](docs/evidence/course-demo/2026-11-24-five-workspaces/)。导航专用测试使用空数据 fixture；同目录另有真实 `course_demo` API/Neo4j 连续旅程、画布拾取、八路由恢复检查和六份新生成的 A4 PDF 证据。当前分支使用 SwiftShader 浏览器，Metal/目标设备性能未复测；所有候选医学内容仍为 `draft`，课程 allowlist 展示不代表正式批准或临床审核。

本地工具版本固定为 Node `24.22.1`（[`frontend/.nvmrc`](frontend/.nvmrc)）、npm `11.19.1`、Python `3.11.16`、uv `0.13.8`；前后端依赖通过 `frontend/package-lock.json` 和 `backend/uv.lock` 锁定。既有实测使用 Node `24.22.3`、npm `11.19.1`、Python `3.11.16`、uv `0.13.9`、Neo4j `2026.10.2 Community` 与 Chrome 158。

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

### 启用 FAISS 混合检索

向量检索默认关闭。首次启用需要联网下载固定 ONNX 模型（约 95 MB，保存到 gitignored 的 `data/models/`），校验 SHA-256 后构建词法与向量索引：

```bash
cd backend
PYTHONPATH=. uv run --locked python -m scripts.prepare_local_embedding_model
CARDIOATLAS_DEMO_MODE=true VECTOR_SEARCH_ENABLED=true VECTOR_BACKEND=faiss PYTHONPATH=. uv run --locked python -m scripts.build_index
CARDIOATLAS_DEMO_MODE=true VECTOR_SEARCH_ENABLED=true VECTOR_BACKEND=faiss PYTHONPATH=. uv run --locked python -m scripts.build_vector_index
```

在本机 `.env` 中设置：

```env
VECTOR_SEARCH_ENABLED=true
VECTOR_BACKEND=faiss
```

重启后端后，健康接口应显示 `vector_search=ready`、`vector_backend=faiss`。FAISS 不可用或索引缺失时自动回退 SQLite 精确 cosine；设置 `VECTOR_BACKEND=sqlite` 可显式使用回退后端。模型、索引和证据说明见 `docs/evidence/final-product-2026-12-01/`。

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

### 本机启动与停止

一键启动、手动开发和故障排查步骤见[课程演示快速开始](docs/delivery/course-demo/QUICK_START.md)。课程启动器只管理 FastAPI 与 Vite 两个进程，使用已运行的本机 Neo4j。按启动终端里的 `Ctrl+C` 同时停止 API 和网页；Neo4j 保持运行。GitHub Actions 工作流位于 [quality.yml](.github/workflows/quality.yml)。正式模式只展示 `approved` 内容；课程模式仅展示 manifest allowlist 中有来源链的数据，不得把 fixture 当作审核数据或真实临床数据。
