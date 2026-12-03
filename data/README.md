# 正式内容数据

本目录中的有效内容统一作为正式数据使用，记录状态为 `approved`；不设课程白名单、演示数据隔离或草稿发布流程。

- `seeds/`：来源、事实、实体和关系。
- `knowledge_chunks.jsonl`：92 条绑定 Statement、Entity 与 Source 的原创检索片段。
- `scenes/`：冠状动脉狭窄原理示意场景。
- `heart_mesh_education.jsonl`：基于 HRA `sourceConceptId` 的结构介绍。
- `encyclopedia_articles.jsonl`：按 `entityId` 映射的百科条目。
- `corpus/`：来源元数据与原创摘要的章节组织稿，可用确定性流程生成检索片段。
- `assets/mesh_map.json`：实体与 GLB 网格之间的映射。
- `qa/qa_cases.jsonl`：检索和安全场景评估条目。

正式发布状态不等于医护审核、临床验证或个体诊疗建议。运行时会校验来源、实体、陈述、场景及网格引用；内容仍受版权许可与医学安全边界约束。不要录入真实病历、个人健康描述或未经许可的整篇资料。
