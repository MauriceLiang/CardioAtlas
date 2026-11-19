# 2026-11-19 课程交付实机复测

> 用途：记录本轮真实运行结果，供课程展示包复核。系统只作课堂软件演示，不是医疗服务；本轮没有患者资料、临床审核、教师演练或真实用户研究。

## 测试环境

- MacBook Pro M1 Pro，Chrome 158，视口 1440 × 900。
- 前端通过本机 Vite 5174 运行，后端为 FastAPI 8001。
- 图数据库为隔离的 Neo4j Community 2026.10.2，监听回环临时端口，数据、日志和密码仅放在 `/private/tmp/cardioatlas-course-neo4j-20261119`；没有连接或修改本机已有 Neo4j 数据目录。
- 课程旅程使用 `CARDIOATLAS_DEMO_MODE=true`、显式 manifest allowlist、LLM 关闭、FTS5 检索；本地向量检索另行启用并离线测试。
- 课程旅程浏览器使用 SwiftShader；G0 另使用 Apple M1 Pro Metal renderer 做硬件验证。

## 结果

- **课程功能旅程：PASS（覆盖 C2–C4）。** 真实课程 API 与 Neo4j 完成首页、症状来源、图谱、百科、3D 定位、四阶段机制示意、带证据的助手回答、急症拦截，以及 3 个专题 × 2 种受众的 6 份讲义。页面错误、控制台错误、失败请求和 HTTP 错误均为 0。结果见 [`course-demo-journey.json`](course-demo/course-demo-journey.json)，截图见 [`screenshots/`](course-demo/screenshots/)，自动浏览器录像见 [`course-demo-journey.webm`](course-demo/course-demo-journey.webm)。录像不是教师讲解或真人演练。
- **G0 实际模型验收：PASS。** Metal renderer 实测 60 FPS；模型文件 6,917,536 bytes，模型名清单 51 项；首页 ready 499 ms，模型 ready 881 ms，资产加载 52 ms。左冠脉列表选择、右冠脉画布拾取、旋转、10 轮重置、离开路由释放资源和重新进入均通过。结果见 [`g0-browser-results.json`](g0/g0-browser-results.json)、[`screenshots/`](g0/screenshots/) 和 [`g0-demo.webm`](g0/g0-demo.webm)。
- **讲义 PDF：6/6 PASS。** 均为 1 页 A4，包含参考来源和课程/非诊断说明。对 Poppler 渲染页逐份进行了视觉检查，未见裁切、重叠或空白页。PDF 在 [`print/`](course-demo/print/)，渲染图和页数检查在 [`print-preview/`](course-demo/print-preview/)。
- **恢复与可访问性回归：PASS。** 8 个页面深链刷新、首页历史导航、7 类暂时性故障重试、390 px 移动视口无横向溢出、可见控件键盘遍历、减少动态效果设置均通过；8 条注入 503 的预期浏览器提示被单独计数，非预期 console / JS 错误为 0。范围是基础可访问性检查，不是完整 WCAG 审计。结果见 [`s6-recovery-accessibility.json`](recovery/s6-recovery-accessibility.json)。
- **机制示意夹具：PASS。** 4 个步骤、来源卡、无外部请求和无页面错误均通过。修复了 S4 测试夹具漏 mock `/api/v1/health` 与 `/api/v1/mechanisms` 的问题；没有改生产组件。结果和截图见 [`mechanism/`](mechanism/)。
- **后端测试：51 项均有通过结果。** 无 Neo4j 配置的基线运行 51 项，其中 48 项通过、3 项按设计跳过；在隔离 Neo4j 上按预期模式另跑课程预览 1/1、正式模式图谱/审核门禁 2/2，均通过。日志见 [`backend/`](backend/)。
- **迁移、种子和数据校验：PASS。** Neo4j 初次迁移到 1.3.0，幂等导入 7 Source、23 Statement、23 Entity、20 Relation；73 条图记录仍为 `draft`。课程 manifest 校验共 100 个候选，仍全部为 `draft`，`reviewStatusMutationAllowed=false`。关系引用和来源链校验通过。
- **契约与前端：PASS。** OpenAPI 检查 19 个 operation、0 个未实现路径；Vue 类型检查、生产构建通过；前端单元测试 3/3 通过。本次生产构建仍提示 `HeartCanvas` 和 `GraphView` 分包超过 500 KB，见 [`frontend-build.log`](frontend/frontend-build.log)。
- **本地 embedding：PASS。** `BAAI/bge-small-zh-v1.5` 本地模型在离线模式为 23 个 allowlist chunk 建索引，FTS5 + 向量混合检索返回结果，embedding API 请求 0 次，ONNX 遥测关闭。运行摘要见 [`local-vector-smoke.log`](backend/local-vector-smoke.log)。

