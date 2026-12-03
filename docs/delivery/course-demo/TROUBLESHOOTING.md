# 本机运行故障排查

当前正式运行说明见[从零复现与部署运维](../32_从零复现与部署运维.md)。

| 现象 | 检查方式 | 处理方法 |
|---|---|---|
| 找不到 `uv`、`node` 或 `npm` | `command -v uv node npm` | 安装 README 和锁文件要求的版本。 |
| Neo4j 不可访问 | 检查 Neo4j 服务和 `.env` | 确认本机 Neo4j 正在运行，URI、用户名、密码和数据库名正确。 |
| 端口 `8001` 或 `5174` 被占用 | 检查本机监听进程 | 确认占用进程后自行停止；启动器不会结束其他程序。 |
| API `content` 为 `invalid` | 运行 `python -m scripts.validate_content` | 按校验输出修复数据契约、来源链或视觉引用。 |
| API `retrieval` 未就绪 | 查看后端日志并运行 `python -m scripts.build_index` | 校验 JSONL 数据后重建 FTS5 索引，再重启后端。 |
| 本地向量检索不可用 | 检查模型文件和 `vector_backend` | 重新准备本地模型并运行 `python -m scripts.build_vector_index`；可先使用 FTS5。 |
| 模型或问答不可用 | 查看 API health 与后端日志 | LLM 默认关闭；平台仍应提供图谱、百科和本地检索内容。 |

正式数据状态不代表临床审核。不要将真实病史、个人联系方式或证件号输入平台。
