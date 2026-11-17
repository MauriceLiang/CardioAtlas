# 内容数据

- `seeds/`：来源、事实、实体和关系；当前记录均为草稿，须完成人工审核后才能公开。
- `knowledge_chunks.jsonl`：23 条绑定 Statement、Entity 与 Source 的原创检索候选片段；当前均为 `draft`，不会进入 FTS5 索引。
- `scenes/`：1 个冠状动脉狭窄原理示意候选场景，当前为 `draft`。
- `teaching/`：3 个固定宣教候选专题，当前均为 `draft`。

运行时只索引/发布审核状态为 `approved` 且所有引用来源、事实、实体和视觉动作都有效的内容。候选内容的复核项见 `docs/evidence/content_review_summary.md` 与 `docs/evidence/content_review_log.csv`。不要录入真实病历、个人健康描述或未获许可的整篇资料。
