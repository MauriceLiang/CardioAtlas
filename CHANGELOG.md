# CHANGELOG

## 1.3.1-formal-content — 2026-12-03

- 按项目所有者指示，将现有 Source、Entity、Statement、Relation、KnowledgeChunk、Scene、百科、网格科普、来源摘要、QA 案例和网格映射统一标记为正式数据；当前有效记录均为 `approved`。
- 移除 `CARDIOATLAS_DEMO_MODE`、课程 manifest allowlist、独立演示索引路径和相关后端分支；百科与网格科普迁入 `data/` 正式目录。
- 移除前端课程模式横幅与样式；统一健康状态为 `content=loaded`，百科 API 字段改为 `encyclopediaArticle`，启动入口改为 `scripts/start-platform.py`。
- 保留医学安全与许可边界；正式状态不代表医护审核或临床验证。该变更尚未执行测试或完整端到端浏览器旅程。

## 1.3.0-native-course-launcher — 2026-11-28

- 将课程演示入口改为 Python 脚本 `scripts/start-course-demo.py`，连接已运行的本机 Neo4j，一条命令并行启动 FastAPI 与 Vite，并检查服务健康状态；启动器不迁移或写入 Neo4j。
- 移除旧部署文件及配套启动、停止、备份和恢复脚本；快速开始、运维文档和 CI 数据库回归同步调整为本机运行方式，CI 固定校验 Neo4j Community 发行包 SHA-256 后启动。
- 更新 `.env.example` 的本机 Neo4j 配置；启动脚本使用 Python 标准库管理进程、健康检查与退出清理。

## 1.3.0-model-showcase-restoration — 2026-11-22

- 按用户澄清恢复 Realistic Human Heart 写实模型至首页和 3D 探索“整体外观”，首页恢复双栏模型门面、用途说明和来源/许可署名。
- 删除用户指出的 BodyParts3D 房室分区展示模型及其入口；HRA 51 网格继续负责细部解剖定位和同模型血流演示。
- 按 SHA-256 校验恢复资产，并更新统一模型清单、资产验证器、署名和当前交付记录。

## 1.3.0-model-retirement — 2026-11-21

- 按用户反馈移除仅有单一合并网格、不能用于结构定位或血流讲解的 Realistic Human Heart 展示资产。
- 首页与 3D 探索默认使用 HRA 51 网格解剖模型；BodyParts3D 房室分区模型保留为可选视图。
- 删除模型资产文件并同步更新模型清单、资产验证器、首页和切换入口、恢复测试、署名与当前交付说明。历史日期的模型核验记录仍保留为历史证据，不代表当前资产。
- 实际执行结果与剩余验收项见 `docs/evidence/model-retirement-2026-11-21.md`。

## 1.3.0-realistic-home-showcase — 2026-11-17

- 将用户提供的 Realistic Human Heart GLB 接入首页和 `/explore` 默认“写实外观”模式；加上可旋转模型、贴图/外观讲解、内部结构范围说明和 CC BY 4.0 署名链接。
- `/explore` 将写实模型与上一版 BodyParts3D 放在“外观展示”切换组，HRA 51 结构解剖定位作为独立入口；写实整体网格不做虚构的结构拾取，实体深链接仍进入 HRA。
- 模型切换时先保留当前模型，待新模型加载并通过 hash 检查后，以淡出/淡入和轻微缩放过渡；不把不同拓扑模型伪装成几何变形。
- 新增用户提供 GLB 的 hash、网格、材质和贴图核验记录；模型文件按原样复制，来源 metadata 标示 neshallads / Sketchfab / CC BY 4.0。
- 本地浏览器已确认首页模型、分组切换和写实外观到 HRA 解剖定位的淡入淡出；设备性能和用户教学效果仍待其他目标设备/用户检查。医学内容、HRA 映射审核状态未改变。

## 1.3.0-heart-model-upgrade — 2026-11-17

- 根据模型外观复核，将上一版 BodyParts3D 模型恢复为 `/explore` 默认展示；HRA 男性参考心脏与心脏血管保留在“解剖定位”模式。
- 新增“外观展示 / 解剖定位”模式切换，上一版不承担 HRA mesh 映射；带实体 ID 的深链接自动进入解剖定位模式。
- HRA 模式仍含 51 个结构，使用官方 crosswalk 标签和 ontology ID；可搜索、显隐、定位和隔离结构。模型来源、许可证、输入与输出 hash 记录在 manifest 和 attribution 文档。
- 两份资产 hash 与网格清单校验通过，前端类型检查通过；本轮双模式视觉验收尚未完成。Canvas 网格拾取和目标设备性能仍待复核；所有项目内 mesh 映射仍保持 draft。
- 增加“心内透视”控件以便观察腔内结构；类型检查与生产构建通过，透视视觉效果待目视复核。

## 1.3.0-model-selection-review — 2026-11-17

- 按上一版模型视觉更合适的复核意见，恢复 BodyParts3D 模型为默认外观展示，并保留 HRA 作为 51 结构解剖定位资产。
- 候选“Realistic Human Heart”已在方案中登记为下一候选；官方模型页标注 CC BY 4.0，但 CardioAtlas 尚未取得官方下载包，未集成或声称验收。
- 新增模式选择、深链接模式保持、外观资产完整性校验和展示失败后切换 HRA 的提示；模型方案和交付进度文档已同步。

