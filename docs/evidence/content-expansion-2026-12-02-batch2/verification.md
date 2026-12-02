# 2026-12-02 内容扩充（第二批）

## 范围

- 新增 20 个实体：解剖 16、疾病 3、机制 1。
  - 解剖：三尖瓣、二尖瓣、肺动脉瓣、主动脉瓣、心内膜、心包、窦房结、房室结、心脏传导系统、上腔静脉、下腔静脉、肺动脉、肺静脉、心大静脉、心中静脉、心小静脉。
  - 疾病：变异型心绞痛、慢性冠脉综合征、冠状动脉微血管病变。
  - 机制：冠状动脉微血管功能障碍。
- 新增 24 条 Statement、22 条 Relation、9 个语料分节；由语料生成 9 个 KnowledgeChunk。
- 新增 20 篇百科文章和 4 个专题：心脏解剖基础、心脏瓣膜与血流路径、动脉粥样硬化与血栓形成、冠心病检查能看什么。
- 新增来源：`source.nhlbi_heart_beats`（NHLBI How the Heart Beats）；没有新增域名。
- 扩充后总量：24 Source、81 Entity、183 Statement、99 Relation、85 KnowledgeChunk、1 Scene、10 Topic。

## 实际执行与结果

| 命令 | 结果 |
|---|---|
| `python -m scripts.validate_content` | PASS；0 errors |
| `python -m scripts.validate_corpus` | PASS；0 errors |
| `python -m scripts.ingest_corpus --write` | PASS；新增 9 个 chunk，冲突 0 |
| `python -m scripts.validate_course_content` | PASS；manifest 闭包与百科覆盖通过 |
| `python -m scripts.seed_graph` | PASS；81 entities / 183 statements / 99 relations |
| `python -m scripts.assert_consistency` | PASS；缺失来源、证据链均为 0 |
| `python -m scripts.build_course_index` | PASS；FTS5 85 chunks |
| `python -m scripts.build_vector_index`（FAISS） | PASS；85 vectors |
| `python -m scripts.build_vector_index`（SQLite） | PASS；85 vectors |
| `python -m scripts.evaluate_retrieval` | PASS；FAISS/SQLite recall@5 = 1.0，MRR@10 = 0.894，安全意图 3/3 |
| 后端 unittest | 113 tests OK（3 项 Neo4j 集成按环境跳过） |
| 前端 `npm run test:unit` | 12/12 |
| 前端 `npm run build` | 类型检查与生产构建通过 |
| S6 可访问性冒烟 | 8 个路由通过；无 console error、无横向溢出 |
| 浏览器内容检查 | 目录 81 条；解剖筛选 31 条；主动脉瓣文章 2 节；专题 10 个；图谱 44 节点 / 56 关系；无 console error |

## 来源与边界

- 主要来源：NHLBI How the Heart Looks Like / How Blood Flows / How the Heart Beats、MedlinePlus Angina、NHLBI CHD Causes、MDPI JCM 综述。
- 所有新增记录保持 `draft`，`reviewer` 保持 `null`，未修改 `reviewStatusMutationAllowed`。
- 新增实体均为 `renderMode=none`；没有新增 GLB 或伪造 3D 映射。
- 不含诊断、严重程度评分、疾病概率、剂量、个人化运动/用药处方或手术适应证结论。
- 仍需要具备相应能力的真实人员完成医学内容核对；本证据不代表临床审核已完成。

## 未验证 / 限制

- 未做真实目标用户测试或临床有效性测试。
- NCBI Bookshelf 页面在本机网络下被 reCAPTCHA 拦截，因此本批没有从这 9 个已登记 NCBI 来源新增内容；新增解剖事实来自可访问的 NHLBI/MedlinePlus/MDPI 页面。
- 图谱扩展到 44 节点后默认视图仍较密集；已支持力导向布局和选中自动缩放。
- 目标设备 GPU、Metal 与长时性能未在本次内容批次中复测。
- 正式模式仍只发布 `approved`，因此正式 API 不会因本批 draft 内容而增加条目。
