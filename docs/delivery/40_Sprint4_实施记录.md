# Sprint 4 实施记录：自动化回归与视口证据

**执行日期：** 2026-11-15  
**阶段状态：** 部分验证，未通过 Sprint 4 验收。自动化回归、契约、构建及所覆盖页面/视口通过；打印、全链路 E2E、干净环境复现和 U1–U5 人工可用性验证仍未完成。  
**范围说明：** 当前所有医学内容仍待审核，不能以空态冒充完整业务闭环。本记录只汇报实际运行的检查。

## 1. 任务与需求追踪

| 任务 / 追踪 | 实际结果 | 状态与限制 |
|---|---|---|
| S4-01 / FR-15、FR-18 / BE-16 / TC-003–012 | 后端 21 项单测通过，覆盖本机 Neo4j 集成、内容审核门禁、FTS5 fixture、安全拦截、无证据拒答与契约输入错误。OpenAPI 对比 19/19 操作通过。浏览器 smoke 覆盖 `/symptoms`、`/mechanism`、`/present`、`/assistant` 以及三类问答状态。 | 自动化覆盖通过；完整 E2E 主链、真实 LLM/断网、approved 内容、伪 citation/mesh 的端到端场景尚未运行。 |
| S4-02 / FR-01–18 / TC-014 | S2 smoke 验证症状/机制/宣教 API 及 390 px 无横向溢出；S3 smoke 验证 1440×900、1366×768、390 px、Enter 提交和 `prefers-reduced-motion` 环境，页面异常 0、外部请求 0。截图为实际 Playwright 运行产物。 | 未测试 approved 内容下 A4 打印、3D 持续帧率/显存及全部页面的鼠标/键盘可达性；不代表全站视觉验收。 |
| S4-03 / FR-17 / TC-014 U1–U5 | 未开展人工任务测试。 | 需要真实目标使用者执行并记录原始任务数据；不编造样本、完成率或改进率。 |
| S4-04 / FR-17 / TC-014 | 当前开发机的后端测试、前端构建与浏览器 smoke 可复现；交付记录和截图已保存。 | 未做 clean checkout/新环境/Compose Neo4j 5.26 复现；未制作课程报告成稿及演示视频。仓库没有 Git commit 基线，所有项目文件当前显示为未跟踪，故不能将当前目录描述为干净克隆。 |

## 2. 实际命令与结果

| 命令 / 操作 | 结果 |
|---|---|
| `uv run --env-file .env --locked python -m unittest discover -s tests -v`（`backend/`） | **PASS：21/21，0.394 秒**；Starlette 提示 `httpx` 测试客户端弃用。 |
| `uv run --locked python -m scripts.verify_openapi_contract`（`backend/`） | **PASS：19/19 个已实现 API 操作**，无未实现契约路径。 |
| `uv run --locked python -m scripts.build_index`（`backend/`） | **PASS：索引可重建**；`approvedChunkCount=0`、`queryMode=lexical_only`、`vectorIndex=not_configured`。 |
| `npm run build`（`frontend/`） | **PASS**：类型检查和 Vite production build 完成；`ExploreView` 597.17 kB、`GraphView` 440.60 kB 超过 500 kB chunk 提示阈值。 |
| `node scripts/s2-browser-smoke.mjs` | **PASS：2026-11-15T10:51:42Z**；3 个 API 返回 200、390 px 无溢出、页面异常 0。 |
| `node scripts/s3-browser-smoke.mjs` | **PASS：2026-11-15T10:51:40Z**；问答 API 200×3、外部请求 0、页面异常 0；1366/390 px 无溢出。 |
| `shasum -a 256 -c MANIFEST.sha256` | **PASS：159/159**；清单不含 `.git/`、本机运行缓存、临时视频抓取目录及清单自身。 |

## 3. 证据

- S2 页面截图与机器结果：[`s2-browser-results.json`](../evidence/s2-browser-results.json)、[`s2-symptoms.png`](../evidence/s2-symptoms.png)、[`s2-mechanism.png`](../evidence/s2-mechanism.png)、[`s2-present.png`](../evidence/s2-present.png)
- S3 页面截图与机器结果：[`s3-browser-results.json`](../evidence/s3-browser-results.json)、[`s3-assistant-insufficient-evidence.png`](../evidence/s3-assistant-insufficient-evidence.png)、[`s3-assistant-urgent-block.png`](../evidence/s3-assistant-urgent-block.png)、[`s3-assistant-1366.png`](../evidence/s3-assistant-1366.png)、[`s3-assistant-mobile.png`](../evidence/s3-assistant-mobile.png)

## 4. 验收结论与剩余事项

Sprint 4 的自动化子集已在当前机器通过；完整阶段未通过。应用当前状态仍为 `graph=ok`、`content=awaiting_review`、`retrieval=empty`、向量检索未配置、LLM disabled。G1 未通过，故 3D/症状/机制/图谱/RAG/宣教的医学内容闭环、性能与人工实用性均不能验收。后续需完成有资质审核、素材授权核验、真实目标用户 U1–U5、新环境复现、A4 打印和正式课程材料；不得将上述待办改写为已经完成。