## 1.3.0-content-pipeline-in-progress — 2026-11-16

- 扩展待审候选内容至 7 个来源、23 个 Entity、23 条 Statement、20 条 Relation、23 个 KnowledgeChunk、1 个 Scene 和 3 个 Topic；全部保持 `draft`。
- 增加跨种子、检索片段、场景、专题、视觉 mesh 与 canonical ID registry 的交叉校验；导出含 100 条内容候选的人工复核 CSV 和摘要，审核人/日期未填且未伪造审核结论。
- 检索和问答证据补充 `statementIds`；问答 API 返回证据片段、检索模式和索引版本。FTS5 只允许来源、Statement、实体及 chunk 均 approved 的证据入索引。
- 机制页增加分步骤冠脉狭窄静态原理图；未审核场景仍由 API 门禁隐藏。问答页显示实际命中证据片段。
- 内容扩展后后端测试 23/23、Neo4j 一致性、OpenAPI 19/19、内容引用校验、前端类型检查/生产构建及 S1/S2/S3 浏览器 smoke 通过；机制图 4 阶段使用 mock fixture 完成交互 smoke。无 approved chunk，真实内容 E2E、打印、用户任务和干净环境复现未完成。

## 1.3.0-sprint2-3-in-progress — 2026-11-15

- 增加审核场景与固定宣教内容目录、来源/事实/实体/视觉动作交叉门禁、专业/通用版投影、Teach-back 与 A4 打印数据路径；未录入或批准医学内容。
- 增加本机 SQLite FTS5 检索，仅索引 approved chunk 及 approved 来源/实体；默认空索引如实报告 `lexical_only`，没有向量模型或 Chroma。
- 新增 `/assistant` 页面及本地急症/个人医疗问题拦截。当前 LLM 保持 disabled；无证据时 `insufficient_evidence`，不向任何模型发送问句。
- 8 个 P0 路由可启动，19/19 API 操作通过机器契约比对。后端 21/21 测试、前端生产构建、症状/机制/宣教/助手桌面与窄屏浏览器 smoke 通过。
- 当前 24 条知识 seed 均为 draft，approved scene/topic/chunk 均为 0；Sprint 2/3/4 均未完成阶段验收。S4 自动化子集与视口证据记录在 `docs/delivery/40_Sprint4_实施记录.md`；U1–U5 人工任务、A4 打印、clean checkout 和内容主链仍未验收。实测细节见 `docs/delivery/38_Sprint2_实施记录.md`、`docs/delivery/39_Sprint3_实施记录.md` 与 `docs/delivery/40_Sprint4_实施记录.md`。

## 1.3.0-sprint1 — 2026-11-15

- 接入本机 Neo4j 来源图谱：canonical ID 校验、唯一约束、幂等 seed、来源追溯、一致性检查和审核状态过滤。
- 实现目录、来源、视觉清单和图谱 API；新增 Atlas/Graph 页、深链查询及草稿不公开状态。
- 增加 3 个 NHLBI 来源、6 条原创摘要、9 个实体及 6 条有向关系；所有 24 条来源/Statement/实体/关系记录保持 `draft`，等待医护审核。
- 本机 Neo4j 集成、API 契约、前端构建与浏览器回归结果见 `docs/delivery/37_Sprint1_实施记录.md`；Sprint 1 尚未整体通过阶段门。

## 1.3.0-sprint0 — 2026-11-15

- 建立 Vue 3/Three.js 前端、FastAPI/Pydantic 后端和锁定依赖基线；保留原始规格与 v1.2 归档。
- 引入已核验来源及 SHA-256 的 BodyParts3D 参考模型，实测 11 个 mesh，并记录 CC BY 4.0 署名与模型限制。
- 完成 `/api/v1/health` 统一 envelope、运行时机器契约、OpenAPI 健康接口比对和本地 3D 点选/旋转/重置/路由释放。
- G0 浏览器验证通过；具体命令、测试结果、截图、性能和未完成项见 `docs/delivery/36_Sprint0_G0实施记录.md`。

## 1.3.0-spec — 2026-11-14

- 将 v1.2 的“通用心脏解剖教学/健康宣教”收敛为**冠心病症状与供血机制交互可视化**，明确两类使用者：医学生与负责通用健康教育的医护人员。
- 保留基础 3D 探索、图谱、AI、百科及宣教工作台；**新增**症状交互 `/symptoms`、狭窄机制 `/mechanism`；旧血流导览移至 P1/专题复用。
- 采用“真实模型 + 独立原理示意”架构，禁止假造血管狭窄的患者特定三维定位或定量流量变化。
- 新增后端服务模块、数据库 Schema、OpenAPI、Graph-RAG 与安全策略、知识审核、完整任务与测试规格。
- `archive/v1.2/` 原样保留历史 9 文档，防止丢失旧设计意图；P0/P1 冲突以本版本为准。

## 1.2.0 — 历史版

- 医护讲解双语体、Teach-back、打印、实用性验证（详见 `archive/v1.2/`）。
