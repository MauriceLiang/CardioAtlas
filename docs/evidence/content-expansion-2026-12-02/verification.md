# 2026-12-02 内容扩充（第一批）

## 范围

- 新增 35 个实体：疾病 6、机制 8、症状 7、危险因素 10、治疗方式 4。
- 新增 72 条 Statement、54 条 Relation、25 个语料分节；由语料生成 25 个 KnowledgeChunk。
- 新增 35 篇百科文章，覆盖全部新实体。
- 新增 3 个专题：心绞痛与心肌梗死、危险因素与预防、治疗方式概览。
- 扩充后总量：23 Source、61 Entity、159 Statement、77 Relation、76 KnowledgeChunk、1 Scene、6 Topic。

## 实际执行与结果

| 命令 | 结果 |
|---|---|
| `python -m scripts.validate_content` | PASS；0 errors |
| `python -m scripts.validate_corpus` | PASS；0 errors |
| `python -m scripts.ingest_corpus --write` | PASS；写入 25 个 chunk，冲突 0 |
| `python -m scripts.validate_course_content` | PASS；manifest 闭包与百科覆盖通过 |
| `python -m scripts.seed_graph` | PASS；61 entities / 159 statements / 77 relations |
| `python -m scripts.assert_consistency` | PASS；缺失来源、证据链均为 0 |
| `python -m scripts.build_course_index` | PASS；FTS5 76 chunks |
| `python -m scripts.build_vector_index`（FAISS） | PASS；76 vectors |
| `python -m scripts.build_vector_index`（SQLite 回退） | PASS；76 vectors |
| `python -m scripts.evaluate_retrieval` | PASS；FAISS/SQLite recall@5 = 1.0，MRR@10 = 0.894，安全意图 3/3 |
| 后端 unittest | 113 tests OK（3 项 Neo4j 集成按环境跳过） |
| 前端 `npm run test:unit` | 12/12 |
| 前端 `npm run build` | 类型检查与生产构建通过 |
| S6 可访问性冒烟 | 8 个路由通过；无 console error、无横向溢出 |
| 浏览器内容检查 | 知识目录 61 条；危险因素筛选 10 条；吸烟文章 2 节；图谱 42 节点 / 55 关系；无 console error |
| 专题与图谱交互检查 | 专题列表 6 个；新专题 4 步；选中图谱实体后自动缩放到 110% 并显示实体详情 |
| `shasum -a 256 -c MANIFEST.sha256` | PASS；全部条目哈希校验通过 |

## 来源与边界

- 仅复用已登记来源：NHLBI、MedlinePlus、AHA、MDPI 开放获取综述；没有新增域名或来源 URL。
- 所有新增记录保持 `draft`，`reviewer` 保持 `null`，未修改 `reviewStatusMutationAllowed`。
- 新增实体均为 `renderMode=none`，没有伪造 3D 网格映射。
- 不含诊断、严重程度评分、疾病概率、剂量、个人化运动/用药处方或手术适应证结论。
- 症状内容保留“非特异、需专业评估”的边界；治疗内容只介绍一般角色。
- 仍需要具备相应能力的真实人员完成医学内容核对；本证据不代表临床审核已完成。

## 批次状态

本次为第一批。相对约 3 倍目标（76 实体 / 257 陈述 / 156 chunk / 10 专题），当前为 61 / 159 / 76 / 6；第二批可继续补解剖（瓣膜、传导系统）、更多机制与疾病，以及更多专题。

## 未验证 / 限制

- 未做真实目标用户测试或临床有效性测试。
- 图谱扩展到 42 节点后默认视图较密集；已增加力导向布局，并在选中节点/关系时自动缩放聚焦，仍建议用列表浏览或缩放查看。
- 目标设备 GPU、Metal 与长时性能未在本次内容批次中复测。
- 新增内容全部为课程展示的 `draft`，正式模式仍只发布 `approved`，因此正式 API 不会因本次扩充而增加内容。
