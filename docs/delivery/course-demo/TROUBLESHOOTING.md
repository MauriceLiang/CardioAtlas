# 课程演示故障排查

| 现象 | 检查方式 | 处理方法 |
|---|---|---|
| 启动器找不到 `uv`、`node` 或 `npm` | `command -v uv node npm` | 安装项目要求的本机工具；Node 需为 24.x，npm 需为 11.x。 |
| 根目录没有 `.env` | 重新运行 `python3 scripts/start-course-demo.py` | 启动器会生成模板。按提示将 `NEO4J_PASSWORD` 设置为本机 Neo4j 密码后重试。 |
| Neo4j Bolt 端口不可访问 | 检查 Neo4j Desktop/本机服务状态和 `.env` 中的 Bolt 地址 | 启动本机 Neo4j Community；启动脚本不会启动数据库。 |
| Neo4j 登录失败 | 核对 `.env` 的 `NEO4J_USERNAME`、`NEO4J_PASSWORD` 和本机 Neo4j 初始化设置 | 修正本机 `.env`，然后重新运行启动器。不要把密码发到聊天或提交到仓库。 |
| 端口 `8001` 或 `5174` 已占用 | `lsof -nP -iTCP:8001 -sTCP:LISTEN`、`lsof -nP -iTCP:5174 -sTCP:LISTEN` | 确认占用进程后自行停止。启动器不会结束未知进程。 |
| API 显示 `graph` 不可用 | 查看启动器输出的后端日志目录 | 检查 Neo4j 服务和账号配置。启动器不执行迁移或种子导入。 |
| API 的 `content` 为 `invalid` | 运行 `cd backend && uv run --env-file ../.env --locked python -m scripts.validate_course_content` | 按具体错误修复 manifest、ID、来源链或 mesh 映射；不要更改 `draft` 状态来消除错误。 |
| API 的 `retrieval` 不是 `ready` | 查看后端日志；检查课程索引状态 | 启动器不会构建索引。确认课程模式后，按运维文档的数据准备步骤构建课程索引。 |
| API 的 `vector_search` 不是 `ready` | `/api/v1/health` 的 `vector_search` / `vector_backend` / `vector_fallback` | 确认 `.env` 为 `VECTOR_SEARCH_ENABLED=true`、`VECTOR_BACKEND=faiss`；运行 `prepare_local_embedding_model`、`build_index`、`build_vector_index`；重启后端。模型缺失时保持向量关闭，FTS5 仍可用。 |
| `vector_backend` 显示 `sqlite` 而不是 `faiss` | 检查后端日志和 `faiss-cpu` 依赖 | 确认 `uv sync --locked` 已安装 `faiss-cpu`；FAISS 不可用时会自动回退 SQLite，这是预期降级。 |
| 向量状态为 `stale` 或 `not_indexed` | `vector_search` 状态、内容是否刚更新 | 内容或 FTS 版本变化后重建 `build_index` 与 `build_vector_index`，然后重启后端。 |
| 模型下载失败 | 网络与 `data/models/` | 可暂时保持 `VECTOR_SEARCH_ENABLED=false` 使用 FTS5；恢复网络后重新运行模型准备脚本。 |
| 网页打开但 API 请求失败 | 浏览器 Network/Console 与 `/api/v1/health` | 确认 API 在 `8001`、Vite 在 `5174` 正常运行；检查后端日志。 |
| 3D 不显示 | 浏览器控制台、WebGL 支持和模型资源请求 | 检查资产完整性与本机浏览器 WebGL；按页面提供的重试入口恢复。 |
| PDF 打印裁切 | 浏览器打印预览 | 确认使用 A4 纸张，并检查来源和用途说明是否完整。 |

启动脚本会在输出中给出本次 API、网页日志位置。停止服务时回到运行启动脚本的终端按 `Ctrl+C`；已运行的本机 Neo4j 保持运行。
