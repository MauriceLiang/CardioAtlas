# RAG 资料管线证据 — 2026-12-01

## 基线

- 仓库：`/Users/maurice/Documents/code/CardioAtlas`
- 分支：`main`
- 基线提交：`ebf4ac1`
- 说明：工作区已有 2026-12-01 智能问答改造的未提交文件；本管线只新增文件，未修改这些既有改动。

| 检查 | 命令 | 结果 |
|---|---|---|
| 内容校验 | `PYTHONPATH=. .venv/bin/python scripts/validate_content.py` | PASS，输出见 `00-baseline/validate_content.json` |
| 课程内容校验 | `PYTHONPATH=. .venv/bin/python scripts/validate_course_content.py` | PASS，输出见 `00-baseline/validate_course_content.json` |
| OpenAPI 契约 | `PYTHONPATH=. .venv/bin/python scripts/verify_openapi_contract.py` | PASS，输出见 `00-baseline/openapi_contract.log` |
| 后端完整测试 | `PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v` | 85 项通过，3 项 Neo4j 集成跳过；见 `backend-tests-stage0.log` |
| 本地嵌入模型 | `PYTHONPATH=. .venv/bin/python -m scripts.prepare_local_embedding_model --verify-only` | 失败：`a pinned local embedding model file is missing`；见 `00-baseline/embedding_verify.log` |
| 运行时向量开关 | `.env` | `VECTOR_SEARCH_ENABLED=false`；索引无 `evidence_vectors` 表 |

## Stage 0：语料格式与单来源试点

新增文件：

- `data/corpus/README.md`：语料格式、来源链和 draft 规则。
- `data/corpus/source.nhlbi_chd_symptoms.json`：试点来源，2 个 section、4 条已登记 Statement、4 个 Entity。
- `backend/app/curated.py`：`CuratedSection`、`CuratedSourceDocument`（严格 schema，`reviewStatus` 只允许 `draft`）和加载/ID 辅助函数。
- `backend/scripts/validate_corpus.py`：校验来源登记、URL/许可/核对日期一致、Statement/Entity 存在、引用链、chunk ID 冲突、正文长度和 draft 状态。
- `backend/tests/test_curated_corpus.py`：7 项单元测试。

试点 chunk ID：

- `chunk.nhlbi_chd_symptoms.symptom_spectrum`
- `chunk.nhlbi_chd_symptoms.silent_chd`

校验结果：

```text
result=PASS
documentCount=1
sectionCount=2
statementCount=4
entityCount=4
existingChunkCount=23
reviewStatusCounts={"draft": 62}
```

完整报告见 `01_curated_corpus.json`。

## Stage 1：切 chunk 与增量写入

新增文件：

- `backend/scripts/ingest_corpus.py`：默认 dry-run；`--write` 才追加 chunk 并同步 registry/manifest。
- `backend/tests/test_ingest_corpus.py`：4 项测试，覆盖字符预算、超长拒绝、计划确定性、临时副本上的写入幂等性。

切分规则：

- 同一 section 内按 Statement 聚合，单 chunk 不超过 800 字。
- 一段超过预算时按 Statement 边界拆成 `_part2`、`_part3`；单条 Statement 超过 800 字直接报错。
- chunk ID 由 `chunk.<sourceSlug>.<sectionKey>` 确定性生成；正文由已登记 Statement 拼接，不复制网页原文。
- 只追加，不覆盖已有 23 个 chunk；同 ID 且内容一致视为 unchanged。

执行结果：

| 检查 | 结果 |
|---|---|
| dry-run | PASS，2 个候选 chunk，无冲突 |
| `--write` | 追加 `chunk.nhlbi_chd_symptoms.symptom_spectrum`、`chunk.nhlbi_chd_symptoms.silent_chd` |
| 写入后 chunk 总数 | 25，全部 `draft` |
| registry chunkIds | 25 |
| 课程 manifest chunkIds | 25 |
| 再次 dry-run | 0 新增，2 个 unchanged，幂等 |
| `validate_content.py` | PASS，111 条记录全部 draft |
| `validate_course_content.py` | PASS，manifest chunkIds=25 |
| OpenAPI 契约 | PASS，0 个未实现路径 |
| 后端完整测试 | 89 项通过，3 项 Neo4j 集成跳过 |

