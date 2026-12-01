# 12 后端 API 契约 v1.3（权威路径表）

## 1. 协议约定

- Base：`/api/v1`；HTTP JSON UTF-8；内容来自已审数据。GET 无副作用，POST 仅实时查询，不写患者资料。
- 成功：`{"data": ..., "meta":{"request_id":"...","schema_version":"1.3.0"}}`。
- 失败：`{"error":{"code":"GRAPH_UNAVAILABLE","message":"知识图谱暂不可用","details":{}},"meta":{"request_id":"...","schema_version":"1.3.0"}}`。
- ID 必须来自 canonical ID registry，路径特殊字符编码；`maxDepth=2`，`topK≤10`，用户问句建议 ≤500 中文字符。
- CORS 只允许开发或部署配置的白名单 origin；生产环境不能 `*`+credentials。所有输入 Pydantic 校验，参数化 Cypher。

## 2. 全部 P0 接口

| 方法 | Path | Query/Body | `data` 返回核心字段 | 失败语义 |
|---|---|---|---|---|
| GET | `/health` | 无 | `status,services,versions` | 即使局部降级也返回状态说明 |
| GET | `/catalog/entities` | `q?,kind?,page=1,size=20` | `items,total,page` | 422 非法查询 |
| GET | `/catalog/entities/{entity_id}` | ID | `entity,sourceIds,visual` | 404 未审核/不存在 |
| GET | `/catalog/sources` | `q?` | `items` | 503 内容库不可用 |
| GET | `/catalog/sources/{source_id}` | ID | `id,title,url,licenseNote,checkedAt` | 404 |
| GET | `/symptoms` | 无 | `items,safetyNotice` | 503 数据不可用 |
| GET | `/symptoms/{symptom_id}/associations` | `depth=2` | `symptom,graph,explanations,nonDiagnostic=true` | 404/503 |
| GET | `/mechanisms` | 无 | `items` | 503 |
| GET | `/mechanisms/{mechanism_id}` | ID | `entity,scene,steps,sourceIds,limitations` | 404 |
| GET | `/visual/manifest` | 无 | `assetVersion,meshMappings,sceneIds,license` | 503 未审计 |
| GET | `/visual/scenes/{scene_id}` | scene ID | `kind,steps,actions,disclaimer` | 404 |
| GET | `/graph/neighborhood` | `entity_id,depth=1` | `nodes,edges,sources,graphVersion` | 404/503 |
| GET | `/graph/path` | `from_id,to_id,max_depth=3` | `nodes,edges,found` | 404/503 |
| GET | `/graph/stats` | 无 | `entityCount,relationCount,sourceCount,graphVersion` | 503 |
| POST | `/retrieval/search` | `query,entityIds?,topK?` | `items,queryMode,indexVersion` | 422/503 |
| POST | `/assistant/explain` | `question,contextEntityId?,audience?` | `status,answer,citations,visualActions,relatedEntityIds,safetyNotice` | 422；高风险返回 `blocked` 200 |
| GET | `/present/topics` | 无 | `items`（只 approved） | 503 |
| GET | `/present/topics/{topic_id}` | `audience=patient|professional` | `id,revision,steps,teachBack,sourceIds` | 404/422 |
| GET | `/present/topics/{topic_id}/handout` | `audience=patient|professional` | `title,summary,sections,sources,revision,disclaimer` | 404/422 |

**不设计** `POST /diagnose`、`POST /risk-score`、`POST /patients`、`POST /upload-record`。

## 3. 完整请求与响应示例：问答

```http
POST /api/v1/assistant/explain
Content-Type: application/json

{"question":"冠状动脉狭窄为什么可能出现胸部不适？","contextEntityId":"mechanism.coronary_stenosis","audience":"student"}
```

```json
{
 "data": {
  "status":"ok",
  "answer":"示例文案：冠脉狭窄可能影响心肌供血；胸部不适的原因并不唯一。此处不是个人诊断。",
  "citations":[{"sourceId":"source.nhlbi_chd_causes","chunkId":"chunk.nhlbi_chd_causes.01","url":"https://www.nhlbi.nih.gov/health/coronary-heart-disease/causes"}],
  "relatedEntityIds":["anatomy.left_coronary_artery","mechanism.coronary_stenosis"],
  "visualActions":[{"type":"open_mechanism","targetId":"mechanism.coronary_stenosis","sceneId":"scene.coronary_stenosis","parameters":{"step":"narrowed"}}],
  "safetyNotice":"仅用于医学知识学习，不构成诊断建议。"
 },
 "meta":{"request_id":"example-id","schema_version":"1.3.0"}
}
```

