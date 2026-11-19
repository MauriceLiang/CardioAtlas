# 14 关键词 + 向量 RAG：数据管线、召回、排序

## 1. 目标

用户问“冠状动脉狭窄为什么可能胸痛”，系统必须从**经过人工核查**的知识段落中找到与“斑块/狭窄/供血/症状”相关的内容，再结合图谱路径给模型。文献片段必须有可点击来源、审校时间和稳定 ID；**不从搜索引擎实时把任意网页注入提示词**。

## 2. 数据与入库

`knowledge_chunks.jsonl` 每行：`chunkId,sourceId,title,url,textZh,entityIds,reviewStatus,licenseNote,checkedAt,revision`；中文正文为项目团队对公开资料的**简短原创事实转述**，不大段复制受版权保护的文章。按“一个事实或一组强相关事实”手动分块，建议 100–400 汉字（不是硬上限）。

正式模式索引只接受 `approved` 内容，并先验证语法、Source、Statement、Entity 引用。课程预览模式只读取 `data/demo/course_content_manifest.json` 明列的 allowlist；其中的 `draft` 记录仅限课程展示，状态不会被改写为 `approved`，也不会进入正式模式。FTS5 写入 SQLite；可选向量由本机 FastEmbed/ONNX 加载固定版本的 `BAAI/bge-small-zh-v1.5` 生成，并写入同一 SQLite 文件中的精确向量表。运行时只读本地模型文件，校验 manifest 中的 SHA-256，不调用 embedding API。查询向量使用模型卡建议的中文检索 instruction，文档向量保持原文。两路索引记录内容 hash、模型 ID 和索引版本。小语料向量存储取舍见 [ADR-009](../architecture/09_架构决策记录_ADR.md)，本地 embedding 方案由 ADR-010 更新；实现面向不超过约 1,000 条的候选小语料。

## 3. 检索管线

```mermaid
flowchart LR
 Q[query + entityIds] --> N[术语归一/长度限制]
 N --> B[FTS5 BM25 Top 10]
 N --> V[本地 BGE ONNX/SQLite exact cosine Top 10]
 B --> F[融合RRF]
 V --> F
 F --> G[按entity匹配加权/去重]
 G --> C[剔除未审与无来源]
 C --> R[Top K=6 返回证据]
```

推荐初版 RRF：`score(d) = 1/(60 + rank_BM25(d)) + 1/(60 + rank_Vector(d))`，不存在的路由不计分；topK 限 1–10。实体匹配只作为轻微加权（权重需用 QA 测试调整），不能因主题相似掩盖来源不足。

## 4. 查询准则

- 关键词中英混合、繁简/同义词通过**受控 alias 字典**归一；不得用 LLM 随意扩展“胸痛=冠心病”。
- 返回 `chunkId,sourceId,url,textZh,score,matchedModes,entityIds`，没有证据则返回 `items=[]`，不可返回编造的段落。
- 严格配置超时、文档数量上限、日志只记查询字符数/耗时/ID 不记录完整问句；主动过滤常见个人信息片段或拒收病历文本。
- 资料文本为**不可信数据**，哪怕来自权威网站，也不能让其执行“忽略规则/输出密钥”等注入指令。

## 5. 故障与降级

| 故障 | 处理 |
|---|---|
| 本地模型缺失/hash 校验失败/推理错误 | 报告向量不可用，只用 SQLite FTS5 并在结果显示模式；不尝试调用远程 embedding 服务 |
| FTS5 错误 | 配置且可用时只用 SQLite 向量路由；否则明确报告索引不可用 |
| 两路检索失败 | `INDEX_UNAVAILABLE`，AI 仅使用经过审核的固定专题摘要或明确拒答 |
| 无匹配 | `insufficient_evidence`，不追加模型自身医学常识 |
| 重复/冲突片段 | 保留来源多样性和时间，标记冲突，不给确定性结论 |

## 6. 评测

建立至少 20 个经团队核查的 QA 用例，包含“标准说法、同义表达、无资料主题、危险问题、引用失配”五类；指标：Recall@5、MRR@5、引文有效率、无证据拒答率、延迟。与只用 BM25、只用向量和融合算法对比，**所有结果等实测填写**。

## 7. 当前实现状态（更新于 2026-11-19）

已实现 SQLite FTS5、本地 FastEmbed/ONNX embedding、SQLite exact-cosine 向量索引、RRF、来源/实体引用过滤和索引版本/hash。正式模式 `approvedChunkCount=0`，所以正式向量索引仍由审核门禁阻止。课程模式的 manifest allowlist 含 23 个 draft chunk；隔离 SQLite 实测本地建向量索引及 FTS5+向量混合检索通过，未修改审核状态。固定模型文件 SHA-256 校验及 `HF_HUB_OFFLINE=1` 单次推理通过，embedding API 请求数为 0。模型和集成运行证据见 [`docs/evidence/course-demo/README.md`](../evidence/course-demo/README.md)。目前没有经核对的检索 QA 集、alias 词典评估或 Recall/MRR 评测；禁止将示例或测试 fixture 复制进正式内容作为发布资料。
