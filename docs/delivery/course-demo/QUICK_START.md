# CardioAtlas 课程演示快速开始

## 项目用途

CardioAtlas 是软件工程课程中的心脏结构与冠心病相关知识演示系统。它用于一般知识学习和软件交互展示，不是医疗服务，不用于个人诊断、分诊或治疗决策。页面使用固定教学示例，请勿录入个人病历或健康信息。

课程数据由公开机构来源和项目原创概述组成。内容保留 `draft` 状态；课程 API 仅读取 `data/demo/course_content_manifest.json` 列出的来源链。正式模式仍只读取 `approved` 内容。

## 环境要求

- macOS、Windows 10/11 或现代 Linux 桌面系统。
- Docker Desktop 已安装并启动，且包含 Docker Compose 插件。
- 端口 `8080`、`8001`、`7474`、`7687` 可用。
- 首次启动需下载固定 Neo4j 镜像并构建项目镜像，请预留网络访问和磁盘空间。

使用 Compose 交付路径时，不要求老师单独安装 Node.js 或 Python。

## 启动

在仓库根目录运行对应命令：

```bash
# macOS / Linux
./scripts/start-course-demo.sh
```

```powershell
# Windows PowerShell
.\scripts\start-course-demo.ps1
```

首次启动会从 `.env.example` 生成根目录 `.env`，为 Neo4j 生成随机密码，并将新配置设为课程模式、默认关闭 LLM。若根目录已存在 `.env`，脚本保留其中密码、Key 和其他配置，只补缺少的课程变量；若现有课程开关不是 `true`，脚本会提示并退出，不会覆盖该文件。

根目录 `.env.example` 已预填 DeepSeek 的 OpenAI 兼容地址 `https://api.deepseek.com` 和模型 `deepseek-flash`。课程演示默认 `LLM_ENABLED=false`，不会调用外部模型。需要启用时，在本机 `.env` 中填入 `LLM_API_KEY`，然后显式设置 `LLM_ENABLED=true`。DeepSeek 思考模式由 `LLM_THINKING_MODE=enabled` 或 `LLM_THINKING_MODE=disabled` 选择，默认关闭。启用后，后端会将请求问题和检索证据发送给 DeepSeek；演示时只使用固定教学示例，不输入个人病史或健康信息。不要把真实 Key 写进仓库或提交到 Git。

启动脚本依次检查端口与 Docker、校验 Compose 配置、启动并等待服务、执行数据库迁移、幂等导入种子、校验课程内容、构建独立 FTS5 课程索引，再检查 API 和 Web。

## 访问和健康检查

- Web：<http://127.0.0.1:8080/>
- API 健康状态：<http://127.0.0.1:8001/api/v1/health>
- API 文档：<http://127.0.0.1:8001/api/v1/openapi.json>

健康接口的 `data.services.content` 应为 `course_demo`，`graph` 应为 `ok`，`retrieval` 应为 `ready`。如果启动脚本没有显示这三项通过，请按[故障排查](TROUBLESHOOTING.md)处理，不要继续把未完成的状态当作演示通过。

## 停止与重置

```bash
# macOS / Linux
./scripts/stop-course-demo.sh
```

```powershell
# Windows PowerShell
.\scripts\stop-course-demo.ps1
```

普通停止会停止容器，保留 Neo4j 数据卷和索引。重新启动可再次运行 start 脚本。

macOS/Linux 的重置命令会删除 Compose 数据卷中的 Neo4j 数据和 SQLite 索引，只有输入完整确认词 `DELETE_CARDIOATLAS_COURSE_DATA` 才会执行：

```bash
./scripts/reset-course-demo.sh
```

重置不会删除根目录 `.env` 或源码。不要把重置命令当作普通停止操作。

## 数据和隐私

- 课程 FTS5 索引位于 `data/index/cardioatlas-demo.sqlite3`，和正式模式索引分开。
- Neo4j 数据保留在 Compose 命名卷中。
- `.env` 只保存在本机，不要提交、截图或发送给他人。
- 系统不应接收真实患者资料；演示时只使用页面提供的固定教学问题和症状选项。

## 交付前核对

演示版本、最新运行证据、截图、六份 PDF 和逐项检查记录位于 [`docs/evidence/course-demo/`](../../evidence/course-demo/)。教师演示流程见 [`PRESENTATION_SCRIPT.md`](PRESENTATION_SCRIPT.md)。目标设备 GPU、现场录屏、六份 PDF 的实际视觉检查等结果只在对应证据文件确实存在时标记为通过。
