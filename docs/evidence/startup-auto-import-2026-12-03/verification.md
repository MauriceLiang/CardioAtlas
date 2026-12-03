# 启动时自动导入正式资料验证

关联需求：`NFR-07`（依赖、Neo4j 初始化和索引重建可从干净环境复现）。

## 实现

`scripts/start-platform.py` 在启动 FastAPI 和 Vite 之前，依次校验语料来源链、正式内容、三维资产和 Neo4j 种子，迁移 Neo4j，幂等导入图谱，检查来源与关系完整性，并构建检索索引。任何步骤失败都会中止应用启动并报告错误。导入使用项目种子，不清空 Neo4j；现有同 ID 记录与正式种子内容冲突时会停止启动。

使用前须启动本机 Neo4j，并在仓库根目录 `.env` 配置连接信息。若 `.env` 不存在，启动器会从 `.env.example` 创建配置文件并提示填写密码；保存后再次启动即可完成自动导入。

## 实际验证结果

- 语料校验：14 个来源文档，结果 `PASS`。
- 正式内容校验：24 Source、81 Entity、198 Statement、105 Relation、92 KnowledgeChunk、1 Scene、45 条网格科普、81 篇百科、2 个网格映射；全部 `approved`，结果 `PASS`。
- Neo4j 导入：24 Source、81 Entity、198 Statement、105 Relation，结果 `PASS`。
- Neo4j 完整性：缺来源的 Entity、缺来源链接的 Statement、缺证据的 Relation 均为 0，结果 `PASS`。
- 检索索引：92 个正式 KnowledgeChunk，结果 `PASS`。
- 资产校验：GLB SHA-256 `738f4ef251728c2d52e9abb00191efa0e7d1f1b4079dc0a5451855130b49a946`，通过。
- 后端回归：112 项通过，3 项跳过。
- 前端单元测试：30/30 通过；生产构建通过。
- `git diff --check` 通过；仓库 SHA-256 manifest 校验 1445/1445 通过。

本轮初始化链路在项目配置的本机 Neo4j 上实际执行，包含重复导入，验证了幂等更新。未单独清空现有 Neo4j 来模拟空库；因此未以空库实测替代记录。

原始输出：

- [`startup-data-bootstrap.log`](startup-data-bootstrap.log)
- [`backend-tests.log`](backend-tests.log)
- [`frontend-unit-tests.log`](frontend-unit-tests.log)
- [`frontend-build.log`](frontend-build.log)
