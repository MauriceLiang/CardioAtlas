# 内容数据

- `seeds/`：来源、事实、实体和关系；当前记录均为草稿，须完成人工审核后才能公开。
- `knowledge_chunks.jsonl`：92 条绑定 Statement、Entity 与 Source 的原创检索候选片段；当前均为 `draft`，正式模式不会进入 FTS5 索引，课程模式使用独立索引。
- `scenes/`：1 个冠状动脉狭窄原理示意候选场景，当前为 `draft`。
- `teaching/`：12 个固定宣教候选专题，当前均为 `draft`。
- `demo/heart_mesh_education.jsonl`：课程演示中按 HRA `sourceConceptId` 映射的结构介绍。`course_content_manifest.json` 显式 allowlist 覆盖 51 个实际网格对应的全部唯一概念编号；介绍与来源记录均保持 `draft`，只在显式课程模式可见。
- `demo/encyclopedia_articles.jsonl`：课程演示百科中按 `entityId` 映射的解剖、疾病、机制、症状、危险因素和治疗介绍，逐条引用公开来源。文章仅覆盖课程 manifest allowlist 中的 81 个实体，并保持 `draft`；正式模式不会读取这些介绍。

运行时只索引/发布审核状态为 `approved` 且所有引用来源、事实、实体和视觉动作都有效的内容。候选内容的复核项见 `docs/evidence/content_review_summary.md` 与 `docs/evidence/content_review_log.csv`。不要录入真实病历、个人健康描述或未获许可的整篇资料。
