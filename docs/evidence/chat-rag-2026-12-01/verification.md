# CardioAtlas 智能问答改造验收记录

日期：2026-12-01

范围：依据用户提供的 `CardioAtlas_RAG_Upgrade` 方案改造课程演示版智能问答；遵守仓库 `AGENTS.md` 与现有 API、内容治理、安全契约。

## 变更

- 新增 `/api/v1/chat/sessions` 会话接口与 SSE 问答流，支持内存会话、客户端归属校验、幂等消息 ID、版本冲突检测、取消和失败重试。会话不写入数据库，服务重启或过期后清除；请求日志不记录问题正文。
- 将追问上下文整理与多查询检索接入现有词法/向量检索，并使用 RRF 合并结果。图谱证据只添加有已批准或课程 allowlist 知识块支撑的关系；图谱不可用时不伪造子图。
- 答案证据携带来源标题、核对日期、版本和许可说明。前端提供会话列表、流式状态、停止、重试、复制回答、引用面板、来源链接，以及受 allowlist 校验的知识/3D 跳转。
- 将消息正文移动端字号提高到 14px，扩大引用与发送控件；窄屏主导航改为从左侧开始横向滚动。
- 补齐 Chat API/OpenAPI 与 `ExplainResult` schema；保留 `meta.request_id` 和统一响应 envelope。
- 未导入升级包中的候选医学 seed、图片或视频。课程数据仍仅读取 `data/demo/course_content_manifest.json`；审核状态未变更。

## 执行结果

| 检查 | 命令 | 结果 |
|---|---|---|
| 后端测试 | `cd backend && PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v` | 74 项通过，3 项跳过（本机未配置 Neo4j 服务/凭据） |
| API 契约 | `cd backend && PYTHONPATH=. .venv/bin/python scripts/verify_openapi_contract.py` | PASS；27 个操作，0 个契约路径未实现 |
| 课程资料校验 | `cd backend && PYTHONPATH=. .venv/bin/python scripts/validate_course_content.py` | PASS；allowlist 共 109 个条目，`reviewStatusMutationAllowed=false`，109 个状态均为 `draft` |
| 前端构建 | `cd frontend && npm run build` | PASS；输出仍有 HeartCanvas 631 KB chunk 的体积提示 |
| 前端单测 | `cd frontend && npm run test:unit` | 6 项通过，0 失败 |
| 工作区差异 | `git diff --check` | PASS |

原始输出保存在本目录：`backend-tests.log`、`openapi-check.log`、`course-content-validation.log`、`frontend-build.log`、`frontend-unit-tests.log`。

## 浏览器核验

- 使用隔离的本机服务 `127.0.0.1:8002` 和前端 `127.0.0.1:5175`；`LLM_ENABLED=false`、`WEB_RETRIEVAL_ENABLED=false`、`RERANK_ENABLED=false`。浏览器期间没有调用外部大模型。
- 普通知识问题“心脏有哪四个腔？”检索到 5 条资料；追问“那血液怎么流动？”检索到 6 条资料。顶部引用按钮打开后显示最新一轮回答的证据；来源链接和来源元数据显示正常。
- 桌面截图 `assistant-followup-desktop.jpg` 为最终代码状态，1280×720。
- 移动截图 `assistant-followup-mobile.jpg` 为 390×844，记录了 14px 正文、12px 资料摘录与引用抽屉；该截图在最后一条全局窄屏导航对齐规则修改前拍摄，因此截图里的导航还显示旧的居中状态。改动后的导航规则通过前端构建，但没有在 390px 视口重新截图。
- 390×844 检查时页面无横向溢出；640×360 窄视口检查时页面宽度与视口相等。200% 浏览器缩放未验证：重载后浏览器 viewport 控件恢复为默认 1280×720，无法在该轮确认真实缩放行为。

## 发送故障复现与恢复

- 用户报告发送失败后，在 `127.0.0.1:5174/assistant` 复现到初始化错误“接口或资源不存在”，会话列表为 0，发送按钮因此禁用。
- `127.0.0.1:8001/api/v1/health` 显示课程模式健康，但 `GET /api/v1/chat/sessions` 返回 404。监听该端口的进程工作目录是本仓库的 `backend/`；它是在新增会话接口前启动的旧进程，健康检查本身没有检测问答路由是否为新版本。
- 按官方启动器重启前后端后，使用 `UV_CACHE_DIR=/private/tmp/cardioatlas-uv-cache LLM_ENABLED=false CARDIOATLAS_OPEN_BROWSER=false python3 scripts/start-course-demo.py --no-browser`，启动器的 FastAPI 与 Vite 健康检查均通过。`LLM_ENABLED=false` 仅覆盖本次进程环境，未修改 `.env`。
- 在浏览器实际点击示例问题“冠状动脉如何为心肌供血？”并发送；收到标注为“资料摘录”的课程检索回答，显示 6 条引用和知识链接，发送按钮恢复为空输入状态。测试问题仅发送到本机服务，未调用外部 LLM。

## 未覆盖项与风险

- 三项 Neo4j 集成测试因没有可用 Neo4j 服务和凭据而跳过；实际 Neo4j 查询未在本次本机检查中执行。
- 浏览器采用 LLM 关闭模式，未验证真实提供方生成/延迟；网页检索和 rerank 适配器当前未接入，健康信息与 UI 会明确报告 disabled/unavailable。
- 本次没有测量首屏性能，也没有验证实际 3D mesh 跳转；未以浏览器截图替代这些检查。
- `uv.lock` 已随 httpx 运行时依赖调整；离线锁文件检查因环境缺少 registry 包未能完成。后端测试使用现有 `.venv` 运行通过。
- 未进行真实用户测试、临床审核或临床应用验证。课程资料仍为 draft，不代表正式发布或临床审核。