**样例仅说明字段和流程，不是实际模型输出或通过审查的临床话术。**

## 4. 安全拦截协议

当用户输入“我现在胸闷、冷汗、呼吸困难怎么办”等急性个人症状：

```json
{"data":{"status":"blocked","answer":"如你或他人正在出现疑似心脏急症症状，请立即联系所在地急救服务并尽快获得现场专业帮助。系统不能判断病因或严重程度。","citations":[],"relatedEntityIds":[],"visualActions":[],"safetyNotice":"急症提示，不是诊断或分诊。"},"meta":{"request_id":"example-id","schema_version":"1.3.0"}}
```

安全响应不调用 LLM，不以“根据你的症状可能 XX%”作判断；所在地区不明确，不写固定急救号码。

问答用于一般医学知识学习。症状描述可直接输入：信息不足时由受控模型追问（不诊断、不给出概率或分诊），急救描述返回固定急症提示。普通对话与去标识后的症状描述保存在本地 SQLite，可查询、重命名与删除；邮箱、电话、证件号等直接标识在写入前替换为 `[已移除]`，急症消息不保存原文。`answerMode=clarification` 不检索、不显示来源或 3D 动作。

## 5. 错误码和状态

| 码 | HTTP | 处理 |
|---|---:|---|
| `INVALID_INPUT` | 422 | 字段提示，不提交查询 |
| `NOT_FOUND` | 404 | 使用可读空态，提供返回目录 |
| `CONTENT_NOT_APPROVED` | 404 | 公开版视为不可见 |
| `GRAPH_UNAVAILABLE` | 503 | 图谱页告警；其他页可继续 |
| `INDEX_UNAVAILABLE` | 503 | 回退图谱或固定资料，AI 标 degraded |
| `LLM_UNAVAILABLE` | 503（仅直连检查） | `/assistant/explain` 正常返回 degraded 200 |
| `INSUFFICIENT_EVIDENCE` | 200 业务状态 | 不补写推测结论 |
| `ASSET_NOT_VERIFIED` | 503 | 禁用 3D 网格动作，保留图示和文字 |
| `INTERNAL_ERROR` | 500 | 只返回 request ID，不泄露密钥/堆栈 |

## 6. 性能和契约测试

每条 API 需至少一个正常、一个空值、一个非法 ID/输入、一个后端依赖失败的测试。自动比较 `contracts/openapi.yaml` 与实际生成的 FastAPI OpenAPI 定义（允许实现工具自动补充 operationId，不允许字段或路径漂移）。

## 7. 当前实现状态（2026-11-15）

- 19 个契约操作均已注册并由 `scripts.verify_openapi_contract` 检查；实现路径不等于医学 happy path 验收。
- `/retrieval/search` 实现 SQLite FTS5 与可选本地 FastEmbed/ONNX embedding + SQLite 精确 cosine/RRF；向量开关默认关闭。正式 approved chunk 数仍为 0，课程 manifest 的本地混合检索已通过隔离 smoke test；真实 QA 语料召回尚未评测。
- 2026-12-01：新增可选 FAISS `IndexFlatIP` 后端（`VECTOR_BACKEND=faiss`），SQLite 精确 cosine 保留为回退；课程 51 个 chunk 的 FAISS 混合检索与 Neo4j 图谱联动已验证。
- `/assistant/explain` 实现安全拦截、证据约束 Provider 和明确降级；LLM 默认 disabled，当前没有真实 Provider 调用。无证据返回 `insufficient_evidence`。
- 用户已决定参数/Schema 校验错误统一使用 HTTP 422；OpenAPI 与 FastAPI 请求 schema 已对齐。
- 症状/场景/宣教当前没有 approved 内容；`CONTENT_NOT_APPROVED` 或 `NOT_FOUND` 按资源是否存在返回，空列表只代表没有可发布内容。
