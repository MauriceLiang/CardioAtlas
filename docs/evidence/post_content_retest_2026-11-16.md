# CardioAtlas v1.3 内容扩展后复测结果

**执行日期：** 2026-11-16  
**环境：** macOS arm64；临时 Python 3.11.16 环境 `/private/tmp/cardioatlas-backend-venv`；Node 24.22.3 / npm 11.19.1；本机 Neo4j 2026.10.2 Community。  
**测试边界：** Neo4j 测试使用项目现有 `backend/.env` 在当前进程连接；没有把配置值写入日志或文档。集成测试会幂等导入当前 draft seed，不会清库、删节点或删关系。

## 变更后检查

| 检查 | 结果 | 实际结果 |
|---|---|---|
| 后端 unittest | **PASS：23/23** | 含真实 Neo4j 集成、重复导入、关系来源追踪、内容发布门禁、FTS5、问答安全与 evidence→statement 引用链 |
| Neo4j 一致性 | **PASS** | 23 Entity、7 Source、23 Statement、20 条领域关系；三个缺失关联计数均为 0 |
| OpenAPI 比对 | **PASS：19/19** | 已实现 API 操作与 `contracts/openapi.yaml` 一致 |
| 内容 schema 与引用 | **PASS** | 7 Source、23 Entity、23 Statement、20 Relation、23 KnowledgeChunk、1 Scene、3 Topic；合计 100 条，全为 draft，`publicationEligible=false` |
| FTS5 构建 | **PASS，空索引** | `approvedChunkCount=0`；`queryMode=lexical_only`；索引版本 `fts5-8975d851e15849d1`；向量索引未配置 |
| 前端类型检查/生产构建 | **PASS** | 1,632 个模块构建完成；产物写入 `/private/tmp/cardioatlas-frontend-dist`，未覆盖仓库 `frontend/dist/` |
| S1 图谱浏览器 smoke | **PASS** | Neo4j graph service 可用；公开目录/图谱为空；draft 深链返回 `CONTENT_NOT_APPROVED`；非法 depth 返回 422；无页面/服务错误 |
| S2 症状/机制/宣教浏览器 smoke | **PASS** | 3 个页面 API 200；1440px 桌面和 390px 移动视口无横向溢出、无页面错误；内容均为空态 |
| S3 助手浏览器 smoke | **PASS** | 无证据、急症、个人诊疗 3 个场景；API 均 200；1440/1366/390px 无横向溢出、无页面错误、无外部请求 |
| 机制图示浏览器 smoke | **PASS（mock fixture）** | healthy/plaque/narrowed/reduced-supply 四步交互通过；仅使用测试拦截数据，不公开或批准正式 draft 场景 |

## 执行方式

后端运行时和依赖安装在临时目录，未替换项目内断链的 `.venv`。测试进程从现有 `backend/.env` 读取 Neo4j 配置，然后运行：

```bash
/private/tmp/cardioatlas-backend-venv/bin/python - <<'PY'
import os
import unittest
from pathlib import Path
for line in Path('.env').read_text(encoding='utf-8').splitlines():
    line = line.strip()
    if line and not line.startswith('#') and '=' in line:
        key, value = line.split('=', 1)
        os.environ[key.strip()] = value.strip().strip('"').strip("'")
suite = unittest.defaultTestLoader.discover('tests')
result = unittest.TextTestRunner(verbosity=2).run(suite)
raise SystemExit(0 if result.wasSuccessful() else 1)
PY
```

一致性、契约、内容和索引检查分别执行 `python -m scripts.assert_consistency`、`python -m scripts.verify_openapi_contract`、`python -m scripts.validate_content`、`python -m scripts.build_index`；Neo4j 配置仅在需要连接的进程内加载。

前端构建：

```bash
npm run build -- --outDir /private/tmp/cardioatlas-frontend-dist
```

## 本轮新增的可复核产物

- [`content_baseline_validation.json`](content_baseline_validation.json)：校验状态、ID 引用、记录计数和审核状态。
- [`content_review_log.csv`](content_review_log.csv)：100 条逐条复核记录；审核人和日期字段留空，供真实审核人填写。
- [`content_review_summary.md`](content_review_summary.md)：复核范围和优先核验事项。
- [`s2-browser-results.json`](s2-browser-results.json)、[`s3-browser-results.json`](s3-browser-results.json)：当前页面空态、安全拦截和移动视口结果。
- [`s1-browser-results.json`](s1-browser-results.json)：目录/图谱空态、草稿访问门禁和非法参数检查。
- [`s4-mechanism-browser-results.json`](s4-mechanism-browser-results.json) 与 [`s4-mechanism-diagram-fixture.png`](s4-mechanism-diagram-fixture.png)：仅用于验证分步原理图组件的本地 fixture smoke。
- `data/knowledge_chunks.jsonl`：23 条带 Statement/Source/Entity 引用的原创候选检索片段。
- `data/scenes/coronary_stenosis.json` 与 `data/teaching/*.json`：1 个场景、3 个专题的 draft 候选。

## 限制与未验证项

- 测试的语料和图谱数据仍是草稿。FTS5 返回空结果符合审核门禁，不代表检索召回质量已验证。
- 本轮运行了局部浏览器 smoke；未完成完整主流程 E2E、A4 打印、无障碍、实际用户 U1–U5 或性能验收。机制图 smoke 使用 fixture，不能作为真实 approved 内容闭环证据。
- 没有真实医学/临床审核人记录；没有真实 LLM Provider 配置；没有 Chroma/Embedding。
- Docker 命令不可用，Compose Neo4j 版本未验证；本机 Neo4j 版本与 Compose 锁定版本不同。
- 前端 `ExploreView` chunk 为 597.17 kB，Vite 发出大 chunk 提示。后端有 Starlette 关于 `httpx` TestClient 的弃用提示。
- 本轮没有更改内容的审核状态，没有提交或推送 Git。