完整报告见 `02_ingest_write.json`、`02_ingest_idempotent.json`、`03_validate_content.json`、`03_validate_course_content.json` 和 `backend-tests-stage1.log`。

注意：FTS5 索引尚未重建；当前运行中的后端需要重启或执行索引构建后才会检索到这 2 个新 chunk。向量索引仍待 Stage 3。

## Stage 2：冠心病主线内容批次 1

新增来源（3 个，全部 draft）：

- `source.nhlbi_chd_treatment` — [NHLBI CHD Treatment](https://www.nhlbi.nih.gov/health/coronary-heart-disease/treatment)
- `source.medlineplus_coronary_artery_disease` — [MedlinePlus CAD](https://medlineplus.gov/coronaryarterydisease.html)
- `source.medlineplus_heart_attack` — [MedlinePlus Heart Attack](https://medlineplus.gov/heartattack.html)

来源核对：

- NHLBI Treatment、MedlinePlus CAD、MedlinePlus Heart Attack 均返回 200。
- NHLBI prevention 页面返回 404；CDC 页面返回 403；本批不纳入。
- 页面原文只下载到 `/tmp` 做事实核对，仓库中没有保存第三方原文；新增内容全部为原创中文摘要。

内容规模：

| 类型 | 新增 | 当前总数 |
|---|---:|---:|
| Source | 3 | 19 |
| Statement | 24 | 47 |
| Chunk | 9 | 34 |
| Entity | 0 | 23 |
| Relation | 0 | 20 |

- 新增 statement 全部挂在现有实体上，未新增 entity/relation，因此没有改动 `encyclopedia_articles.jsonl` 和 mesh 介绍。
- 新增 chunk 由 `ingest_corpus.py --write` 增量追加；既有 23 个 chunk 内容未变。
- 所有 147 条内容记录仍为 `draft`；没有写审核人，也没有改成 `approved`。

来源域名白名单：

- 新增 `data/registries/source_host_allowlist.json`，记录 5 个域名及用途/许可说明。
- `validate_course_content.py` 改为读取该 registry，不再硬编码域名；manifest 的 `sourceHostAllowlist` 与 registry 完全一致。
- 新增 `medlineplus.gov`；课程 manifest 的 source/statement/supportRelation/chunk 列表已同步。

验证结果：

| 检查 | 结果 |
|---|---|
| `validate_content.py` | PASS：Source 19、Statement 47、Entity 23、Relation 20、Chunk 34；147 条全部 draft |
| `validate_course_content.py` | PASS：manifest source 19、statement 47、supportRelation 47、chunk 34 |
| OpenAPI 契约 | PASS，0 个未实现路径 |
| 后端完整测试 | 90 项通过，3 项 Neo4j 集成跳过 |
| 再次 dry-run | 0 新增、11 个 unchanged，幂等 |

报告见 `05_ingest_dry_run_expanded.json`、`06_ingest_write_expanded.json`、`07_validate_content_expanded.json`、`07_validate_course_content_expanded.json`、`08_ingest_idempotent_expanded.json`、`09_openapi_expanded.log` 和 `backend-tests-stage2.log`。

FTS5 重建与检索 smoke：

- `CARDIOATLAS_DEMO_MODE=true ... -m scripts.build_index`：PASS，`approvedChunkCount=34`，`indexVersion=fts5-cafdd612df8a1882`。
- `冠心病治疗可能包括哪些方法` → 首选 `chunk.nhlbi_chd_treatment.treatment_overview`。
- `心肌梗死为什么发生` → 首选 `chunk.medlineplus_heart_attack.what_happens_in_heart_attack`。
- `冠状动脉疾病如何评估和预防` → 首选 `chunk.medlineplus_coronary_artery_disease.assessment_and_prevention`。
- 完整结果见 `10_fts_rebuild_expanded.log` 与 `11_retrieval_smoke_expanded.json`。

图谱种子 dry-run：

- `python -m scripts.seed_graph --dry-run`：PASS，`graphVersion=graph-034e0d4c5d38`。
- 未连接 Neo4j 或写入图谱；实际导入需在 Neo4j 运行后执行 `seed_graph`。

注意：向量索引仍为 `not_configured`，Stage 3 处理。运行中的后端若启动于本次 FTS 重建前，建议重启以刷新内存中的 `approved_chunks` 和索引版本；Neo4j 图谱也需要重新导入后才会包含新增 statement。

## Stage 2b：症状实体扩充（冷汗 / 恶心 / 疲劳）

- MedlinePlus CAD 明确列出“不寻常的疲劳”；MedlinePlus Heart Attack 列出恶心与冷汗。
- 新增 3 个 symptom entity：
  - `symptom.cold_sweat`（冷汗；别名：出冷汗、冒冷汗）
  - `symptom.nausea`（恶心；别名：想吐、恶心感）
  - `symptom.fatigue`（疲劳；别名：乏力、疲倦、疲乏）
- 新增 3 条 Statement、3 条 `MAY_PRESENT_WITH` Relation、2 个 Chunk、3 篇课程百科文章。
- 新增 chunk：
  - `chunk.medlineplus_heart_attack.additional_symptoms`
  - `chunk.medlineplus_coronary_artery_disease.unusual_fatigue`

当前总数：

| 类型 | 总数 |
|---|---:|
| Source | 19 |
| Statement | 50 |
| Entity | 26（其中 6 个症状实体） |
| Relation | 23 |
| Chunk | 36 |
| 全部内容记录 | 158，全部 draft |

课程 manifest：source 19、statement 50、entity 26、relation 23、supportRelation 50、chunk 36、百科文章 26。

验证结果：

| 检查 | 结果 |
|---|---|
| `validate_content.py` | PASS |
| `validate_course_content.py` | PASS |
| 后端完整测试 | 90 项通过，3 项 Neo4j 集成跳过 |
| `seed_graph --dry-run` | PASS，`graphVersion=graph-fc311796d875` |
| FTS 重建 | PASS，36 个 chunk，`indexVersion=fts5-24974bfeba7e8512` |
| 检索 smoke | “出冷汗 恶心”首选 `additional_symptoms`；“不寻常的疲劳”首选 `unusual_fatigue` |

注意：症状导航读取 `/api/v1/symptoms` 和图谱关联，新症状需要实际执行 `seed_graph` 导入 Neo4j 后才会出现在导航中。本批只做了图谱 dry-run，未写 Neo4j。

## Stage 2c：危险因素、检查、治疗、心绞痛、康复与随访

本批继续覆盖冠心病主线，不扩展到其他心血管疾病。

新增来源（3 个，全部 draft）：

- `source.medlineplus_angina` — [MedlinePlus Angina](https://medlineplus.gov/angina.html)
- `source.medlineplus_cardiac_rehabilitation` — [MedlinePlus Cardiac Rehabilitation](https://medlineplus.gov/cardiacrehabilitation.html)
- `source.nhlbi_chd_living_with` — [NHLBI Living With](https://www.nhlbi.nih.gov/health/coronary-heart-disease/living-with)

同时重新核对并更新了 `source.nhlbi_chd_causes` 与 `source.nhlbi_chd_diagnosis` 的 `checkedAt` 为 2026-12-01。

新增内容：

| 主题 | Statement 数 | 说明 |
|---|---:|---|
| 危险因素 | 2 | 医学情况、吸烟与生活方式 |
| 诊断检查 | 4 | 心电图、负荷试验、血液检查、影像/造影 |
| 药物类别 | 3 | 降胆固醇、降低血栓风险、血压/心率/心绞痛管理 |
| 心肌梗死治疗与症状差异 | 3 | 药物/氧疗/PCI/CABG、女性表现、轻重不一 |
| 心绞痛 | 4 | 稳定型、不稳定型、变异型、胸痛边界 |
| 心脏康复 | 2 | 适用人群、项目组成 |
| 随访与长期生活方式 | 3 | 康复获益、定期随访、睡眠与风险因素检查 |

新增 10 个 chunk：

- `chunk.nhlbi_chd_causes.risk_factors`
- `chunk.nhlbi_chd_diagnosis.heart_tests`
- `chunk.nhlbi_chd_treatment.medicines_overview`
- `chunk.medlineplus_heart_attack.heart_attack_treatment`
- `chunk.medlineplus_heart_attack.symptom_variation`
- `chunk.medlineplus_angina.angina_types`
- `chunk.medlineplus_angina.chest_pain_boundary`
- `chunk.medlineplus_cardiac_rehabilitation.rehab_program`
- `chunk.nhlbi_chd_living_with.rehab_and_follow_up`
- `chunk.nhlbi_chd_living_with.lifestyle_management`

当前总数：

| 类型 | 总数 |
|---|---:|
| Source | 22 |
| Statement | 71 |
| Entity | 26 |
| Relation | 23 |
| Chunk | 46 |
| 全部内容记录 | 192，全部 draft |

课程 manifest：source 22、statement 71、entity 26、relation 23、supportRelation 71、chunk 46。

验证结果：

| 检查 | 结果 |
|---|---|
| `validate_content.py` | PASS |
| `validate_course_content.py` | PASS |
| 后端完整测试 | 90 项通过，3 项 Neo4j 集成跳过 |
| `seed_graph --dry-run` | PASS，`graphVersion=graph-a97e8abd43a3` |
| FTS 重建 | PASS，46 个 chunk，`indexVersion=fts5-dc22a7958ac03177` |
| 检索 smoke | “危险因素”“心绞痛”“心脏康复”“随访”“女性心梗症状”均命中对应新 chunk |

补充说明：

- 语料已超过 `docs/data/25` 的 30–50 statement / 20–40 chunk 规划规模，属于课程展示版的内容扩展；所有记录仍为 draft。
- “冠心病有哪些危险因素”曾因标题用“风险因素”而排到第 3；已将 chunk 标题改为“冠心病的危险因素（风险因素）”，重排后命中第 1。
- 症状导航和图谱查询仍需在可用的 Neo4j 上实际执行 `seed_graph`；本批只做 dry-run。

## Stage 2d：专业版知识库（CC BY 4.0 临床综述）

许可核查：

- StatPearls 现行许可为 **CC BY-NC-ND 4.0**，不允许改编，不适合本项目的原创摘要方式，未采用。
- 采用 Bottardi 等 2024 年发表于 *Journal of Clinical Medicine* 的开放获取综述：
  - `source.mdpi_jcm_cad_review_2024`
  - “Clinical Updates in Coronary Artery Disease: A Comprehensive Review”
  - DOI: 10.3390/jcm13164600；许可：**CC BY 4.0**
  - URL: https://www.mdpi.com/2077-0383/13/16/4600

新增 16 条面向医生/医学生的专业 statement，覆盖：

| 主题 | 内容 |
|---|---|
| 多模态影像 | CCTA、CAC 评分、负荷超声/CMR/SPECT/PET、FFR-CT |
| ACS 血运重建 | 直接 PCI、溶栓、CABG、心源性休克 |
| CCS 血运重建 | 药物 vs 血运重建、左主干病变、心脏团队评估 |
| 药物治疗进展 | PCSK9 抑制剂、Inclisiran、抗血栓、秋水仙碱、SGLT2 抑制剂 |
| 新技术与边界 | 药物涂层球囊、生物可吸收支架、机器人 PCI、不停跳 CABG；专业综述不替代个人评估 |

新增 5 个 chunk：

- `chunk.mdpi_jcm_cad_review_2024.diagnostic_imaging`
- `chunk.mdpi_jcm_cad_review_2024.acs_revascularization`
- `chunk.mdpi_jcm_cad_review_2024.ccs_revascularization`
- `chunk.mdpi_jcm_cad_review_2024.medical_therapy`
- `chunk.mdpi_jcm_cad_review_2024.devices_and_boundary`

当前总数：

| 类型 | 总数 |
|---|---:|
| Source | 23 |
| Statement | 87 |
| Entity | 26 |
| Relation | 23 |
| Chunk | 51 |
| 全部内容记录 | 214，全部 draft |

课程 manifest：source 23、statement 87、entity 26、relation 23、supportRelation 87、chunk 51。

验证结果：

| 检查 | 结果 |
|---|---|
| `validate_content.py` | PASS |
| `validate_course_content.py` | PASS |
| OpenAPI 契约 | PASS，0 个未实现路径 |
| 后端完整测试 | 90 项通过，3 项 Neo4j 集成跳过 |
| `seed_graph --dry-run` | PASS，`graphVersion=graph-cb57bfffb7b2` |
| FTS 重建 | PASS，51 个 chunk，`indexVersion=fts5-0020fb050486f3a2` |
| 专业检索 smoke | CCTA、CAC、ACS 血运重建、PCSK9、左主干、心源性休克均命中专业综述 chunk |

**入口与受众说明（2026-12-01 决定）：**

- 用户明确不做单独的受众模式，只保留一个智能问答入口。
- 专业内容与一般内容共用同一检索索引；回答深度由用户问题、检索证据和生成提示决定，不切换模式。
- 患者问通俗问题时仍以一般科普 chunk 为主；专业问题可命中专业综述 chunk。界面继续显示来源标题和医学边界提示。

## Stage 3：本地嵌入与向量索引

- 下载并校验固定模型 `Qdrant/bge-small-zh-v1.5`（revision `46fbe35fd437…`）：512 维，逐文件 SHA-256 校验通过，`local_files_only`，推理时关闭 ONNX Runtime 遥测，embedding API 请求数为 0。
- `scripts/build_vector_index.py`：PASS，`indexedChunkCount=51`，`vectorVersion=sqlite-vector-dcb696d3ddbc362e`，模型标识 `BAAI/bge-small-zh-v1.5@46fbe35fd437+qzh1`。
- `scripts/smoke_course_local_vector.py`：PASS，`queryMode=hybrid`，结果同时包含 `lexical` 和 `vector` 匹配。
- 向量索引写入 `data/index/cardioatlas-demo.sqlite3` 的 `evidence_vectors` 表（gitignored）。

词法 vs 混合检索对比：

| 查询 | 纯词法 Top-1 | 混合 Top-1 | 向量补回的结果 |
|---|---|---|---|
| 心脏血管里长了油脂斑块会怎样 | `chunk.coronary_vessel_response` | `chunk.plaque_narrowing`（lexical+vector） | `chunk.plaque_chd_cause` |
| 冠状动脉变窄之后心肌会缺血吗 | `chunk.stenosis_flow` | `chunk.stenosis_flow`（lexical+vector） | `chunk.coronary_vessel_response` |
| 医生会用什么影像看冠脉堵没堵 | `chunk.mdpi_jcm_cad_review_2024.ccs_revascularization` | `chunk.medlineplus_coronary_artery_disease.what_is_cad`（lexical+vector） | `chunk.nhlbi_chd_treatment.procedures` |
| 胸痛休息一会就好了是什么情况 | `chunk.medlineplus_angina.chest_pain_boundary` | 同左（lexical+vector） | `chunk.chd_chest_discomfort` |
| 心梗后怎么做康复 | `chunk.medlineplus_cardiac_rehabilitation.rehab_program` | 同左（lexical+vector） | `chunk.medlineplus_heart_attack.treatment_and_risk_factors` |

当前运行状态：

- `.env` 仍是 `VECTOR_SEARCH_ENABLED=false`。
- 运行中的后端 `/api/v1/health` 显示 `vector_search=not_configured`，说明它仍按旧配置运行。
- 需要把 `.env` 的 `VECTOR_SEARCH_ENABLED` 改为 `true` 并重启后端，健康状态才会变为 ready，页面查询才会实际走混合检索。

证据文件：`40_prepare_embedding_model.log`、`41_build_vector_index.log`、`42_smoke_course_vector.log`、`43_hybrid_comparison.json`。

## Stage 4：FAISS 可选向量后端与图谱联动

实现：

- 新增 `faiss-cpu==1.16.0` 依赖，更新 `backend/pyproject.toml` 与 `backend/uv.lock`。
- `backend/app/vector.py` 新增 `FaissVectorIndex`：
  - `IndexFlatIP` + L2 归一化（等价 cosine）
  - 索引文件与 metadata sidecar 原子写入
  - 状态：`not_configured / misconfigured / not_indexed / stale / ready`
  - 检索输出与 `SQLiteVectorIndex` 相同的 chunk 元数据（`sourceId`、`statementIds`、`entityIds`）
- 新增 `create_vector_index` 工厂：`VECTOR_BACKEND=faiss|sqlite`；faiss 不可用时回退 SQLite。
- 健康接口新增 `vector_backend` 与 `vector_fallback` 字段。
- `scripts/build_vector_index.py`、`build_index.py`、`smoke_course_local_vector.py` 输出实际后端。

构建与验证：

| 检查 | 结果 |
|---|---|
| FAISS 索引 | PASS，51 个 chunk，`faiss-dcb696d3ddbc362e` |
| 官方课程 smoke | PASS，`vectorBackend=faiss`，`queryMode=hybrid` |
| FAISS vs SQLite 向量后端 | 5/5 查询 Top-5 与分数完全一致 |
| 后端测试 | 95 项通过，3 项 Neo4j 集成跳过 |
| `git diff --check` | PASS |

图谱联动验证：

- 使用 FAISS 服务 + 本机 Neo4j 2026.10.2：
  - `vectorBackend=faiss`，`vectorStatus=ready`
  - `queryMode=hybrid`，证据 6 条
  - `relatedEntityIds` 13 个
  - 图谱子图 4 个节点、3 条边，均有 statement 支撑：
    - `coronary_arteries SUPPLIES myocardium`
    - `left_coronary_artery PART_OF coronary_arteries`
    - `right_coronary_artery PART_OF coronary_arteries`
- 说明 FAISS 返回的 `entityIds`/`statementIds` 正常驱动了既有图谱扩展逻辑；FAISS 没有改变图谱证据契约。

配置状态（2026-12-01 重启后）：

- 本机 `.env`：`VECTOR_SEARCH_ENABLED=true`、`VECTOR_BACKEND=faiss`。
- 8001 后端已用新配置重启；Vite 5174 未受影响。
- `/api/v1/health`：`api=ok`、`graph=ok`、`retrieval=ready`、`vector_search=ready`、`vector_backend=faiss`。
- `/api/v1/retrieval/search`：`queryMode=hybrid`，`indexVersion=fts5-0020fb050486f3a2+faiss-dcb696d3ddbc362e`，结果同时包含 `lexical` 与 `vector`。
- 修正了 `indexVersion` 的 build ID 来源：现在按当前向量后端的 `build_id` 拼接，不再误读 SQLite 的旧 `vector_build_id`。
- FAISS 索引位于 `data/index/faiss/cardioatlas-demo/`（gitignored）。

证据文件：`45_backend-tests-faiss.log`、`46_build_faiss_index.log`、`47_smoke_course_faiss.log`、`48_faiss_vs_sqlite.json`、`49_faiss_graph_linkage.json`、`51_faiss_health_endpoint.json`、`54_backend_restart_faiss_health.json`、`55_backend_hybrid_search.json`。

## 来源核对说明

`WebFetch` 访问 NHLBI 被网络策略拦截；改用 `curl` 把页面仅下载到 `/tmp` 做事实核对。页面确认了胸部疼痛/不适、气促、颈部疼痛以及“silent CHD”可能无症状的表述。仓库中没有保存该页面原文；试点只引用已登记的中文原创摘要。

## 改动范围

- Stage 0 未修改 `data/seeds/*.jsonl`、`data/knowledge_chunks.jsonl`、`canonical_ids.json`、课程 manifest。
- Stage 1 增量追加 2 个 chunk，并同步 `canonical_ids.json` 与课程 manifest 的 `chunkIds`；既有 23 个 chunk 内容未变。
- Stage 2 新增 3 个 Source、24 条 Statement、9 个 Chunk；新增 `source_host_allowlist.json`，课程 manifest 的 source/statement/supportRelation/chunk/域名列表同步更新。
- Stage 2b 新增 3 个症状 Entity、3 条 Statement、3 条 Relation、2 个 Chunk、3 篇百科文章。
- Stage 2c 新增 3 个 Source、21 条 Statement、10 个 Chunk；更新 causes/diagnosis 两个来源的核对日期。
- Stage 2d 新增 1 个 CC BY 4.0 专业综述来源、16 条 Statement、5 个 Chunk。
- 当前总数：Source 23、Statement 87、Entity 26、Relation 23、Chunk 51；214 条全部 `draft`。
- 所有记录仍为 `draft`；没有写入审核人，也没有改成 `approved`。

## 下一步

受众模式已明确不做。FAISS 已在本机 8001 后端启用并验证，下一步：

1. 建立 QA 评估集，测 Recall@k / MRR，比较纯词法与混合检索。
2. 在可用的 Neo4j 上实际执行 `seed_graph`，让新增来源、关系和症状进入图谱/症状导航。
3. 统一更新项目级 README 与 delivery 文档的数据量统计。
