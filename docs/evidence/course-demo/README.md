# 课程展示实测证据

## 当前启动状态（2026-11-28）

当前一键入口为 `python3 scripts/start-course-demo.py`：连接已运行且课程图谱/索引已准备的本机 Neo4j，只启动 FastAPI 与 Vite，不迁移或写入数据库。项目已移除 Docker/Compose 运行配置；下文记录的 Compose 启停与备份恢复结果是 2026-11-19 以前的历史环境证据，不代表当前启动路径。Python 启动器检查和本轮未执行项见[2026-11-28 启动器记录](./2026-11-28-native-startup/README.md)。

> 实测日期：2026-11-18（Asia/Shanghai）
>
> 目标设备：MacBook Pro M1 Pro
>
> 范围：课堂软件演示，不是医疗服务。没有真实患者资料、临床审核或教师用户研究。

## 2026-11-19 复测（历史环境记录）

本轮在隔离 Neo4j 上实际跑通 C2–C4 课程功能旅程、G0 Metal 模型验收、故障恢复/基础可访问性和 6 份 A4 讲义；本地向量检索也完成离线 smoke。包含本轮 `.env` 配置核验与证据的提交 `c13e870` 通过质量工作流 [quality #44541134856](https://github.com/MauriceLiang/CardioAtlas/actions/runs/44541134856)，四个 Job 全部通过。本机一键启动仍受无 Docker CLI 影响。用户授权后，本机 `.env` 的课程开关和 DeepSeek 地址已修正，真实 provider 请求通过；Key 未进入仓库。逐项结果、截图、录像、PDF 和脱敏配置检查见[本轮复测证据](./2026-11-19-live-revalidation/README.md)。

## 实测环境

| 项目 | 实际环境 |
|---|---|
| OS / GPU | macOS 15.7.7 / Apple M1 Pro |
| 浏览器 | Chrome 158；WebGL renderer `ANGLE (Apple, ANGLE Metal Renderer: Apple M1 Pro, Unspecified Version)` |
| 视口 | Playwright 1440 × 900 |
| 前端 | Node 24.22.3、npm 11.19.1；项目 `.nvmrc` 为 24.22.1 |
| 后端 | Python 3.11.16、uv 0.13.9；项目锁定 Python 3.11.16 |
| 图数据库 | 临时隔离 Neo4j Community 2026.10.2；监听回环临时端口，数据目录只在 `/private/tmp/cardioatlas-course-neo4j-20261118` |
| Compose | 本机无 Docker CLI；GitHub Actions [quality #34](https://github.com/MauriceLiang/CardioAtlas/actions/runs/44425913187) 在干净 Ubuntu 环境运行课程启停脚本、Compose 健康和命名卷备份恢复通过；未运行 Windows PowerShell |

## 结果摘要

- 后端 unittest：**45/45 通过**，包括隔离 Neo4j 正式模式 draft 门禁和课程预览集成测试；见 [`backend-tests.log`](backend-tests.log)。
- 当前分支 GitHub Actions：[quality #34](https://github.com/MauriceLiang/CardioAtlas/actions/runs/44425913187)，提交 `f35b844`，4/4 Job 通过：后端/前端、课程启停脚本与 Compose 备份恢复、课程浏览器旅程、G0–S7 浏览器回归。
- 一键启动实测：CI 执行 `start-course-demo.sh` 生成演示环境、启动 Compose、迁移/导入/校验/建索引并检查 API/Web 健康；执行 `stop-course-demo.sh` 停止服务。恢复后 23 个课程实体、20 条关系、7 个来源均可查询。
- OpenAPI 契约检查：**PASS**，核对 19 个 API operation，0 个未实现契约路径；见 [`openapi-contract.json`](openapi-contract.json)。
- 数据迁移、幂等种子导入、课程校验、FTS5 建索引均通过；课程索引 23/23 chunks；见 [`data-pipeline.log`](data-pipeline.log)、[`content-validation.json`](content-validation.json)。
- 前端单元测试：**3/3 通过**；Vue 类型检查与 Vite 生产构建通过；见 [`frontend-tests.log`](frontend-tests.log)。构建有 `HeartCanvas` 分包超过 500 KB 的性能提示。
- API 健康状态实际返回课程模式、Neo4j `ok`、retrieval `ready`；见 [`api-health.json`](api-health.json)。实际课程 mesh 清单见 [`visual-manifest.json`](visual-manifest.json)。
- 完整 UI 点击旅程 **PASS（2026-11-19 版本）**，覆盖首页、症状来源、关系图/百科、3D 冠脉定位、四步机制、带引用摘录、急症拦截、三个专题 × 两种受众的 6 份 PDF。页面错误、Console error、失败请求、HTTP 错误均为 0；见 [`course-demo-journey.json`](course-demo-journey.json)。2026-11-20 将机制模式迁入 3D 工作区后，完整自动旅程尚未重跑；本轮只手工复核该模式和兼容深链。录像为无口播自动旅程，不是教师演练或真人用户测试。
- G0 **PASS**：Metal renderer，实测 60 FPS；模型 6,917,536 bytes；主页模型 ready 524 ms、G0 整段到模型就绪 1,162 ms、组件实测 asset load 51 ms；左冠脉列表选中、右冠脉画布拾取、拖动旋转、10 轮两冠脉选择及复位、返回后资源释放和重新进入均通过。复位后 owned materials 回到基线；见 `g0/test-results/g0-browser-results.json`、`g0/screenshots/`、`g0/traces/g0-demo.webm`。
- 6 份讲义均 1 页 A4；每份引用、课程用途和非诊断说明完整可读，无裁切、空白页或分页孤段；逐份见 [`print/pdf-visual-inspection.md`](print/pdf-visual-inspection.md)、[`print/pdfinfo.log`](print/pdfinfo.log) 和 6 张渲染页 PNG。
- 生产依赖审计 0 项；完整依赖树有 6 项 high，来自 build/dev 工具链中的 `picomatch`。最终 Nginx runtime image 只复制 `dist`；完整依赖风险仍需随交付注明。原始审计见 [`npm-audit-full.json`](npm-audit-full.json)（退出码 1，见 [`npm-audit-full-status.txt`](npm-audit-full-status.txt)）和 [`npm-audit-production.json`](npm-audit-production.json)。

## 2026-11-19 DeepSeek 配置跟进

- DeepSeek 设为 OpenAI 兼容 Provider 默认值：`https://api.deepseek.com`、`deepseek-flash`；`.env.example` 提供 `LLM_API_KEY`、`LLM_ENABLED` 和 `LLM_THINKING_MODE`。思考模式可选 `enabled` / `disabled`，默认关闭；课程演示的 LLM 总开关仍默认关闭。
- 后端完整 unittest：49 项中 46 项通过、3 项 Neo4j 集成测试因未启动服务而跳过；见 [`deepseek-backend-tests.log`](deepseek-backend-tests.log)。Provider 专项 10/10 通过，覆盖默认值、思考模式请求字段、无 Key 不发请求和错误配置拒绝；见 [`deepseek-provider-tests.log`](deepseek-provider-tests.log)。
- 本机 `.env` 的初始配置验证和 Provider mock 测试通过；本轮后续获用户授权将本机文件中的两个非密钥值修正，并完成真实 DeepSeek provider 请求，具体见最新复测证据。API Key 未写入仓库或证据。课程内容/API 的现有来源链及个人健康/急症拦截保持不变。
- 课程交付基线合并后的 GitHub Actions [quality #36](https://github.com/MauriceLiang/CardioAtlas/actions/runs/44427516624) 4/4 Job 通过；该运行对应合并提交 `6c13a8c`，早于本次 DeepSeek 配置跟进，不能视作本次改动的云端 CI 结果。

## 2026-11-19 本地 embedding 跟进

- 模型：`BAAI/bge-small-zh-v1.5`，FastEmbed `0.9.1` + ONNX Runtime，本地 CPU 推理，512 维。来源 artifact 固定为 `Qdrant/bge-small-zh-v1.5@46fbe35fd4374a00fee7de77dfddaeb6dd6a2c59`；manifest 记录 MIT 许可、官方模型卡链接、原始模型 revision、文件大小和 SHA-256。模型约 95 MB，权重文件已下载至 Git 忽略的 `data/models/`，没有提交模型二进制。
- 首次下载模型是显式模型工件准备步骤；服务运行期 `local_files_only`，不会调用 embedding API。应用与 Compose 在 ONNX Runtime 初始化前设置 `ORT_DISABLE_TELEMETRY=1`。`VECTOR_SEARCH_ENABLED=false` 默认不加载模型。DeepSeek `LLM_API_KEY` 独立用于聊天模型，不读取作 embedding 凭据。
- 固定文件 hash 校验及 `HF_HUB_OFFLINE=1` 单句推理 **PASS**，输出 512 维，embedding API 请求数为 0；短查询按 BAAI 建议添加中文检索 instruction，片段向量仍使用原文；完整输出见 [`local-embedding-inference.log`](local-embedding-inference.log)。
- 课程 manifest 范围内 23 个 draft chunk 在临时 SQLite 建本地向量索引并完成 FTS5+向量混合检索，`queryMode=hybrid`；源数据审核状态未修改，正式索引未触碰，embedding API 请求数为 0；见 [`local-embedding-retrieval.log`](local-embedding-retrieval.log)。该 smoke test 仅验证可运行链路，不代表医学审核、真实 approved 内容或 Recall/MRR 质量验收。
- 配置入口为 `.env` 的 `VECTOR_SEARCH_ENABLED`、`LOCAL_EMBEDDING_MODEL`、`LOCAL_EMBEDDING_MODEL_REVISION`、`LOCAL_EMBEDDING_MODEL_PATH`。模型可通过 `uv run --env-file .env --locked python -m scripts.prepare_local_embedding_model` 准备；`--verify-only` 校验现有文件并执行离线推理。Compose 使用 `local-embedding-model` 命名卷保存模型。
- 依赖锁定变更见 `backend/pyproject.toml` 和 `backend/uv.lock`；本地 embedding provider 与禁用时零 API 调用测试见 `backend/tests/test_retrieval_hybrid.py`。本跟进分支的 CI 结果需另行触发后记录。

## 2026-11-19 内部结构自动透视

- 3D 定位页选中瓣膜、乳头肌或室间隔时，心房与心室网格自动透视；切换到外部结构或清除选中后恢复载入时的材质状态。未改模型几何、内容审核状态或资产署名。
- 本机内置浏览器已实测二尖瓣选择、切换左心房和清除选择三个状态；`npm run build`、前端单元测试 3/3 与 G0 脚本语法检查通过。
- 自动化 G0 浏览器无法启动本机 Chrome（Metal 与 SwiftShader 均以 `SIGABRT` 退出），所以该脚本本轮未取得 PASS。已新增后续可复跑的透视行为断言。详见[实测记录](./2026-11-19-live-revalidation/internal-view/verification.md)。

## 2026-11-19 机制页文字对比度复核

- 修复机制专题卡片标题在深色背景上过暗的问题，并提高顶部课程说明和页脚文字亮度。
- 内置浏览器实测页面可读性；前端生产构建通过，单元测试 3/3 通过。详细记录见[对比度复核](./2026-11-19-live-revalidation/text-contrast/verification.md)。

## 2026-11-19 课程提示位置复核

- 课程说明放入页脚分隔线下方，位于左侧；项目名称对齐右侧。说明无明显外框并使用弱化字色与字号。详见[位置与视觉复核](./2026-11-19-live-revalidation/course-notice/verification.md)。

## 2026-11-20 冠脉演示整合到 3D 工作区

> 历史记录：此处描述的是 2026-11-20 的 BodyParts3D 冠脉定位实现；该页面和路线于 2026-11-21 被下方同一 HRA 模型上的全心循环演示替代。当前实现、资产和验收以 2026-11-21 章节为准。

- “血流演示”导航现在打开 `/explore?mode=previous&demo=coronary_stenosis`：使用具有升主动脉、左冠状动脉树和右冠状动脉树真实独立网格的 BodyParts3D 分区心脏；三个网格依次脉冲高亮，步骤控制、来源和狭窄剖面原理图都在同一 3D 工作区中。
- 狭窄/斑块仍只在单独的剖面原理图中表达，不会作为病灶写入心脏 GLB；模型高亮只用于定位解剖路径，不表示实际血流速度或定量供血。旧 `/mechanism` 深链会保留场景和步骤并跳转到该工作区。
- 内置浏览器实测模型网格高亮、四步切换和 `/mechanism?...&step=narrowed` 的兼容跳转；S4 Playwright 隔离夹具通过（4 步、路由、播放/暂停/重置、来源卡，0 页面错误/外部请求），构建与单元测试通过。完整 `course-demo-journey.mjs` 本轮未重跑；夹具不代表真实课程数据 API 验收。截图和 JSON 见[自动化夹具证据](./2026-11-20-live-revalidation/coronary-flow-3d/automated-fixture/)，详细说明见[3D 工作区验收](./2026-11-20-live-revalidation/coronary-flow-3d/verification.md)。

> 该单条冠脉交互已于 2026-11-21 扩展为下方的全心循环与冠脉回流演示；旧记录中的阶段/路径数已过时，当前资产与验收结果以本轮证据为准。

## 2026-11-21 全心循环与冠脉回流

- 血流讲解整合到同一 HRA 3D 心脏，分为全心循环 7 阶段和冠脉循环 3 阶段。路径包括 22 条模型内几何配准路线；腔静脉入口与肺动脉分支分开，四支肺静脉汇入左心房与左心流出分开；肺部、全身组织和心肌微循环不在 GLB 中，以模型外步骤说明，不画虚构直线。
- 用 NHLBI 与 NCBI Bookshelf 资料核对主循环、瓣膜方向、肺静脉、冠脉循环和冠状静脉窦回流；资料链接、网格缺失/断连和路径算法详见[全心循环实施说明](../../delivery/course-demo/HRA_HEART_FLOW.md)。此动画不是 CFD，不显示测量流速、流量、心动周期或个人血流。
- Chrome + WebGL/SwiftShader 的真实浏览器自动化通过：10 阶段切换、22 路径资产、模型和路径均 HTTP 200、626,033 个渲染三角形、播放/暂停/重播与速度切换通过，页面错误 0、外部请求 0。11 张实际截图和原始结果见[本轮血流证据](./2026-11-21-live-revalidation/whole-heart-flow/)。这不是目标 Mac GPU 性能结果，也不是教师/临床用户测试。

## 2026-11-29 医学百科顶部与筛选控件优化

收紧 `/atlas` 顶部空白并统一搜索框、类型选择器、查询按钮的高度和比例；换用支持键盘交互的深色选择器。Chromium 1440×900 / 390×844 实测，Safari 桌面页面目视复核；键盘类型筛选、搜索与清除筛选均通过。构建、单元测试、页面几何及 MauForma 审查状态见[完整记录](./2026-11-29-encyclopedia-filter-layout/verification.md)。

## 2026-11-29 医学百科标题区精简

移除医学百科共享标题和重复介绍，保留三级内容导航、子页面标题及百科工作区的可访问名称。Chromium 桌面与窄屏实际截图、页面尺寸、构建和单元测试结果见[本轮记录](./2026-11-29-encyclopedia-header-cleanup/verification.md)。

## 2026-11-30 医学百科页面优化

继续整理医学百科目录、症状学习和专题讲解页面：移除重复快捷入口，统一专题讲解版本选择器，并调整窄屏下的列表与详情空间分配。构建、单元测试、真实浏览器交互、响应式截图与 MauForma 审计说明见[本轮验收记录](./2026-11-30-mauforma-encyclopedia/verification.md)。

## 2026-11-30 医学百科知识目录桌面工作台

将知识目录工作区铺满主导航与医学百科子导航以外的视口宽度，去除通用最大宽度约束；目录约占 34%，详情约占 66%，长内容分别在栏内滚动。按用户要求只验收桌面端。Chrome 1440×900、1280×800 实测几何与交互、构建、单元测试及 MauForma 扫描说明见[工作台验收记录](./2026-11-30-encyclopedia-workbench/verification.md)。

## 2026-11-30 医学百科右侧介绍内容扩充

为课程 manifest 中的 23 个实体补充按主题拆分的来源支持介绍，空图谱关联区在无真实关系时收起。文章保持 `draft` 并仅在显式课程模式展示。内容校验、完整后端单测、前端单测与构建、OpenAPI 契约均通过；本轮浏览器截图和真实 API 交互因 Chrome 无法启动且 Neo4j 未运行而未测，详见[验收记录](./2026-11-30-encyclopedia-articles/verification.md)。

## 可复核命令

- 本轮后端 unittest **48 项通过、3 项因 Neo4j 未启动跳过（共 51 项）**；完整原始输出见 [`local-embedding-backend-tests.log`](local-embedding-backend-tests.log)。另有 Starlette `httpx` TestClient 弃用提示，不影响本轮测试结果。
- 可在仓库根目录 `backend/` 重跑课程向量索引/混合检索 smoke：`CARDIOATLAS_DEMO_MODE=true VECTOR_SEARCH_ENABLED=true uv run --locked python -m scripts.smoke_course_local_vector`。脚本强制 Hugging Face 离线模式，检查 manifest chunk 数并将数据库建在临时目录；本地模型必须先按上面的准备命令下载。

在 backend `cwd` 使用隔离 Neo4j 凭据运行：

```bash
uv sync --locked
uv run --locked python -m unittest discover -s tests -v
uv run --locked python -m scripts.migrate
uv run --locked python -m scripts.seed_graph
uv run --locked python -m scripts.validate_course_content
uv run --locked python -m scripts.build_course_index
```

在 frontend `cwd` 运行：

```bash
npm ci
npm run test:unit
npm run build
CHROME_BIN='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' CARDIOATLAS_BASE_URL=http://127.0.0.1:5174 CARDIOATLAS_WEBGL_BACKEND=metal CARDIOATLAS_EVIDENCE_DIR=docs/evidence/course-demo/g0 npm run test:g0
CHROME_BIN='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' CARDIOATLAS_BASE_URL=http://127.0.0.1:5174 CARDIOATLAS_COURSE_EVIDENCE_DIR=../docs/evidence/course-demo COURSE_DEMO_HEADLESS=false COURSE_DEMO_GPU=true npm run test:course-demo-journey
```

当前机器没有 Docker CLI，因此未在 macOS 本机运行 Compose；Windows PowerShell start/stop 也未执行。GitHub Actions #34 已在干净 Ubuntu 环境实际运行 Shell 启停脚本和 Compose。它不替代 Windows PowerShell 验收，也不把 SwiftShader 结果当作目标 Mac 的 GPU 结果。
