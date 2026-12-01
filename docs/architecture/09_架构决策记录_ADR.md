# 09 关键架构决策记录（ADR）

## ADR-001 课程项目而非临床系统

**决策**：只做一般性医学教育/宣教；不接入病例，不开发诊断或治疗建议。**理由**：教师评分核心是医学垂直需求、Graph+RAG+LLM 联动与复现，而非临床验证。**代价**：不能声称已用于患者决策。

## ADR-002 真实心脏 GLB 与示意狭窄分离

**决策**：真实心脏 GLB 的网格仅用于解剖定位；狭窄病理另外做 SVG/Canvas 交互剖面。**原因**：公开参考 GLB 不包含真实斑块或个体化狭窄几何；用贴图伪造会误导。**后果**：视觉需要清楚过渡并标注“原理示意”。

## ADR-003 新增症状教育入口但禁止诊断问卷

**决策**：症状作为预设知识节点，使用 `MAY_PRESENT_WITH` 的非特异关系，不能收集个人症状组合进行推断。**理由**：避免教育应用越界为诊断系统。

## ADR-004 Graph-RAG 双路检索、LLM 可替换（原始存储方案）

**决策**：Neo4j 真实关系 + SQLite FTS5 + Chroma 召回，LLM 只在证据足够后生成；source/action 双重校验；无 LLM 仍可用。**代价**：维护索引和实体映射；但有可验证的技术闭环。

**状态补充**：向量存储选择已由 ADR-009 更新为 SQLite 精确 cosine；本 ADR 的安全与双路检索边界仍有效。

## ADR-005 固定宣教内容先于实时生成

**决策**：P0 三个专题由人工审查与版本管理；讲解步骤固定，不直接从 LLM 输出。**价值**：真实讲解时不出现模型每次不同的医学事实。

## ADR-006 8 个页面而不是无限增加模块

**决策**：通过共用组件和数据底座做 8 个真实 P0 页面；不新增用户中心、患者管理、运营后台。**理由**：开发资源有限，视觉及教具使用价值优先。

## ADR-007 先接口与审核后 UI 批量开发

**决策**：先冻结 ID/Schema/API/安全规则，Sprint 0 核实模型，再做可交互页面。**触发变更**：实测模型无法正确拾取、许可冲突、实际依赖冲突，需出新 ADR；不得私自修改默契。

## ADR-008 内容不从外网实时抓取

**决策**：发布版使用本地审核后的事实短文和来源 URL；后台允许离线重建索引，不允许“抓网页即发布”，不将带有外部指令的文本当可信 prompt。
## ADR-009 小语料使用 SQLite 精确向量检索

- 日期：2026-11-17
- 状态：存储决策仍采纳；embedding 生成方式已由 ADR-010 替代
- 背景：v1.3 当前批准内容目标约 15–25 个知识片段，FTS5 已使用 SQLite；Chroma 会增加持久服务/依赖和部署维护面。
- 决策：向量存储及排序仍采用 SQLite 中的 exact cosine；仅正式模式的 approved 内容可被正式索引，课程模式遵循显式 manifest allowlist。embedding Provider 的旧决策由 ADR-010 取代。
- 运行边界：全量扫描适用于当前小语料，超过 1,000 条 approved chunk 或出现明显延迟时，迁移到 Chroma/专用 ANN 后端并保持 API 行为不变。
- 验证：原 Fake Embedding fixture 覆盖余弦排序、索引来源过滤、单路故障与 RRF；真实本地模型验证见 ADR-010。

## ADR-010 使用固定版本的本地中文 embedding 模型

