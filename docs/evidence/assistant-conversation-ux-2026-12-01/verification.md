# 智能问答页面改造验收

日期：2026-12-01
基线提交：`ebf4ac1d741ebaeaa9de2d2feb93d96d343ccc35`
页面与 API：本机课程演示服务 `http://127.0.0.1:5174`
浏览器：Playwright 驱动的 Google Chrome / HeadlessChrome 158；课程旅程的 WebGL 使用 SwiftShader。

本次改造只调整智能问答页面及其专用组件，并修正回归脚本与现有界面的交互假设。课程 allowlist、来源审核状态和医学边界均未改动。

## 实施内容

- 桌面默认变为可折叠会话栏 + 居中消息列，不再常驻空的资料侧栏；正文与输入共用 800px 阅读轴。AI 回答去掉卡片底色和重复身份装饰，用户问题用右侧气泡区分。
- 空会话、真实多轮问答、摘录模式、失败/停止/重试和安全提示统一在消息流与底部 composer 中呈现；Enter 发送、Shift+Enter 换行，并处理 IME composing/229。
- 来源、图谱与视觉动作严格绑定用户选择的会话和回答快照。详情按需出现；宽屏停靠、窄屏覆盖；Escape、焦点回归、滚动位置、会话本地草稿和侧栏折叠均已接入。
- 图谱使用本轮真实 subgraph 和允许实体，懒加载 Cytoscape，并保留文字关系列表；可视化跳转继续经过现有 mesh/scene allowlist 校验。
- SSE 正序事件过滤重复或过期序号；会话切换/新建/删除使用导航 epoch 和取消信号保护当前视图；标题重命名复用既有 API。
- `SourceList` 增加可选的安全外链模式，只允许 HTTP(S)，并使用 `noopener noreferrer`；其他调用方默认行为不变。
- 回归脚本已按当前图谱列表、结构搜索和专题版本控件的真实交互更新。

## 验证结果

| 检查 | 结果 | 原始证据 |
|---|---|---|
| `npm run build` | 通过，含 `vue-tsc` | [frontend-build.log](logs/frontend-build.log) |
| `npm run test:unit` | 9/9 通过 | [frontend-unit.log](logs/frontend-unit.log) |
| 智能问答真实本地后端浏览器烟测 | 通过；含 CH-01–05、SAFE-01、来源/图谱、历史引用、会话滚动与 IME 模拟 | [assistant-chat-smoke.json](assistant-chat-smoke.json) |
| 视口与布局 | 1440×900、1280×720、1024×768、640×360、390×844 无横向溢出；桌面消息列与 composer 同轴 | [桌面空状态](desktop-empty.png)、[桌面回答](desktop-answer.png)、[移动端回答](mobile-answer-390x844.png)、[移动端图谱](mobile-graph-390x844.png) |
| 工作区导航回归 | 通过；其脚本标注为 fixture-only | [workspace-navigation.json](workspaces/test-results/workspace-navigation.json) |
| 恢复与基础无障碍回归 | 通过；含注入瞬时失败后重试、键盘遍历、reduced motion 与 390px 路由检查 | [s6-recovery-accessibility.json](recovery/test-results/s6-recovery-accessibility.json) |
| 后端单测 | 74 通过，3 跳过（需独立 Neo4j 服务的集成项） | [backend-unit.log](logs/backend-unit.log) |
| OpenAPI 契约 | 27 个操作通过 | [openapi-contract.log](logs/openapi-contract.log) |
| 课程内容清单 | 校验通过；109 条候选仍为 draft，未修改状态 | [course-content-manifest.log](logs/course-content-manifest.log) |
| 完整课程旅程浏览器回归 | 所有流程步骤通过：症状/来源、图谱到百科、3D 网格定位与画布拾取、10 次选择重置、三段血流、带引用问答、合成急症提示、3 个专题共 6 份 PDF。命令总体返回失败，因为执行中来源元数据 API 返回 404，详见下文。 | [课程旅程结果](course-demo-journey-final4/course-demo-journey.json)、[6 份 PDF](course-demo-journey-final4/print/) |

智能问答的 Chrome 烟测截图和 JSON 是本次真实浏览器运行结果；不是设计稿。桌面 1440 宽度下消息列与输入框均为 `x=438, width=800`；无详情时没有第三列，选中回答后才显示详情。390 宽移动抽屉覆盖主区且宽度正好 390，没有压窄消息列。

## 实际执行命令

```bash
# frontend/
npm run build
npm run test:unit
CHROME_BIN="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" CARDIOATLAS_BASE_URL="http://127.0.0.1:5174" CARDIOATLAS_EVIDENCE_DIR="docs/evidence/assistant-conversation-ux-2026-12-01" npm run test:assistant-chat
CHROME_BIN="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" CARDIOATLAS_BASE_URL="http://127.0.0.1:5174" CARDIOATLAS_EVIDENCE_DIR="../docs/evidence/assistant-conversation-ux-2026-12-01/workspaces" npm run test:workspaces
CHROME_BIN="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" CARDIOATLAS_BASE_URL="http://127.0.0.1:5174" CARDIOATLAS_EVIDENCE_DIR="docs/evidence/assistant-conversation-ux-2026-12-01/recovery" npm run test:recovery
CHROME_BIN="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" CARDIOATLAS_BASE_URL="http://127.0.0.1:5174" CARDIOATLAS_COURSE_EVIDENCE_DIR="../docs/evidence/assistant-conversation-ux-2026-12-01/course-demo-journey-final4" npm run test:course-demo-journey

# backend/
PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v
PYTHONPATH=. .venv/bin/python scripts/verify_openapi_contract.py
PYTHONPATH=. .venv/bin/python scripts/validate_course_content.py
```

前端与后端构建/单测/契约/清单命令的本次日志保存在 `logs/`。浏览器脚本的运行记录与截图放在表格所列目录。

## 未通过项与限制

完整课程旅程在最终断言发现 Neo4j 课程数据库缺少两条来源元数据：`source.ncbi_aorta`、`source.ncbi_heart_arteries`。二者均出现在 `data/demo/course_content_manifest.json` 和来源种子文件，但本机 API 返回 `404 NOT_FOUND`。原始响应与 `meta.request_id` 见 [source-metadata-404.json](source-metadata-404.json)。课程旅程中图谱、3D、血流、问答、急症提示与 6 份打印 PDF 均已完成；来源缺项仍使整体命令保持失败。本次没有隐藏此错误、改写 manifest、重新导入数据库或改变 `draft` 状态。

本次未验证：真实 Safari、实体设备中文输入法和真实浏览器 200% 缩放、真实外部模型提供方、硬件 GPU/WebGL 性能、Neo4j 专项集成（后端 3 项测试因需要独立 Neo4j 服务而跳过）。回答竞态的 SSE 半包/缺失 `done`、版本冲突、TTL、生成中删除等 CH-06–14 边界未由此次浏览器烟测覆盖；相关实现未据此宣称已完整验收。

构建仍报告既有大资源 chunk：HeartCanvas 约 631 KB、Cytoscape 约 434 KB。问答局部图谱仅在打开详情后懒加载；本次没有改造全站 3D 资源拆分。

## 课程数据与许可

- 课程清单只读；所有课程内容审核状态保持原值，未将 `draft` 改成 `approved`，也未扩展 allowlist。
- 不新增第三方医学原文、模型资产或其他许可材料；复用仓库现有内容和前端依赖。
- 测试里的胸痛/呼吸困难句子仅为 SAFE-01 合成自动化输入，不是患者数据。
