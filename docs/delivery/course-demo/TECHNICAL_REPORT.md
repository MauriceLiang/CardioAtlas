# CardioAtlas v1.3 课程展示技术说明

## 1. 项目目标与范围

CardioAtlas 将心脏解剖定位、冠心病相关一般知识、知识图谱、离线检索和讲义打印整合为课程演示系统。交付范围以课程验收准则 C1–C6 为主。它不是医疗器械或临床服务，不采集真实患者输入，也不进行个人诊断、分诊、风险评分或治疗决策。

课程展示使用固定来源链接和项目原创概述。所有候选仍保持 `draft`，展示范围由 `data/demo/course_content_manifest.json` 显式限定；正式模式的 `approved` 门禁保持不变。课程演示不等同于医学审核、临床有效性研究或真实用户测试。

## 2. 功能需求

系统提供八个 P0 页面：

1. 首页交互模型与导航；
2. 3D 解剖探索、结构检索和网格定位；
3. 预设症状关联与来源；
4. 冠状动脉狭窄原理示意；
5. 实体目录、来源详情和跨页导航；
6. Neo4j 知识关系图；
7. FTS5 检索摘录、证据引用和安全拦截；
8. 固定讲解专题、通用/专业表达切换及 A4 打印。

## 3. 系统架构

```text
Vue 3 + TypeScript + Vite
        │ /api/v1
        ▼
FastAPI + Pydantic
   ├── Neo4j：Entity / Relation / Statement / Source
   ├── SQLite FTS5：课程内容索引（独立数据库文件）
   ├── 固定专题和原理场景 JSON
   └── Three.js：GLB 网格加载、结构显隐和定位
```

本机运行由 Neo4j Community、FastAPI 和 Vite 提供服务。服务只绑定本机回环地址；浏览器通过统一 `/api/v1` 契约访问后端。响应遵循 `{data, meta}` 或 `{error, meta}`，并包含 request ID。

## 4. 数据模型和隔离

- `Entity`：解剖结构、疾病主题、机制或表现；稳定 ID 在注册表维护。
- `Statement`：带来源 ID 的知识陈述。
- `Relation`：关联两个实体，并引用 Statement 和 Source。
- `KnowledgeChunk`：FTS5 检索段落，返回对应 Statement/Source 引用。
- `Scene` / `Topic`：原理示意步骤与固定讲解内容。
- `mesh_map.json`：仅配置实际 GLB 中存在的网格；实体存在不代表模型中有独立网格。

课程 mode 会按 manifest 限制 Source、Statement、Entity、Relation、Chunk、Scene、Topic 和 mesh 映射；正式模式不读取课程候选。课程 FTS5 文件为 `data/index/cardioatlas-demo.sqlite3`，与正式索引区分。关闭课程开关后，底层候选仍为 `draft`，正式查询继续遵守 `approved` 门禁。

## 5. 检索设计

FTS5 以中文双字词项和英文 token 构建索引。查询结果关联 `chunkId`、`statementIds`、`sourceId` 和来源 URL。LLM 默认为关闭；没有实际 LLM 调用时界面显示检索摘录，不标记为模型生成。急症和个人医疗请求经过安全意图分类，优先阻断一般问答生成。

## 6. 3D 模型

Three.js 加载独立 GLB 资产，并提供视角、缩放、选择、结构显隐、隔离和复位操作。课程 manifest 的网格名称必须在实际模型 manifest 中存在且 SHA-256 匹配。外观模型、房室分区模型和 HRA 细部定位模型用途不同；冠脉狭窄原理示意与参考解剖模型分开展示。

模型证据必须记录当前提交下的 renderer、加载时间、FPS、WebGL 上下文和重复操作结果。若为 SwiftShader，应明确写为软件渲染，不得当成 GPU 证据。

## 7. API 和安全边界

API 前缀为 `/api/v1`，包括健康检查、图谱/目录、症状关联、机制场景、检索解释、专题讲义、视觉 manifest 和图谱邻域/路径。禁止个人诊断、严重程度评分、疾病概率、自动处方、患者数据持久化和 LLM 自动写入正式图谱。用户界面不输入病史；急症提示使用“联系所在地急救服务”的地区中性表达。

## 8. 测试与交付证据

本次实测环境为 MacBook Pro M1 Pro、macOS 15.7.7、Chrome 158、Node 24.22.3/npm 11.19.1、Python 3.11.16/uv 0.13.9、Neo4j Community 2026.10.2。服务使用隔离的本机 Neo4j 数据目录。运行记录、原始 JSON、截图、录屏、PDF 和审查清单见 [`docs/evidence/course-demo/`](../../evidence/course-demo/)。本报告不宣称真实教师/患者用户研究或临床审核。

