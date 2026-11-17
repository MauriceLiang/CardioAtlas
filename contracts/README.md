# 机器可读契约（设计阶段）

- `openapi.yaml`：19 个 P0 HTTP API 路径及请求参数、typed envelope、错误响应；**不是实际运行服务**。
- `entity.schema.json`：统一医学概念/结构实体。
- `relation.schema.json`：有来源、审核状态的 KG 关系。
- `visual_action.schema.json`：只允许安全的 3D/2D 联动动作。
- `explain_result.schema.json`：AI 结构化回答、引文和视觉动作。
- `topic.schema.json`：固定宣教专题与步骤。
- `scene_catalog.schema.json`：审核工作流中的原理示意场景记录；对外 API 使用 OpenAPI `SceneData` 投影。
- `knowledge_chunk.schema.json`：本地 FTS5/向量检索使用的来源可追溯知识片段。

实现时由后端生成 OpenAPI，与本契约做双向差异检查；前端通过生成的 TS 类型或对等 JSON Schema 使用相同字段，不得维护独立的第二套接口。任何新增字段和路径先修改 `docs/backend/12_API接口契约.md`、本契约及联动的测试。

**注意**：来源记录及问答示例均为 DRAFT，不能当作临床审查或真实运行结果。