- 日期：2026-11-19
- 状态：已采纳
- 背景：课堂演示希望语义检索不依赖外部 embedding Provider、API key 或运行时网络；候选语料规模较小，服务可在 CPU 上运行。
- 决策：采用 `BAAI/bge-small-zh-v1.5` 的固定 Qdrant ONNX artifact，通过 FastEmbed 在本地 CPU 推理。模型 revision、来源、MIT 许可、模型维度及每个运行文件的大小/SHA-256 记录在 `data/local_embedding_model_manifest.json`。短查询向量添加模型卡推荐的中文检索 instruction，文档片段保持原文；在 ORT 初始化前关闭 ONNX Runtime 遥测。缺少或损坏模型时走 FTS5 降级，不尝试远程 embedding 服务。`VECTOR_SEARCH_ENABLED` 默认关闭。
- 边界：首次显式准备模型需要网络下载约 95 MB artifact；下载完成后服务运行和推理可离线。本机/课程索引仍只读取正式 approved 内容或课程 manifest allowlist，绝不自动更改 `draft` 状态。DeepSeek `LLM_API_KEY` 只用于可选的聊天生成，不用于 embedding。
- 验证：2026-11-19 在 `HF_HUB_OFFLINE=1` 下完成 hash 校验和 512 维推理；临时 SQLite 中对课程 manifest 23 个 chunk 完成建索引与混合检索，API 请求数为 0。尚未完成经核对 QA 集的 Recall/MRR 评估，不能据此声称语义召回质量已验收。

## ADR-011 FAISS 可选向量后端

- 日期：2026-12-01
- 状态：已采纳
- 背景：课程语料已扩展到 51 个 chunk；用户要求优先使用 FAISS，同时保持图谱联动和 SQLite 回退。
- 决策：新增 `FaissVectorIndex`，使用 `IndexFlatIP` + L2 归一化（等价 cosine），索引与元数据 sidecar 原子写入；`VECTOR_BACKEND=faiss` 时启用，缺少 faiss 或索引不可用时回退 `SQLiteVectorIndex`。检索输出保持与 SQLite 相同的 chunk 元数据（`sourceId`、`statementIds`、`entityIds`），图谱扩展仍在检索后执行，FAISS 不改变图谱证据契约。
- 边界：FAISS 仍只读取正式 approved 内容或课程 manifest allowlist；不把 draft 写入正式索引；不嵌入图谱节点/边，不做 GraphRAG 联合训练。
- 验证：FAISS 与 SQLite 在 5 条课程查询上 Top-5 完全一致；Neo4j 联动验证得到 4 个节点、3 条有 statement 支撑的边；95 项后端测试通过。

## ADR-012 模糊个人症状由受控模型追问，不做个人推断

- 日期：2026-12-01
- 状态：已采纳
- 背景：固定澄清文案无法覆盖“我心脏难受”等口语化表达；用户要求由模型规范追问，而不是返回预设答案。此前该表达漏判为教育问题，先流式生成再回退，体验很差。
- 决策：个人症状且信息不足时返回 `answerMode=clarification`，由已配置的 OpenAI-compatible 模型流式生成 1–3 个追问；后端逐条校验问句数量、单问结构、问号结尾和禁用词（疾病结论、概率、剂量、分诊），校验失败或模型不可用时回退本地问题库。追问最多三轮，按已提供字段自适应，不重复已问字段；`不知道/没有`、只有数字或短语、追问中反问都会停止追问，追问中换话题按新问题处理。补足信息后只做本地证据检索，先回显识别到的特征，再按证据列出最多 4 个相关方向并附证据首句。
- 边界：追问不是诊断、分诊或治疗建议；不输出个人疾病概率；急症红旗在追问中不打断流程，但明确“现在/正在”的急症仍优先固定急救提示；不把 draft 内容升级为 approved。发送模型前删除邮箱、电话和证件号；会话只保存在当前服务进程内存和浏览器会话中。
- 验证：`docs/evidence/final-product-2026-12-01/91_model_clarification.json` 记录多轮模型追问、红旗不打断、不规范回答、追问中换话题、急症阻断和证据摘录；后端 113 项测试、assistant smoke SAFE-04/05 通过。
