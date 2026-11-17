# CardioAtlas v1.3 初始基线复跑结果

**执行日期：** 2026-11-16  
**性质：** 本轮实际运行记录，不是历史测试结果。  
**快照时点：** 内容扩展前；当时为 24 条 draft seed。当前状态与扩展后验证见 [`post_content_retest_2026-11-16.md`](post_content_retest_2026-11-16.md)。  
**环境：** macOS arm64；Python 3.11.16 临时环境；Node 24.22.3；npm 11.19.1；Neo4j 2026.10.2 Community。

## 结果

| 检查 | 结果 | 说明 |
|---|---|---|
| 后端 unittest | **PASS：21/21** | 含 Neo4j 真实集成、draft 发布门禁、FTS5、安全规则和 API 行为。集成测试重复幂等导入当前 draft seed；没有清库或删除数据。出现 Starlette `httpx` TestClient 弃用提示。 |
| OpenAPI 机器契约 | **PASS：19/19** | 已实现 API 操作与机器契约匹配；没有未实现的契约路径。 |
| 图谱一致性 | **PASS** | Neo4j 中 9 Entity、3 Source、6 Statement、6 领域关系；缺来源实体、缺来源 Statement、缺证据关系均为 0。 |
| 内容结构校验 | **PASS（仅结构）** | schema 和引用有效；24 条记录全部 `draft`，`publicationEligible=false`。该检查不代表医学内容已审核。 |
| FTS5 构建 | **PASS（空索引）** | 索引版本 `fts5-8975d851e15849d1`；approved chunk 为 0；模式为 `lexical_only`；向量索引未配置。 |
| 前端类型检查与生产构建 | **PASS** | 1632 个模块完成构建；输出写到 `/private/tmp/cardioatlas-frontend-dist`，未覆盖现有 `frontend/dist/`。`ExploreView` chunk 597.17 kB，触发 Vite 大 chunk 提示。 |
| Neo4j 连通性/版本 | **PASS** | 只读验证得到 `2026.10.2 Community`。 |

## 实际命令

后端 Python 运行时与依赖安装在 `/private/tmp/cardioatlas-backend-venv`。运行 unittest 的实际命令为：

```bash
UV_CACHE_DIR=/private/tmp/cardioatlas-uv-cache \
UV_PYTHON_INSTALL_DIR=/private/tmp/cardioatlas-python \
UV_PROJECT_ENVIRONMENT=/private/tmp/cardioatlas-backend-venv \
uv run --env-file .env --locked python -m unittest discover -s tests -v
```

同一临时环境中运行：

```bash
uv run --env-file .env --locked python -m scripts.assert_consistency
uv run --locked python -m scripts.verify_openapi_contract
uv run --locked python -m scripts.validate_content --output ../docs/evidence/content_baseline_validation.json
uv run --locked python -m scripts.build_index
```

前端构建：

```bash
npm run build -- --outDir /private/tmp/cardioatlas-frontend-dist
```

## 解释与限制

- `assert_consistency` 和 seed 集成均针对用户配置的本机 Neo4j；本机版本不是 `compose.yaml` 锁定的 Neo4j 5.26.33。
- FTS5 构建通过只说明空索引可以生成，不代表实际召回质量。
- 构建结果不代表全站 E2E、A4 打印、辅助技术、用户任务或真实 GPU 性能已通过。
- 此轮没有改动审核状态；任何医疗事实、症状关系、专题或 mesh 映射仍需真实人工核对。
