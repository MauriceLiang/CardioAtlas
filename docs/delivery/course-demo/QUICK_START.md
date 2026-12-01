# CardioAtlas 课程演示快速开始

## 项目用途

CardioAtlas 是软件工程课程中的心脏结构与冠心病相关知识演示系统。它用于一般知识学习和软件交互展示，不是医疗服务，不用于个人诊断、分诊或治疗决策。页面使用固定教学示例，请勿录入个人病历或健康信息。

课程数据由公开机构来源和项目原创概述组成。底层记录保留 `draft` 状态；课程 API 仅读取 `data/demo/course_content_manifest.json` 列出的来源链。正式模式仍只读取 `approved` 内容。

## 环境要求

- macOS、Linux 或 Windows WSL 终端。
- Python 3.11、[uv](https://docs.astral.sh/uv/)、Node.js 24、npm 11。
- 本机 Neo4j Community 已安装、初始化并启动，用户名通常为 `neo4j`，Bolt 地址为 `bolt://127.0.0.1:7687`；课程图谱数据与 FTS5 索引已准备。
- 本地端口 `8001`、`5174`、`7687` 可用。

启动命令不会管理 Neo4j；请先从 Neo4j Desktop 或本机服务启动数据库。

## 启动

在仓库根目录运行：

```bash
python3 scripts/start-course-demo.py
```

首次运行会从 `.env.example` 创建仅供本机使用的 `.env`，然后提示设置 `NEO4J_PASSWORD` 并重新运行。启动器只在本次进程中启用课程模式，不会覆盖已有 `.env` 设置。

启动器会检查工具版本和应用端口，同步 Python 依赖，并在缺少 Vite 时安装前端依赖，然后同时启动 API 与网页并检查健康状态。它不会启动 Neo4j，也不会对图谱、种子或检索索引执行写入。若课程图谱或索引尚未准备，请按[运维文档的首次数据准备步骤](../32_从零复现与部署运维.md#3-首次数据准备)准备一次。日志目录会在启动结果中显示；成功后会打开浏览器，按 `Ctrl+C` 同时停止 API 和网页。

无桌面浏览器时可以用 `CARDIOATLAS_OPEN_BROWSER=false python3 scripts/start-course-demo.py` 启动并只查看终端输出，也可加 `--no-browser`。

网页：<http://127.0.0.1:5174/>

API 健康状态：<http://127.0.0.1:8001/api/v1/health>
API 文档：<http://127.0.0.1:8001/api/v1/openapi.json>

健康接口的 `data.services.content` 应为 `course_demo`，`graph` 应为 `ok`，`retrieval` 应为 `ready`。若没有显示这些状态，请按[故障排查](TROUBLESHOOTING.md)处理。

## 手动启动

如果需要分开查看前后端日志，可在两个终端启动。先确认 Neo4j 已运行、课程图谱和索引已准备，并在仓库根目录 `.env` 配置 Neo4j 连接信息。常规启动不需要重复运行迁移、导入种子或重建索引；首次准备步骤见[运维文档](../32_从零复现与部署运维.md#3-首次数据准备)。

终端一：

```bash
cd backend
uv sync --locked
CARDIOATLAS_DEMO_MODE=true uv run --env-file ../.env --locked uvicorn app.main:app --host 127.0.0.1 --port 8001
```

终端二：

```bash
cd frontend
npm ci
npm run dev
```

## 可选：启用本地语义检索（FAISS / SQLite 回退）

课程默认使用 SQLite FTS5，不下载或加载 embedding 模型，也不请求 embedding 服务。若要演示本地语义检索，在 `.env` 中设置：

```env
VECTOR_SEARCH_ENABLED=true
VECTOR_BACKEND=faiss
```

然后准备固定模型并构建索引：

```bash
cd backend
uv run --env-file ../.env --locked python -m scripts.prepare_local_embedding_model
CARDIOATLAS_DEMO_MODE=true VECTOR_SEARCH_ENABLED=true VECTOR_BACKEND=faiss uv run --env-file ../.env --locked python -m scripts.build_index
CARDIOATLAS_DEMO_MODE=true VECTOR_SEARCH_ENABLED=true VECTOR_BACKEND=faiss uv run --env-file ../.env --locked python -m scripts.build_vector_index
```

首次准备会从锁定的公开 ONNX artifact 下载约 95 MB 模型并核验 SHA-256；模型保存在仓库内 Git 忽略的 `data/models/bge-small-zh-v1.5/`。服务只从本地文件推理。FAISS 不可用时自动回退 SQLite 精确 cosine；也可显式设置 `VECTOR_BACKEND=sqlite`。跳过此步骤时保持 `VECTOR_SEARCH_ENABLED=false`，课程仍可使用 FTS5。内容变化后需要重建 FTS 与向量索引，并重启后端；健康接口应显示 `vector_search=ready`、`vector_backend=faiss`。课程 manifest 中的 draft 状态不会因建索引而更改。

## 配置和数据

- `.env` 仅保存在本机，不要提交、截图或发送给他人。
- Neo4j 使用本机安装的数据目录；课程 FTS5 索引位于 `data/index/cardioatlas-demo.sqlite3`，与正式索引分开。
- LLM 默认关闭。启用远端 Provider 前，必须先配置合法 Key，并且只使用固定教学示例；不要输入个人病史或健康信息。
- 系统不应接收真实患者资料；演示时只使用页面提供的固定教学问题和症状选项。

## 交付前核对

当前演示证据、截图、六份 PDF 和逐项检查记录位于 [`docs/evidence/course-demo/`](../../evidence/course-demo/)。教师演示流程见 [`PRESENTATION_SCRIPT.md`](PRESENTATION_SCRIPT.md)。目标设备性能、连续浏览器旅程和六份 PDF 检查只在当前提交对应证据存在时标记为通过。
