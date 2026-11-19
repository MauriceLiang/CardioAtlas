# 课程演示故障排查

| 现象 | 检查方法 | 处理方式 |
|---|---|---|
| `docker` 未找到 | `docker --version`、`docker compose version` | 安装并启动 Docker Desktop，再重试。Windows/macOS 上确认 Docker 引擎已完成启动。 |
| Docker 服务不可用 | `docker info` | 启动 Docker Desktop；等待引擎就绪后再运行 start 脚本。 |
| 端口被占用 | macOS/Linux：`lsof -nP -iTCP:8080 -sTCP:LISTEN`；PowerShell：`Get-NetTCPConnection -LocalPort 8080 -State Listen`。其他端口为 8001、7474、7687。 | 确认占用进程后自行释放或修改部署端口。脚本不会结束未知进程。 |
| `.env` 课程模式不是 `true` | 查看 `.env` 中 `CARDIOATLAS_DEMO_MODE` | 脚本为保护已有配置会退出。确认用途后在本机手动将其设为 `true`，再重试。不要提交 `.env`。 |
| Neo4j 密码仍为示例值 | 查看 `.env` 中密码是否为空或保留示例占位值 | 在本机设置随机强密码。密码不会打印在启动输出中。 |
| Neo4j 容器不健康 | `docker compose ps -a`、`docker compose logs neo4j` | 检查 Docker 资源、密码和 7474/7687 端口；修复后再次运行 start。不要禁用 healthcheck 伪造通过。 |
| API 显示 `graph: unavailable` | `docker compose logs backend neo4j` | 等待 Neo4j 健康；确认 seed 和认证成功。需要时重新运行 `docker compose exec backend uv run --locked python -m scripts.seed_graph`。 |
| API 的 `content` 为 `invalid` | `docker compose logs backend`，执行内容校验 | 修复 JSON/ID/source/mesh manifest 的具体报错；不要更改 `draft` 状态来消除错误。 |
| API `retrieval` 不为 `ready` | 运行 `docker compose exec backend uv run --locked python -m scripts.build_course_index` | 检查课程 manifest 和 FTS5 支持，重新打开健康端点确认。 |
| 启用向量后启动索引失败 | 检查 `.env` 中 `VECTOR_SEARCH_ENABLED=true`，执行 `docker compose run --rm --no-deps backend uv run --locked python -m scripts.prepare_local_embedding_model` | 确认本地模型 SHA-256 校验通过；缺少文件时此命令会下载固定版本。否则将向量开关设回 `false`，课程仍可使用 FTS5。 |
| 容器启动时找不到模型文件 | 用 `docker compose config` 检查 backend 的 `local-embedding-model` 卷，再运行本地模型准备命令 | 模型运行时只从挂载卷加载，不请求 embedding API；不要把模型目录提交到 Git。 |
| Web 可访问但请求失败 | 查看浏览器 Network/Console、API health | 检查 8080/8001 端口、Web API 代理和 Compose 日志；重启相关容器前保存错误信息。 |
| 3D 模型空白 | 浏览器控制台、GLB 请求状态、WebGL renderer | 点击映射/模型重试；若 renderer 是 SwiftShader，仅记录为软件渲染兼容性。不要把它写作硬件 GPU 通过。 |
| 画布拾取失败 | 确认 `/explore` 使用“细部定位”并等资产 ready | 用结构列表选择验证清单和映射；列表选择不等于画布拾取已通过，需单独记录。 |
| 打印版面裁切 | 重新生成 PDF，检查页数、文字、来源和页脚 | 查看 `@media print` 样式和 A4 分页；保留修复前后文件及检查结果。 |

普通重启不会删除数据卷。只有明确需要清空本地演示数据库和索引时，才按 [快速开始](QUICK_START.md) 的 reset 命令和确认流程操作。
