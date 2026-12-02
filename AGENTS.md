# CardioAtlas 开发 Agent 执行协议

> **2026-11-18 课程交付范围更新**：本项目仅作课堂演示，不直接用于医疗服务。课程版执行范围为《CardioAtlas 课程展示版最终交付实施方案》及 `docs/delivery/44_课程展示版完整功能修复与Agent验收任务.md` 中的 C1–C6；旧的 G1/生产 Release Gate 仍用于记录正式发布风险，不再作为课程演示必须取得医生签字的条件。课程内容必须由 Agent 对照公开权威来源核对、使用原创概述并通过 manifest 校验；无需建立外部临床审批队列。**内容验收标准（项目所有者 2026-12-01 确认）**：来源为官方/权威机构（NIH/NHLBI、NLM/MedlinePlus、NCBI Bookshelf、AHA、AHRQ、同行评审开放获取期刊）且引用链完整、摘要为原创，即视为内容验收通过，见 `docs/evidence/final-product-2026-12-01/100_content_source_authority.md`。不得将 `draft` 偷改为 `approved`；演示数据与正式数据需要显式隔离并标注，医学安全与许可规则不变。Agent 必须实际修复、执行测试并记录证据，不能仅编写计划。

## 指令优先级与项目现状

1. **当前权威版本**：本包的 `docs/`、`contracts/` 与本文件；`archive/v1.2/` 仅参考历史意图，不能覆盖当前规范。
2. **课程版当前状态（2026-12-02）**：本包已有 Vue 前端、FastAPI 后端、Neo4j 图谱、3D 模型和 Sprint 0–4 证据。课程展示使用 `data/demo/course_content_manifest.json` 显式 allowlist；目前列出的数据仍全部为 `draft`，正式 API 仅发布 `approved` 内容。当前数据量为 24 个 Source、81 个 Entity、198 个 Statement、105 个 Relation、92 个 KnowledgeChunk、1 个 Scene，共 501 条候选。医学百科统一为知识目录，症状关联内嵌在条目详情；独立症状学习页与专题讲解页已按项目所有者决定移除。Neo4j 已导入当前课程语料；FAISS + SQLite 回退与 92 个 chunk 的混合检索已启用；QA 基线见 `docs/evidence/final-product-2026-12-01/qa-eval-final/`。智能问答为单一入口，症状追问与内嵌关联在同一窗口完成；对话持久化到本机 `data/chat/` SQLite，支持删除，直接标识入库前移除。课程签收以 C1–C6 实际证据为准；生产风险见 41–43，不与课程演示门槛混写。继续工作前核对源码与 Git 状态，保留现有代码、数据和用户改动。
3. 安全、版权、医学事实和内容审核优先于 UI 演示的炫酷程度；没有事实支持的动画标为“原理示意”。
4. **禁止**：临床诊断、医学严重程度评分、疾病概率、患者敏感数据上传、自动开药、直接依据症状给治疗决策、LLM 自动写入已发布图谱。本机对话库只保存去标识文本（邮箱、电话、证件号替换为 `[已移除]`，急症原文不保存），用户可随时删除；去标识后的症状描述可发送给已配置的模型服务用于检索与追问。
5. 不得宣称真实医护审核、真实用户测试、对照实验或临床应用已完成，除非提供对应记录。

## 任务启动顺序（硬门槛）

- G0：核验源码/模型许可证、sha256、实际 `meshNames`、浏览器拾取与首屏性能；提供审计日志和演示录像。
- G1（正式版）/课程内容校验：正式图谱只导入 `approved` 项；课程版则由 Agent 对照来源核对并仅发布 manifest allowlist 中的来源链完整资料，运行 Neo4j 导入、关系查询和 API 测试。课程版不要求医生/医学生签字，记录状态不得因此改变。
- G2：完成知识目录内的症状关联展示、狭窄剖面动画；不依赖 LLM。
- G3：混合 RAG、受控 LLM、紧急意图优先拦截、引用和视觉动作白名单；做失败降级。
- G4：补齐八个页面、真实端到端与可用性评测，出书稿和视频。

## 合并要求

每个 PR 至少包含：变更摘要、关联需求 `FR-xx`、关键截图/接口结果、真实执行命令、测试结果、回归风险、资料/资产署名变更。禁止以“已完成”代替验收证据。

## 统一契约（不得自行发明第二套）

- API 前缀：`/api/v1`；响应成功 `{data,meta}`，失败 `{error,meta}`；`meta.request_id` 必须有。
- ID：`anatomy.*`、`condition.*`、`mechanism.*`、`symptom.*`、`risk.*`、`treatment.*`、`topic.*`、`source.*`；**稳定 ID 只在数据清单集中维护**。
- 3D 与知识对象分离：**实体存在 ≠ GLB 存在其网格**。`renderMode=mesh|diagram|none`；不存在的网格不得偷偷替代。
- 数据治理：正式模式知识图谱仅导入 `approved` 项；显式课程模式仅读取 `data/demo/course_content_manifest.json` 中的 allowlist，不能自动扩大范围。`reviewedBy` 仅填写真实核对人员及资质描述；团队内部核对不得写“临床医生已审核”。
- 上线前冻结 `model_asset_manifest.json`、`mesh_map.json`、知识库 hash、关系集版本、来源清单；变更需重跑验收。
- 不在仓库存储 `.env`、API Key、个人健康输入或未经许可的医用图片。网页使用固定演示症状而非病史采集。

## 开发工作分工

后端 Agent：严格按 `docs/backend/11~20`、`docs/architecture/08` 和 `contracts/` 实现；前端 Agent：按 `docs/frontend/21~24` 实现；内容 Agent：按 `docs/data/25~27` 和 `docs/quality/30` 审核；测试 Agent：按 `docs/quality/28` 验证。

## 完成定义 DoD

- 启动步骤在全新环境实测通过；API、类型检查、图谱迁移、检索、8 个 P0 页面正常。
- E2E 通过指定症状路径、AI 与 KG 的证据引用链、3D 定位与 2D 原理动画。
- LLM 不可用时页面仍可用；急性症状输入优先显示急救信息且不生成诊断；任何引用 ID 或视觉 mesh 未通过校验时剔除。
- 最终 `docs/evidence/` 包含**实际运行**截图、性能、日志、版本/哈希、测试原始数据；未测项标记未测，不伪造。
- 最终交付提供 `README`、一键或分步脚本、锁文件、`.env.example`、明确许可证和归属说明。
- 课程版可直接交付老师的签收另须满足 `docs/delivery/course-demo/` 文档包与 `docs/evidence/course-demo/` 中对应 C1–C6 的真实截图、日志和性能结果；任何未测项标为未测。目标设备 GPU、连续浏览器旅程不可由旧证据替代。