## C1–C6 Gate 状态

| Gate | 本轮状态 | 依据 / 待办 |
|---|---|---|
| C1 从零启动、健康检查、八页可访问 | **干净 Ubuntu CI 通过；本机 Mac 一键启动待处理** | 当前质量工作流的 `compose-smoke` 通过课程启停脚本、健康检查和命名卷备份恢复，`course-demo-browser` 通过八页旅程。用户已授权并开启 `.env` 的课程模式；此 Mac 没有 Docker CLI，因此仍不能在本机运行 Compose 启动器。 |
| C2 演示数据、Neo4j、FTS5、引用链和正式 draft 隔离 | **通过** | 使用隔离 Neo4j、真实迁移/seed、course preview 集成和 formal draft 门禁测试。 |
| C3 3D、症状、机制、百科、图谱、问答、专题可操作 | **通过** | 浏览器功能旅程、G0 Metal 验收和恢复/可访问性测试均通过。 |
| C4 预设旅程从选症状到打印 | **通过** | 实际 course journey 生成并视觉检查 6 份 A4 PDF。 |
| C5 当前分支 CI 与已知问题 | **通过（4/4 Job）** | [quality #44537934785](https://github.com/MauriceLiang/CardioAtlas/actions/runs/44537934785)，提交 `dc6daf3`：`backend-and-frontend`、`compose-smoke`、`course-demo-browser`、`browser-smoke` 全部通过。工作流有 Node.js 20 弃用提示，不影响结果。 |
| C6 报告、话术、证据和署名 | **材料已归档** | 现有 `docs/delivery/course-demo/` 文档和本目录实际运行证据可复核；不代表教师演练或临床审核。 |

## DeepSeek 配置核对

先使用用户提供的本机 `.env` 做固定公开课程问题的真实请求，没有显示、复制或保存 Key 值。最初发现 host 与 provider 不匹配后，用户明确授权只修正两项；当前 `.env` 已将课程模式设为开启，并将 DeepSeek host 设为官方 API 地址。API Key 值和文件权限未变。

- 修正前 provider 是 `deepseek`，但 `LLM_BASE_URL` 主机为 `api.openai.com`，原样请求 HTTP 401，应用按设计回退到 6 条检索摘录；历史脱敏响应见 [`deepseek-live-check.json`](api/deepseek-live-check.json)。
- 修正后用 `.env` 原配置真实调用 DeepSeek provider 成功，模型返回非空回答和 1 条引用；脱敏检查结果见 [`deepseek-env-postfix-check.json`](api/deepseek-env-postfix-check.json)。完整课程 API 之前也通过正确 DeepSeek host 得到 `answerMode=model`、6 条证据和 3 条通过校验的引用。
- 当前思考模式为 `disabled`。开关字段及 enabled/disabled 两种配置由 provider 单元测试覆盖。
- DeepSeek host 和课程模式开关已按授权修正。向量检索当前关闭；如需演示本地语义检索，再将 `VECTOR_SEARCH_ENABLED=true`，该模型离线 smoke 已通过。
- `.env` 未设置 `NEO4J_URI`；本机已有 Neo4j 进程使用不同认证信息，本轮没有尝试重置或修改它。完整旅程使用的是上文隔离临时 Neo4j。当前机器无 Docker CLI，因此未在本机验证 Compose 一键启停；本轮 GitHub Actions 的干净 Ubuntu Compose 与浏览器验收均通过，见父目录说明。

## 可复核输出

- 实际课程 API 健康和关键路由：[course-api-health.json](api/course-api-health.json)
- DeepSeek 脱敏诊断：[deepseek-live-check.json](api/deepseek-live-check.json)
- 课程数据 manifest 校验：[course-content-validation.log](backend/course-content-validation.log)
- OpenAPI 契约检查：[openapi-contract.log](backend/openapi-contract.log)
- 本地 embedding smoke：[local-vector-smoke.log](backend/local-vector-smoke.log)
- PDF 页数、尺寸和渲染列表：[inspection-summary.json](course-demo/print-preview/inspection-summary.json)
