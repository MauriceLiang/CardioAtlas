# 正式资料恢复与应用复核 — 2026-12-03

## 故障原因

正式资料文件已经保留在仓库中，发布状态也已改为 `approved`；但本机 Neo4j 仍存着旧的 `draft` 状态。目录与详情 API 只返回 `approved` 项，因此医学百科显示 0 条，知识图谱节点详情也无法读取。磁盘上的百科和知识片段仍完整；问答页面保留的失败答复来自当时索引不可用的会话记录。

## 恢复结果

对本机 Neo4j `2026.10.2` 执行 `GraphRepository.seed(load_seed_data())`。导入前运行种子碰撞校验，核对现有记录的身份和内容；只同步种子中的发布状态并幂等合并，没有清库或删除。

恢复后 `assert_consistency()` 返回：81 个实体、24 个来源、198 条陈述、105 条领域关系；实体、陈述、关系均没有缺失来源或证据。215 条 `SUPPORTED_BY` 来源边全部为 `approved`。

| 资料 | 数量 | 核验状态 |
|---|---:|---|
| Source / Entity / Statement / Relation | 24 / 81 / 198 / 105 | Neo4j 与正式种子一致 |
| KnowledgeChunk | 92 | 已进入本机混合检索索引 |
| 医学百科条目 | 81 | 81 条均可解析且状态为 `approved` |
| 网格科普 | 45 | 45 条均为 `approved` |
| 原理示意场景 | 1 | 已保留 |
| 来源组织稿 / QA 案例 | 14 / 33 | 保留；QA 状态均为 `approved` |
| 冠脉网格映射 | 2 | 已保留 |

百科和网格科普从 `data/demo/` 移至 `data/`，内容记录数分别仍为 81 和 45。与变更前的 30 个 JSON/JSONL 文件逐项核对，未发现记录丢失；已删除的 `course_content_manifest.json` 是演示白名单配置，原 `examples/*.draft.jsonl` 中的 3 个实体 ID 和 3 个来源 ID 都已存在于正式种子，不含独有条目。核对结果见 [content-preservation-audit.json](content-preservation-audit.json) 和 [content-recovery-data-audit.json](content-recovery-data-audit.json)。

## 接口与页面复核

- 当前 `/api/v1/health` 返回 `graph=ok`、`retrieval=ready`、`vector_search=ready`，向量后端为 FAISS。
- 实际运行 API 返回知识目录 81 条；`anatomy.heart` 详情包含 5 个百科章节；图谱统计为 81 个实体、105 条领域关系、24 个来源。
- RAG 混合检索对一般知识问题返回 6 条证据；智能问答成功返回带 4 条引用的回答。
- `test_formal_content_api.py` 实际遍历全部 81 个实体详情，并检查来源、图谱、检索、问答和急症拦截，1 项集成测试通过。原始日志见 [content-recovery-api-test.log](content-recovery-api-test.log)。
- Safari 刷新后，医学百科显示 81 条和完整实体详情；知识图谱显示 81 个节点、105 条关系，选择“冠心病”节点可见摘要、40 条直接关系及 2 个来源；新建的一条一般知识问答成功返回回答和 3 条来源。既有会话未删除或改写；其中先前保存的失败答复继续作为历史记录保留。

本轮还将前端提示从“课程资料”统一改为正式知识资料表述，避免已移除的演示模式文案继续出现在界面。

## 执行验证

- 正式内容 Neo4j API 集成测试：1/1 通过，81 个详情端点全部返回百科内容。
- 前端单测：30/30 通过。
- 前端类型检查与生产构建：通过；仍有单个 500 KB 以上分包提示。
- 内容和引用链校验：627 条内容记录、2 条网格映射均为正式状态；14 份来源组织稿和 92 个 chunk 的引用链校验通过。结果见 [content-validation-current.json](content-validation-current.json) 和 [corpus-validation-current.json](corpus-validation-current.json)。
- 前端测试原始输出见 [content-recovery-frontend-unit.log](content-recovery-frontend-unit.log) 和 [content-recovery-frontend-build.log](content-recovery-frontend-build.log)。

`approved` 表示项目正式发布状态，不表示医生审核或临床验证。