> 2026-12-01 最终成品更新：当前为 23 Source、26 Entity、87 Statement、23 Relation、51 Chunk（214 条 draft），后端 95 项测试通过，FTS5 + FAISS 混合检索、Neo4j 导入、QA 基线和真实课程旅程已验证。下表历史数值仅代表当次隔离复测，最终证据见 [`docs/evidence/final-product-2026-12-01/`](../../evidence/final-product-2026-12-01/)。

| 检查项 | 当前证据位置 | 状态 |
|---|---|---|
| 后端 unittest 与 Neo4j 隔离集成 | `backend-tests.log` | **45/45 通过**；包含正式模式 draft 门禁和显式课程预览集成 |
| 课程 manifest、来源链及 mesh 校验 | `content-validation.json`、`data-pipeline.log` | **通过**；100 条候选保持 `draft`，23 个课程 Chunk 构成独立 FTS5 索引 |
| 前端单测、类型检查与生产构建 | `frontend-tests.log` | **单测 3/3、typecheck/build 通过**；构建提示 `HeartCanvas` 分包超过 500 KB |
| 连续 UI 旅程与当前提交录屏 | `course-demo-journey.json`、`ui-journey/`、`video/` | **通过**；页面错误、控制台错误、失败请求和 HTTP 错误均为 0 |
| 当前 Mac 的硬件 3D/G0 | `g0/test-results/g0-browser-results.json`、`g0/screenshots/`、`g0/traces/g0-demo.webm` | **Metal renderer 通过**；60 FPS、真实画布拾取通过、10 轮重置材质计数稳定 |
| 六份 A4 PDF 尺寸与视觉检查 | `print/`、`print/pdf-visual-inspection.md` | **6/6 通过**；各 1 页、A4、来源与用途说明可读，页面渲染已逐份查看 |
| 2026-11-28 本机启动器改造回归 | `docs/evidence/course-demo/2026-11-28-native-startup/` | Shell 语法、帮助信息、后端/前端回归通过；本机 Neo4j/API/Web 完整启动因沙箱禁止 loopback socket 操作而未执行 |
| npm 开发依赖安全审计 | `npm-audit-production.json` 与 README 风险记录 | 生产依赖审计为 **0 项**；全依赖有 6 项 high，均来自构建期开发工具链的 `picomatch`，暂无非破坏性修复；项目当前以本机 Vite 启动，不构建 Nginx 运行镜像 |

## 9. 启动和恢复

教师确认本机 Neo4j 已运行且课程数据/索引已准备后，在 macOS/Linux/WSL 仓库根目录执行 `python3 scripts/start-course-demo.py`。启动器检查端口与依赖，并行启动 FastAPI 和 Vite、检查健康端点；不执行迁移、seed 或索引构建，也不会停止 Neo4j。按 `Ctrl+C` 同时停止 API 和网页。

新版一键启动器只连接已运行的本机 Neo4j，并同时启动 API 与 Vite；它不启动或写入数据库。脚本改造的命令、回归和未测项记录在 `docs/evidence/course-demo/2026-11-28-native-startup/`。该结果不替代目标展示机性能、课程连续旅程或六份讲义检查。

## 10. 模型许可与来源

模型文件 SHA-256、作者、许可证和上游 URL 见 [`data/assets/ATTRIBUTION.md`](../../../data/assets/ATTRIBUTION.md) 与 `data/assets/model_asset_manifest.json`。官方资料 URL 与摘要边界见 [`SOURCE_ATTRIBUTION.md`](SOURCE_ATTRIBUTION.md)。项目不复制第三方长文本、图片、Logo 或 PDF。

## 11. 限制

- 课程内容为一般知识教育，不是个人医疗意见。
- HRA 网格为静态男性参考模型，不包含患者病灶、心动周期或血流仿真。
- 原理动画仅概念示意，不计算狭窄百分比或实际血流。
- 课程内容保留 `draft` 状态；课程 allowlist 不代表正式发布或临床审核。
- 目标展示机性能与现场演示仍需按本次提交的证据重新验收。
- `npm audit` 的 6 项 high 来自 build/development dependency tree，涉及 ReDoS 风险的 `picomatch`；生产依赖审计为 0。课程运行使用本机 Vite 开发服务器，不构建静态站点运行镜像。依赖风险和未修复原因需随交付保留。
- 本次 FPS、内存和实际网格拾取证据只代表当前 M1 Pro/Chrome 测试环境；现场硬件或浏览器不同应重新测量。
- 任何未测项继续标记“未测”，不以本机手动运行冒充其他操作系统验收。
