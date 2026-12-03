# 20B 后端 16 个模块逐项实现与验收 Definition of Done

> 与 `11_后端模块总览与目录.md` 配套；下表是**后端 Agent 的逐模块任务单**，不能只建空目录/空类就声称 Done。表中方法签名是实现契约示意，实际代码需要提供类型、错误、测试和 OpenAPI。

| 模块 | 推荐公开方法/函数 | 依赖 | 异常路径及回退 | 必交单测/集成证据 |
|---|---|---|---|---|
| BE-01 配置 | `Settings.from_env()`, `validate_settings()` | `.env.example` | 缺必需 Neo4j 密码阻止相应服务启用；LLM 缺失仅禁 AI | 不可读密钥、无泄漏日志 |
| BE-02 路由 | `create_app()`, `register_exception_handlers()` | Pydantic + 服务容器 | 所有失败统一 `{error,meta}` | OpenAPI 差异、request ID、422 测试 |
| BE-03 Catalog | `list_entities`, `get_entity`, `get_source` | JSONL/Graph 数据 | deprecated/未找到→404；仅公开正式记录 | 中英文检索、分页、状态过滤 |
| BE-04 Symptom | `list_symptoms`, `associations(symptom_id)` | Graph/Catalog | 未审实体→404；Graph 503 保留静态说明 | 非特异关联、反向确诊被拒 |
| BE-05 Mechanism | `get_mechanism`, `get_scene_steps` | approved scene | 未知 scene→404，不输出定量医学数值 | 4 阶段有序、可回退 |
| BE-06 Visual | `get_manifest`, `validate_actions` | asset/scene map | mesh 不存在→diagram/none，不执行 | 伪 mesh、版本不符、action type |
| BE-07 Graph Repo | `find_entity`, `neighborhood`, `path` | Neo4j | 连接失败→明确 503；无路径→found=false | 方向/source/参数化 Cypher |
| BE-08 Graph Seed | `seed_graph`, `assert_consistency` | source/relation/statement JSONL | 引用悬空→导入失败 | 两次 seed 幂等、统计真实 |
| BE-09 Index Build | `validate_chunks`, `build_fts`, `build_vectors` | approved 文献片段 | 向量模型下载失败→明确状态 | 索引 hash、数量、chunkId 一致 |
| BE-10 Retrieval | `search(query, entity_ids, top_k)` | SQLite FTS5 + optional SQLite exact-vector | 单路失败仅单路降级、双路失败明确不足据 | BM25/vector/RRF、无证据 |
| BE-11 Safety | `classify(question)` | 本地规则/语句策略 | 急症问句→blocked、跳过 LLM | 胸痛当前/科普/否定句对照 |
| BE-12 Assistant | `explain()` | safety/graph/retrieval/llm/visual | 不足据→insufficient，LLM坏→degraded | 假引文/伪动作、拒答、超时 |
| BE-13 LLM Adapter | `generate_json(prompt,schema)` | OpenAI-compatible provider | 429/timeout/invalid JSON →业务降级 | Fake provider mock、取消、超时 |
| BE-14 Presentation | `list_topics`, `get_topic`, `get_handout` | approved fixed scripts | 未审或 source 缺失不发布 | 双语体同事实、A4 JSON、断网 |
| BE-15 Review | `validate_content`, `export_approved` | source/entity/relations | 未审数据不得通过 build gate | 来源/许可/占位符/状态机 |
| BE-16 Observability | `trace_request`, `health_snapshot` | 所有服务 | 错误仅给 requestId 不泄露堆栈 | 日志不包含原始问句、key |

## 完成时提交给前端 Agent 的数据

每个接口提交 1 个**真实运行**的成功 JSON、1 个边界/错误 JSON、对应 `curl` 命令、数据版本/commit、OpenAPI 生成文件，以及是否 `approved` 的来源说明；`VisualAction` 必须至少提供一个真正能在本地 GLB 中执行的动作或者明确只支持 diagram。纯假数据只可放在 `examples/`，不得通过接口假装是已导入 Neo4j 的事实。

## 模块级回归命令（开发 Agent 需按实际实现确定）

```bash
# 以下是建议目标命令，当前设计包不包含代码，不代表已执行成功
cd backend
pytest tests/unit -q
pytest tests/integration -q
python scripts/validate_content.py --content ../data/seeds
python scripts/seed_graph.py --content ../data/seeds --check-only
python scripts/build_index.py --content ../data/seeds --check-only
```

对应 `--check-only` 需由实现者真正支持；如果实现时采用其他 CLI 格式，应统一修改运行说明与 CI，不可只改脚本而留下无法运行的 README。
