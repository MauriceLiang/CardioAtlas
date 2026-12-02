# 2026-12-02 内容扩充（第三批）

## 范围

- 新增 15 条 Statement，覆盖预防饮食/活动/体重、吸烟/二手烟/饮酒/睡眠、随访与用药安全、戒烟获益、心理支持、心脏康复团队计划与生活质量。
- 新增 7 个语料分节，生成 7 个 KnowledgeChunk。
- 新增 2 个专题：心脏健康生活方式与预防、心脏康复的目标与组成。
- 扩写 4 篇高频百科：心脏（5 节）、冠状动脉（5 节）、心肌（5 节）、冠心病（6 节）。
- 不新增实体、关系或来源；避免为凑数量制造弱关系。
- 扩充后总量：24 Source、81 Entity、198 Statement、99 Relation、92 KnowledgeChunk、1 Scene、12 Topic。

## 实际执行与结果

| 命令 | 结果 |
|---|---|
| `python -m scripts.validate_content` | PASS；0 errors |
| `python -m scripts.validate_corpus` | PASS；0 errors |
| `python -m scripts.ingest_corpus --write` | PASS；新增 7 个 chunk，冲突 0 |
| `python -m scripts.validate_course_content` | PASS |
| `python -m scripts.seed_graph` | PASS；81 / 198 / 99 |
| `python -m scripts.assert_consistency` | PASS |
| `python -m scripts.build_course_index` | PASS；FTS5 92 chunks |
| `python -m scripts.build_vector_index`（FAISS / SQLite） | PASS；92 vectors |
| `python -m scripts.evaluate_retrieval` | PASS；FAISS/SQLite recall@5 = 1.0，MRR@10 = 0.894，安全意图 3/3 |
| 后端 unittest | 113 tests OK（3 项 Neo4j 集成按环境跳过） |
| 前端 `npm run test:unit` / `npm run build` | 12/12；构建通过 |
| S6 可访问性冒烟 | 8 个路由通过；无 console error、无横向溢出 |
| 浏览器内容检查 | 冠心病文章 6 节；心脏文章 5 节；专题 12 个；图谱 44 节点 / 56 关系；无 console error |

## S6 测试稳定性修正

重试后错误 `role=alert` 可能短暂残留，导致键盘遍历把即将消失的“重试”按钮计入可见控件。`s6-recovery-accessibility-smoke.mjs` 在键盘遍历前等待 alert 消失并短暂稳定；复查后所有 Graph 控件均可通过 Tab 到达。

## 来源与边界

- 来源：MedlinePlus Coronary Artery Disease、NHLBI Living With、MedlinePlus Cardiac Rehabilitation；均为已登记来源。
- 所有新增记录保持 `draft`，`reviewer` 为 `null`；未修改 `reviewStatusMutationAllowed`。
- 不含诊断、严重程度评分、疾病概率、剂量、个人化运动/用药处方或个人治疗计划。
- 生活方式建议明确标注“可能降低风险或延缓进展，但不能保证完全避免”。

## 未验证 / 限制

- 未做真实目标用户测试或临床有效性测试。
- 现有来源没有支持 3 倍目标中的全部新增陈述/chunk 数量；本批优先新增可逐条落到来源的预防/康复内容，没有为凑数扩写。相对 3 倍目标，实体 81/76、专题 12/10 已超过，陈述 198/257、chunk 92/156 仍低于目标。
- 目标设备 GPU、Metal 与长时性能未在本次内容批次中复测。
- 正式模式仍只发布 `approved`，因此正式 API 不会因本批 draft 内容增加条目。
