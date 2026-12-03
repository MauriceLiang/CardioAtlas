<div align="center">

# 面向冠心病健康宣教与医患沟通的可视化智能辅助平台

**CardioAtlas（心脉图谱）** 是本项目的简称与产品标识。

**探索心脏，认识冠心病。**

冠心病交互式医学可视化与知识图谱智能问答系统

*An interactive atlas of cardiac anatomy, coronary circulation and evidence-grounded medical knowledge.*

[![Vue 3](https://img.shields.io/badge/Vue-3-42b883?style=flat-square&logo=vuedotjs&logoColor=white)](frontend/package.json)
[![TypeScript](https://img.shields.io/badge/TypeScript-5-3178c6?style=flat-square&logo=typescript&logoColor=white)](frontend/package.json)
[![Three.js](https://img.shields.io/badge/Three.js-WebGL-222222?style=flat-square&logo=threedotjs)](frontend/package.json)
[![FastAPI](https://img.shields.io/badge/FastAPI-Python-009688?style=flat-square&logo=fastapi&logoColor=white)](backend/pyproject.toml)
[![Neo4j](https://img.shields.io/badge/Neo4j-Knowledge_Graph-018bff?style=flat-square&logo=neo4j&logoColor=white)](docs/backend/)
[![RAG](https://img.shields.io/badge/RAG-Hybrid_Retrieval-475569?style=flat-square)](backend/app/retrieval.py)

[项目介绍](#项目介绍) · [界面预览](#界面预览) · [系统架构](#系统架构) · [快速开始](#快速开始) · [质量验证](#质量验证) · [来源与署名](#来源与署名)

<img src="docs/evidence/home-immersive-2026-12-03/screenshots/home.png" alt="CardioAtlas 沉浸式首页" width="100%">

<sub>交互式医学教育项目 · 本地运行 · 非临床诊断系统</sub>

</div>

## 项目介绍

CardioAtlas 将心脏三维解剖、冠状动脉血流、医学知识图谱与检索增强生成（Retrieval-Augmented Generation, RAG）整合到一个面向医学教育的交互式工作空间。

传统医学资料往往将解剖图、疾病机制和文字知识分散呈现。本项目尝试用可操作的三维模型承载空间信息，用知识图谱组织结构、疾病、症状与机制之间的关系，再以带来源的智能问答解释相关概念，使学习者能够在**观察结构、理解机制、探索关联、核对证据**之间连续切换。

系统面向医学生、医学知识学习者及一般健康知识的教学演示场景。它不是患者管理平台，不训练临床诊断模型，也不提供诊断、分诊、疾病概率、处方或个体化治疗建议。

### 核心能力

| 模块 | 能力 | 入口 |
| :--- | :--- | :--- |
| 心脏探索 | 写实外观与解剖参考模型、旋转缩放、独立结构拾取、显隐及定位、结构知识联动 | `/explore` |
| 血流演示 | 全心与冠脉两种模式、分阶段路径演示、氧合状态区分、血管狭窄原理解释 | `/flow` |
| 医学百科 | 统一知识目录、医学条目详情、常见症状与关联主题、原始来源链接 | `/atlas` |
| 知识图谱 | 完整关系网络、两跳邻域、有向路径、力导向拖动回弹、实体与关系详情 | `/graph` |
| 智能问答 | 多轮对话、症状知识追问、流式输出、证据引用、关联图谱、会话持久化与删除 | `/assistant` |

首页 `/` 是独立的沉浸式入口；五个工作区承担不同的学习任务，而不是彼此独立的后台管理页面。旧的 `/symptoms`、`/present`、`/mechanism` 路由保留兼容跳转。

## 界面预览

以下图片均来自仓库实际浏览器运行证据，而非设计稿。截图记录的日期可能不同，最新首页与完整图谱使用 2026-12-03、2026-12-02 的对应记录。

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/evidence/home-immersive-2026-12-03/screenshots/explore.png" alt="三维心脏解剖探索" width="100%">
      <br><strong>三维解剖探索</strong>
      <br><sub>独立网格选择与医学结构定位</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/evidence/graph-overview-2026-12-02/regression/ui-journey/06-whole-heart-flow-in-3d.png" alt="三维心脏血流演示" width="100%">
      <br><strong>血流演示</strong>
      <br><sub>全心循环与冠脉路径分阶段展示</sub>
    </td>
  </tr>
  <tr>
    <td align="center">
      <img src="docs/evidence/graph-overview-2026-12-02/regression/ui-journey/04-atlas.png" alt="医学百科知识目录" width="100%">
      <br><strong>医学百科</strong>
      <br><sub>结构化知识条目与症状关联</sub>
    </td>
    <td align="center">
      <img src="docs/evidence/graph-connectivity-2026-12-02/full-graph.png" alt="完整医学知识图谱" width="100%">
      <br><strong>知识图谱</strong>
      <br><sub>完整网络与交互式关系探索</sub>
    </td>
  </tr>
  <tr>
    <td align="center">
      <img src="docs/evidence/final-product-2026-12-01/browser/qa-acceptance/desktop-answer.png" alt="智能问答对话" width="100%">
      <br><strong>智能问答</strong>
      <br><sub>有证据的多轮医学知识解释</sub>
    </td>
    <td align="center">
      <img src="docs/evidence/final-product-2026-12-01/browser/qa-acceptance/desktop-evidence.png" alt="智能问答证据面板" width="100%">
      <br><strong>证据追溯</strong>
      <br><sub>回答、知识片段与原始来源关联</sub>
    </td>
  </tr>
</table>

更多记录：[首页转场](docs/evidence/home-immersive-2026-12-03/) · [图谱物理交互](docs/evidence/graph-force-2026-12-02/) · [图谱连通性](docs/evidence/graph-connectivity-2026-12-02/) · [智能问答与完整旅程](docs/evidence/final-product-2026-12-01/)

## 技术亮点

### 01 / 双模型体系与连续三维交互

写实模型负责首页与整体外观展示，Human Reference Atlas（HRA）参考模型负责可核对的解剖结构定位与血流演示。两者职责明确，不将整体外观模型的表面网格错误地解释为独立内部结构。

- 基于 Three.js / WebGL 载入 GLB 资产，通过射线拾取、网格显隐和结构映射实现解剖交互。
- 参考资产由 HRA 心脏模型与心脏血管子树合并，保留原始网格名及 ontology ID。
- 首页到探索页使用透明快照飞行、目标画布就绪判断及交叉渐变，保护慢加载、失败重试、窗口尺寸变化和返回导航下的状态连续性；移动端与减少动态效果偏好采用直接导航。
- 血流路径由 manifest 描述，在参考模型中展示流向与阶段；狭窄与血流动画是教学示意，不是患者特异性 CFD 或血流动力学预测。

| 参考模型指标 | 数值 |
| :--- | ---: |
| 独立网格 | 51 |
| 顶点 | 159,617 |
| 三角形 | 317,624 |
| 血流阶段 | 8 |
| 血流路径 | 22 |

数据依据：[三维资产清单](data/assets/model_asset_manifest.json) · [血流路径清单](data/assets/hra_heart_flow_manifest.json) · [三维资产设计](docs/architecture/10_三维模型与动画资产设计.md)。

### 02 / 可追溯的医学知识图谱

Neo4j 负责持久化医学实体、关系、事实陈述与来源信息。前端结合 D3-force 力学模拟与图网络交互，将解剖结构、疾病、症状、危险因素及病理机制组织成可探索的关系网络。

系统默认展示当前可见的完整图谱；选中实体自动收敛到两跳邻域，并支持有向路径探索。节点的拖动牵引、邻居跟随、释放回弹、缩放和平移用于降低复杂关系网络的浏览成本。

截至 2026-12-02 的[图谱连通性实测](docs/evidence/graph-connectivity-2026-12-02/README.md)，完整正式图谱包含 **81 个实体、105 条关系，1 个连通分量、0 个孤立节点**。关系类型表达知识关联，不代表因果强度或个人患病概率。

### 03 / 本地混合检索与证据约束问答

系统并非直接将用户问题交给大模型，而是先执行安全识别和知识检索，再将可用证据交给受控模型适配器。模型关闭或不可用时，返回明确标注的检索摘录或固定知识内容。

- **词法检索**：SQLite FTS5 处理关键词匹配。
- **语义检索**：FastEmbed / ONNX 在 CPU 上运行固定版本的 BAAI/bge-small-zh-v1.5；不调用外部 embedding API。
- **混合融合**：使用 Reciprocal Rank Fusion（RRF）融合词法与向量排序；FAISS 不可用或索引缺失时回退至 SQLite 精确余弦检索。
- **受控生成**：OpenAI-compatible Provider Adapter，默认配置为 DeepSeek，支持关闭或切换兼容服务；引用与视觉动作须满足系统约束。
- **对话体验**：单一会话入口、流式响应、症状知识追问、关联知识和来源展示、本地历史会话及删除。
- **安全边界**：明确的急症输入优先进入固定提示分支，不调用 LLM 做诊断或分诊；系统不生成疾病概率、处方或治疗决策。

### 04 / 数据治理与可复现工程

医学知识、来源、实体与 3D 网格通过稳定 ID 和 manifest 解耦。来源校验、图谱一致性、接口契约、资产哈希与锁定依赖共同支撑可复现开发；正式数据由 API、图谱、百科与检索统一读取。

## 系统架构

~~~mermaid
flowchart TB
    U["浏览器 / 教学工作空间"]
    subgraph FE["交互呈现层 · Vue 3 / TypeScript"]
        V["首页 · 解剖 · 血流"]
        K["百科 · 知识图谱"]
        C["智能问答 · 证据面板"]
        T["Three.js / GLB / WebGL"]
        D["D3-force / 图网络"]
        V --> T
        K --> D
    end
    U --> FE
    FE --> API["FastAPI · /api/v1"]
    subgraph BE["业务与知识服务层"]
        G["图谱与内容服务"]
        A["资产与结构映射"]
        S["问答编排 / 安全识别"]
        R["混合检索 / RRF"]
        P["受控 LLM Adapter"]
        S --> R
        R --> P
    end
    API --> G
    API --> A
    API --> S
    G --> N[("Neo4j")]
    G --> M["来源 / 正式状态 / 资产清单"]
    A --> F["GLB / mesh map / flow manifest"]
    R --> X[("SQLite FTS5")]
    R --> E["FastEmbed / ONNX"]
    E --> Y[("FAISS / SQLite cosine")]
    S --> H[("SQLite 对话库")]
    P -. 可选 .-> L["本地或远端兼容 LLM"]
~~~

### 问答处理链路

~~~mermaid
flowchart LR
    Q["用户问题"] --> S{"安全识别"}
    S -->|明确急症| B["固定安全提示"]
    S -->|一般知识或教学问题| C{"需要澄清？"}
    C -->|是| F["知识追问"]
    C -->|否| R["词法 + 可选向量检索"]
    R --> E["候选证据 / RRF"]
    E --> M{"模型可用？"}
    M -->|是| L["受控生成与引用校验"]
    M -->|否| X["带来源的检索摘录"]
    L --> O["知识解释 / 证据 / 关联知识"]
    X --> O
~~~

上图为模块级示意，具体分支、追问和降级行为以 [assistant.py](backend/app/assistant.py)、[检索服务](backend/app/retrieval.py)、[安全模块](backend/app/safety.py) 与实际测试为准。

### 技术栈

| 层级 | 技术 | 职责 |
| :--- | :--- | :--- |
| Web 应用 | Vue 3、TypeScript、Vite、Vue Router、Pinia | 组件、路由、状态与构建 |
| 交互组件 | Element Plus、Lucide | 表单、对话框、反馈与图标 |
| 3D 渲染 | Three.js、WebGL、GLB | 解剖模型、结构拾取、血流可视化 |
| 图网络 | D3-force、Cytoscape.js | 力导向计算与图谱交互相关能力 |
| API | Python 3.11、FastAPI、Pydantic v2、Uvicorn | REST 契约、业务服务、校验 |
| 知识存储 | Neo4j Community | 医学实体、关系及来源查询 |
| 检索 | SQLite FTS5、FastEmbed、ONNX、FAISS、RRF | 词法与本地语义混合检索 |
| 对话存储 | SQLite | 本机历史会话与删除 |
| 模型接入 | OpenAI-compatible API | 可选的受控生成 |
| 工程质量 | uv、npm、unittest、Playwright、GitHub Actions | 锁定依赖、自动化测试与浏览器回归 |

依赖的精确版本见 [frontend/package.json](frontend/package.json)、[frontend/package-lock.json](frontend/package-lock.json)、[backend/pyproject.toml](backend/pyproject.toml) 和 [backend/uv.lock](backend/uv.lock)。

## 知识数据

当前数据统一作为正式数据使用。核心来源与图谱包括 24 个 Source、81 个 Entity、198 个 Statement、105 个 Relation、92 个 KnowledgeChunk 和 1 个 Scene，共 501 条记录；另有 81 个百科条目、45 条网格科普、2 个冠脉网格映射、14 份来源摘要组织稿及 33 个 QA 案例。全部 676 个带状态记录的状态字段均为 `approved`（QA 案例使用 `status`，其余使用 `reviewStatus`）；项目不设演示白名单或草稿模式。

| 数据类型 | 数量 | 用途 |
| :--- | ---: | :--- |
| Source | 24 | 来源与许可元数据 |
| Entity | 81 | 医学概念与解剖实体 |
| Statement | 198 | 带来源的事实陈述 |
| Relation | 105 | 实体间语义关系 |
| KnowledgeChunk | 92 | 检索证据片段 |
| Scene | 1 | 冠脉狭窄原理示意 |
| Encyclopedia article | 81 | 百科条目详情 |
| Mesh education | 45 | HRA 结构知识 |
| Mesh mapping | 2 | 左右冠脉网格对应关系 |

内容保留来源链；实体存在不意味着 GLB 中有对应网格。医学来源包括 NIH/NHLBI、NLM/MedlinePlus、NCBI Bookshelf、AHA、AHRQ 与同行评审开放获取文献。`approved` 表示项目正式发布状态，不代表医护审核、临床验证或适用于个体诊疗。

- **隐私**：不收集真实患者病历。对话保存在本机 SQLite（默认 `data/chat/cardioatlas-chat.sqlite3`），使用浏览器匿名标识关联；直接标识在入库前移除，急症原文不保存，用户可以删除历史。启用远端 LLM 后，去标识的问题可能发送给所配置的模型服务，因此不要输入真实个人健康资料。

## 快速开始

### 环境准备

| 依赖 | 要求 |
| :--- | :--- |
| 操作系统 | macOS、Linux 或 Windows WSL |
| Python | 3.11（锁定基线 3.11.16） |
| uv | 0.13.8（锁定基线） |
| Node.js | 24.22.x（基线 24.22.1） |
| npm | 11.19.x（基线 11.19.1） |
| Neo4j | 本机 Community 实例，默认 Bolt 端口 7687 |
| 浏览器 | 支持 WebGL 的现代浏览器 |
| GPU | 不需要独立 GPU 进行后端检索与推理 |

### 1. 获取代码与本地配置

~~~bash
git clone https://github.com/MauriceLiang/CardioAtlas.git
cd CardioAtlas
test -f .env || cp .env.example .env
~~~

仓库访问需要相应权限。先安装并启动 Neo4j，在仓库根目录的本机 `.env` 中填写数据库连接信息。示例：

~~~dotenv
NEO4J_URI=bolt://127.0.0.1:7687
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=your-local-password
NEO4J_DATABASE=neo4j
LLM_ENABLED=false
VECTOR_SEARCH_ENABLED=false
~~~

请替换占位密码，不要提交本机配置或密钥。

### 2. 正式数据自动初始化

请先启动本机 Neo4j，并确认 `.env` 中的地址、数据库名和密码正确。一键启动会在启动应用前自动校验全部资料、迁移 Neo4j、幂等导入正式图谱、核验关系完整性并重建检索索引。已有同 ID 内容与仓库资料冲突时会停止启动并报告，不会清空数据库。

以下命令仅供不使用一键启动器、手动启动后端时执行；使用一键启动器时不需要手动运行：

~~~bash
cd backend
uv sync --locked
uv run --env-file ../.env --locked python -m scripts.migrate
uv run --env-file ../.env --locked python -m scripts.seed_graph --dry-run
uv run --env-file ../.env --locked python -m scripts.seed_graph
uv run --env-file ../.env --locked python -m scripts.validate_corpus
uv run --env-file ../.env --locked python -m scripts.validate_content
uv run --env-file ../.env --locked python -m scripts.build_index
cd ..
~~~

### 3. 一键启动

在仓库根目录运行：

~~~bash
python3 scripts/start-platform.py
~~~

启动器检查工具、依赖与端口，自动完整初始化资料后启动 FastAPI 和 Vite。它不会启动 Neo4j；按 Ctrl+C 同时停止前后端，Neo4j 保持运行。

| 服务 | 地址 |
| :--- | :--- |
| Web 应用 | <http://127.0.0.1:5174/> |
| API 健康检查 | <http://127.0.0.1:8001/api/v1/health> |
| OpenAPI | <http://127.0.0.1:8001/api/v1/openapi.json> |

健康接口的 `data.services.content` 应显示 `loaded`，`graph` 应为 `ok`，`retrieval` 应为 `ready`。无桌面浏览器时可加 `--no-browser`。

<details>
<summary><strong>手动启动前后端</strong></summary>

终端一（仓库根目录起步）：

~~~bash
cd backend
uv sync --locked
uv run --env-file ../.env --locked uvicorn app.main:app --host 127.0.0.1 --port 8001
~~~

终端二：

~~~bash
cd frontend
npm ci
npm run dev
~~~

</details>

### 4. 可选：启用本地语义检索

默认 FTS5 可用于正式知识内容检索。若需混合检索，在根目录 `.env` 中设定：

~~~dotenv
VECTOR_SEARCH_ENABLED=true
VECTOR_BACKEND=faiss
~~~

~~~bash
cd backend
uv run --env-file ../.env --locked python -m scripts.prepare_local_embedding_model
VECTOR_SEARCH_ENABLED=true VECTOR_BACKEND=faiss uv run --env-file ../.env --locked python -m scripts.build_vector_index
~~~

首次下载固定 ONNX 模型约 95 MB，并校验 SHA-256；权重保存在 Git 忽略的 `data/models/`。重启后端后检查 `vector_search=ready` 和 `vector_backend=faiss`。若需显式选择精确余弦检索，可将 `VECTOR_BACKEND=sqlite` 后重建索引。

### 5. 可选：启用智能生成

LLM 默认关闭。使用兼容的模型服务时，在本机根目录 `.env` 中配置合法密钥：

~~~dotenv
LLM_ENABLED=true
LLM_PROVIDER=deepseek
LLM_BASE_URL=https://api.deepseek.com
LLM_MODEL=deepseek-flash
LLM_API_KEY=
LLM_THINKING_MODE=disabled
~~~

以上为仓库默认的 Provider 配置示例，模型名称及服务可用性由实际供应商决定。无 Key 时保持关闭，系统仍可使用图谱、三维功能和检索摘录。

更多说明：[从零复现与部署运维](docs/delivery/32_从零复现与部署运维.md)。

## 质量验证

### 检索基线

2026-12-01 的[智能问答验收报告](docs/evidence/final-product-2026-12-01/96_qa_acceptance_report.md)记录了 30 条知识问题与 3 条安全问题的本地评估。以下为历史工程基线，不是医疗诊断准确率，也不是当前提交重新实测结果。

| 检索后端 | Recall@1 | Recall@3 | Recall@5 | MRR@10 |
| :--- | ---: | ---: | ---: | ---: |
| SQLite FTS5 | 0.767 | 0.967 | 0.967 | 0.887 |
| 混合检索 · SQLite cosine | 0.767 | 1.000 | 1.000 | 0.911 |
| 混合检索 · FAISS | 0.767 | 1.000 | 1.000 | 0.911 |

Recall@K 衡量前 K 条结果是否召回目标证据，MRR 衡量首条相关结果的排序位置。该小型评估集为项目内部整理，仅反映特定语料和测试条件。

### 工程验证记录

| 日期 | 检查范围 | 仓库已有记录 |
| :--- | :--- | :--- |
| 2026-12-01 | 问答、来源引用、急症拦截、会话持久化 | 历史版本问答验收通过；仍有离题引用改进项 |
| 2026-12-02 | 图谱连通性、图谱物理、构建 | 后端 113 tests OK，前端 22/22，物理交互 17/17 |
| 2026-12-03 | 沉浸式首页及探索转场 | 前端 30/30，构建通过，转场 11 组运行时检查通过 |
| 2026-12-03 | 全部数据正式化、移除模式与横幅 | 内容/语料/OpenAPI/资产校验通过；后端 110 项（3 项因 Neo4j 未运行跳过）、前端 30/30、构建通过；G0 浏览器流程通过 |

2026-12-03 已按项目所有者指示将现有资料统一标为正式数据并移除演示/草稿模式。G0 记录使用 Headless Chrome + SwiftShader，测得 8 FPS，不代表目标 GPU 性能；本机 Neo4j 未运行，因此全站图谱旅程与真实图数据库同步未完成。Safari、低端 GPU、真实目标用户及临床有效性评估也未验证。详细结果见 [docs/evidence/](docs/evidence/)；CI 状态以 [GitHub Actions](https://github.com/MauriceLiang/CardioAtlas/actions/workflows/quality.yml) 为准。

### 本地测试

已准备根目录 .env 和测试数据库后执行。Neo4j 相关测试及种子操作应使用适当的本机测试实例。

~~~bash
cd backend
uv run --env-file ../.env --locked python -m unittest discover -s tests -v
uv run --env-file ../.env --locked python -m scripts.assert_consistency
uv run --locked python -m scripts.verify_openapi_contract
uv run --locked python -m scripts.validate_content
uv run --locked python -m scripts.validate_corpus
uv run --locked python -m scripts.verify_asset
~~~

~~~bash
cd frontend
npm ci
npm run test:unit
npm run build
~~~

前后端启动后，可按需运行浏览器回归：

~~~bash
npm run test:workspaces
npm run test:graph-physics
npm run test:heart-flow
npm run test:assistant-chat
npm run test:home-flight
npm run test:recovery
npm run test:platform-journey
~~~

浏览器依赖、环境参数和测试脚本见 [frontend/package.json](frontend/package.json)、[测试计划](docs/quality/) 与 [quality.yml](.github/workflows/quality.yml)。fixture 测试不代替真实数据旅程、目标设备性能或医学内容审核。

## 项目结构

~~~text
CardioAtlas/
├── frontend/                  # Vue 3 前端
│   ├── src/
│   │   ├── views/             # 首页与五个工作区
│   │   ├── features/          # 3D 等业务能力
│   │   ├── components/        # 公共交互组件
│   │   ├── api/               # API 客户端
│   │   └── lib/               # 路由、交互等共享逻辑
│   ├── scripts/               # 浏览器回归脚本
│   └── tests/                 # 前端单元测试
├── backend/
│   ├── app/                   # FastAPI、图谱、检索、问答、安全、资产服务
│   ├── scripts/               # 数据迁移、导入、索引、校验与评估
│   └── tests/                 # 后端测试
├── data/
│   ├── assets/                # 3D 资产、映射与血流清单
│   ├── encyclopedia_articles.jsonl # 百科条目
│   ├── heart_mesh_education.jsonl  # HRA 结构知识
│   └── registries/            # 数据注册与来源约束
├── contracts/                 # OpenAPI 与 JSON Schema 契约
├── docs/
│   ├── product/               # 项目立项、需求与产品设计
│   ├── architecture/          # 总体架构、数据模型与 ADR
│   ├── frontend/              # 前端规格与交互
│   ├── backend/               # 后端模块与接口
│   ├── data/                  # 数据规范与授权
│   ├── quality/               # 测试与安全审校
│   ├── delivery/              # 交付、运维与验收
│   └── evidence/              # 截图、日志、性能与测试证据
├── scripts/                   # 本地启动及资产相关脚本
├── .github/workflows/         # CI
├── .env.example               # 本机配置模板
├── AGENTS.md                  # 开发约束
└── CHANGELOG.md
~~~

## 开发文档

| 文档 | 内容 |
| :--- | :--- |
| [项目立项与需求](docs/product/) | 产品目标、业务流程、页面与教学脚本 |
| [系统架构与决策](docs/architecture/) | 技术选型、统一数据模型、ADR 与视觉资产 |
| [后端开发](docs/backend/) | API、图谱、检索、安全、存储和异常处理 |
| [前端开发](docs/frontend/) | 页面规格、状态、3D 交互与无障碍 |
| [数据与版权](docs/data/) | 种子数据、内容审校、素材与测试用例 |
| [质量与验收](docs/quality/) | 测试计划、评分映射和医学安全 |
| [交付与部署](docs/delivery/) | 开发进度、运维和交付资料 |
| [接口契约](contracts/) | OpenAPI、JSON Schema、场景目录 |
| [运行证据](docs/evidence/) | 实际截图、测试日志与阶段性报告 |
| [开发 Agent 协议](AGENTS.md) / [启动提示词](AGENT_START_PROMPT.md) | 开发约束、执行顺序与完成定义 |

历史版本位于 [archive/v1.2/](archive/v1.2/)，仅用于版本追踪，不作为当前接口实现依据。变更历史见 [CHANGELOG.md](CHANGELOG.md)。

## 来源与署名

### 三维资产

| 资源 | 作者 / 来源 | 用途 |
| :--- | :--- | :--- |
| [HRA Heart, Male v1.3](https://cdn.humanatlas.io/digital-objects/ref-organ/heart-male/v1.3/assets/3d-vh-m-heart.glb) · [DOI](https://doi.org/10.48539/HBM564.WKNG.249) | Human Reference Atlas / HuBMAP；Kristen Browne、Heidi Schlehlein | 心腔、瓣膜与细部结构 |
| [HRA Blood Vasculature, Male v1.3](https://cdn.humanatlas.io/digital-objects/ref-organ/blood-vasculature-male/v1.3/assets/3d-vh-m-blood-vasculature.glb) · [DOI](https://doi.org/10.48539/HBM473.XTPP.725) | Human Reference Atlas / HuBMAP；Kristen Browne、Heidi Schlehlein | 心脏血管子树与路径演示 |
| [Realistic Human Heart](https://sketchfab.com/3d-models/realistic-human-heart-3f8072336ce94d18b3d0d055a1ece089) | neshallads / Sketchfab | 首页写实模型与整体外观 |

上述模型使用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 许可。CardioAtlas 合并 HRA 心脏与对应心脏血管子树，省略其余全身血管，保留源标签与 ontology ID；写实 GLB 按项目记录原样使用。详细信息见 [HRA 3D Reference Library](https://humanatlas.io/3d-reference-library)、[资产署名](data/assets/ATTRIBUTION.md) 与 [素材授权说明](docs/data/26_数据来源与素材授权.md)。

模型的 CC BY 4.0 不等同于项目源代码的许可证。当前仓库未提供独立的根目录 LICENSE 文件；不得据此假定源代码以 MIT 或其他开源许可发布。

### 医学资料

主要参考 [NHLBI 心脏解剖](https://www.nhlbi.nih.gov/health/heart/anatomy)、[NHLBI 血流](https://www.nhlbi.nih.gov/health/heart/blood-flow)、[NHLBI 冠心病病因](https://www.nhlbi.nih.gov/health/coronary-heart-disease/causes)、[NHLBI 冠心病症状](https://www.nhlbi.nih.gov/health/coronary-heart-disease/symptoms)、[MedlinePlus](https://medlineplus.gov/)、[NCBI Bookshelf](https://www.ncbi.nlm.nih.gov/books/)、[AHA 心梗警讯](https://www.heart.org/health-topics/heart-attack/warning-signs-of-a-heart-attack) 与 [AHRQ Teach-back](https://www.ahrq.gov/patient-safety/reports/engage/interventions/teachback.html)。

项目通过原创中文概述、来源元数据和链接组织知识，不将第三方全文、插图或 PDF 直接作为本项目原创内容。具体引用链与审核范围见数据清单及[历史来源核对记录](docs/evidence/final-product-2026-12-01/100_content_source_authority.md)。

## 医疗与使用声明

> [!IMPORTANT]
> CardioAtlas 仅用于医学知识学习、医患沟通教育与软件工程研究。三维模型和血流动画为教学参考，非个体医学影像或临床仿真。知识图谱关系与 AI 回答不能用于个人诊断、分诊、风险评分、开药或治疗决策。请勿录入真实个人健康信息；出现疑似急症时应及时寻求专业医疗帮助，不应依赖系统回答。

来源核对与工程测试不构成临床审核、医疗器械认证或临床有效性证明。正式数据状态不改变这一边界；内容继续遵循安全、许可及证据引用要求。

---

<div align="center">

<strong>CardioAtlas</strong>

从可视化解剖，到可追溯的医学知识。

<a href="https://github.com/MauriceLiang/CardioAtlas">Repository</a> · <a href="https://github.com/MauriceLiang/CardioAtlas/issues">Issues</a> · <a href="https://github.com/MauriceLiang/CardioAtlas/actions">Actions</a>

</div>
