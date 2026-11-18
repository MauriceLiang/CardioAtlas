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

Compose 部署包含 Neo4j、FastAPI 和 Nginx 静态 Web。网络仅绑定本机回环地址；浏览器通过统一 `/api/v1` 契约访问后端。响应遵循 `{data, meta}` 或 `{error, meta}`，并包含 request ID。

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

本次实测环境为 MacBook Pro M1 Pro、macOS 15.7.7、Chrome 158、Node 24.22.3/npm 11.19.1、Python 3.11.16/uv 0.13.9、Neo4j Community 2026.10.2。服务使用隔离的临时 Neo4j 数据目录；Docker CLI 不可用，因此本机 Compose 冷启动未测。运行记录、原始 JSON、截图、录屏、PDF 和审查清单见 [`docs/evidence/course-demo/`](../../evidence/course-demo/)。本报告不宣称真实教师/患者用户研究或临床审核。

| 检查项 | 当前证据位置 | 状态 |
|---|---|---|
| 后端 unittest 与 Neo4j 隔离集成 | `backend-tests.log` | **45/45 通过**；包含正式模式 draft 门禁和显式课程预览集成 |
| 课程 manifest、来源链及 mesh 校验 | `content-validation.json`、`data-pipeline.log` | **通过**；100 条候选保持 `draft`，23 个课程 Chunk 构成独立 FTS5 索引 |
| 前端单测、类型检查与生产构建 | `frontend-tests.log` | **单测 3/3、typecheck/build 通过**；构建提示 `HeartCanvas` 分包超过 500 KB |
| 连续 UI 旅程与当前提交录屏 | `course-demo-journey.json`、`ui-journey/`、`video/` | **通过**；页面错误、控制台错误、失败请求和 HTTP 错误均为 0 |
| 当前 Mac 的硬件 3D/G0 | `g0/test-results/g0-browser-results.json`、`g0/screenshots/`、`g0/traces/g0-demo.webm` | **Metal renderer 通过**；60 FPS、真实画布拾取通过、10 轮重置材质计数稳定 |
| 六份 A4 PDF 尺寸与视觉检查 | `print/`、`print/pdf-visual-inspection.md` | **6/6 通过**；各 1 页、A4、来源与用途说明可读，页面渲染已逐份查看 |
| Docker Compose 冷启动与 Windows PowerShell | `docs/evidence/course-demo/README.md` | **未测**；本机缺少 Docker CLI，未安装 Windows/PowerShell 环境 |
| npm 开发依赖安全审计 | `npm-audit-production.json` 与 README 风险记录 | 生产依赖审计为 **0 项**；全依赖有 6 项 high，均来自构建期开发工具链的 `picomatch`，暂无非破坏性修复；不在最终 Nginx runtime image 中 |

## 9. 启动和恢复

教师使用 `scripts/start-course-demo.sh`（macOS/Linux）或 `scripts/start-course-demo.ps1`（Windows）启动；停止使用配对 stop 脚本。启动脚本保留已有 `.env`、不结束未知端口进程、执行迁移/seed/manifest 校验/课程索引构建并检查健康端点。重置仅提供 macOS/Linux 脚本，需完整确认词。

脚本已做 Bash 语法检查；Compose 启动命令因本机没有 Docker CLI 而未实测，PowerShell 文件也未在 Windows 上执行。教师快速开始页要求先准备 Docker Desktop 与 Compose，并明确失败时检查方式。已在目标 Mac 上以单独临时 Neo4j 服务启动 API 和 Vite 前端完成 C2–C4/G0 实测，这不能替代 Compose 脚本验收。

## 10. 模型许可与来源

模型文件 SHA-256、作者、许可证和上游 URL 见 [`data/assets/ATTRIBUTION.md`](../../../data/assets/ATTRIBUTION.md) 与 `data/assets/model_asset_manifest.json`。官方资料 URL 与摘要边界见 [`SOURCE_ATTRIBUTION.md`](SOURCE_ATTRIBUTION.md)。项目不复制第三方长文本、图片、Logo 或 PDF。

## 11. 限制

- 课程内容为一般知识教育，不是个人医疗意见。
- HRA 网格为静态男性参考模型，不包含患者病灶、心动周期或血流仿真。
- 原理动画仅概念示意，不计算狭窄百分比或实际血流。
- 课程内容保留 `draft` 状态；课程 allowlist 不代表正式发布或临床审核。
- Docker Compose 冷启动/停止、PowerShell 启动以及当前分支 GitHub Actions 仍需验收；仓库已有的历史 workflow 成绩不能当作本分支结果。
- `npm audit` 的 6 项 high 来自 build/development dependency tree，涉及 ReDoS 风险的 `picomatch`；生产依赖审计为 0，最终 Nginx 镜像只复制静态 `dist`。依赖风险和未修复原因需随交付保留。
- 本次 FPS、内存和实际网格拾取证据只代表当前 M1 Pro/Chrome 测试环境；现场硬件或浏览器不同应重新测量。
- 任何未测项继续标记“未测”，不以本机手动运行冒充跨平台或 Compose 验收。
