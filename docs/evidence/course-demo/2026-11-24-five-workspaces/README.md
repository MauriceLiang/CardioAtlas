# 五模块重构验收记录（2026-11-24）

## 范围

分支 `refactor/five-workspaces` 从基线 `d9b525c` 创建。此变更重组 Vue 前端导航、路由、页面布局、浏览器验收脚本和项目文档，并补齐前端 Docker 构建上下文缺少的血流 manifest；未改后端、医学数据、内容状态、Neo4j schema、GLB、mesh manifest 或来源记录。课程 allowlist 中的医学候选内容仍为 `draft`。

连续课程旅程复用了本机已运行的 Vite/API 与 `course_demo` 服务：`http://127.0.0.1:5174` 的健康接口返回 `services.content=course_demo`、`graph=ok`、`retrieval=ready`。脚本没有迁移或写入图谱；新生成的截图、录屏和讲义都保存在本日期目录。

## 自动化结果

| 检查 | 结果 | 证据与边界 |
|---|---|---|
| 五模块导航与路由 | PASS | `test-results/workspace-navigation.json`；顶栏五入口、百科三子页、唯一激活态、搜索聚焦、flow manifest 参数校验、兼容旧 URL；此脚本用空 API fixture。 |
| HRA 血流演示 | PASS | `heart-flow/test-results/whole-heart-flow.json`；实际本地 GLB/路径资产，覆盖 7 个全心阶段、3 个冠脉阶段、22 条配准路线、四步原理示意、旧入口和播放/暂停；health/visual API 使用 fixture。 |
| S2 页面 smoke | PASS | `test-results/s2-browser-results.json`；真实课程 API 返回 3 个症状主题和 3 个专题；症状、全心阶段和专题路由在 390px 视口无横向溢出。 |
| S6 恢复与可访问性 | PASS | `test-results/s6-recovery-accessibility.json`；8 个规范路由刷新、页面临时 503 后重试、可访问名称、键盘遍历、减少动画偏好、手机宽度检查通过。503 为脚本注入的一次性故障。检查范围不等同于完整 WCAG 审计。 |
| S7 来源链 fixture | PASS | `test-results/s7-review-flow-fixture.json`；合成来源沿 `/atlas/symptoms` → `/atlas?entityId=...` → `/graph` → `/explore` 可追踪；明确为测试夹具，不是医学内容证据。 |
| 真实课程旅程 | PASS | `course-demo-journey.json`；真实症状来源、Neo4j 图谱、百科实体、3D 冠脉网格、HRA 血流阶段、问答证据、急症拦截，以及三专题 × 两种受众版本打印全部通过；画布直接拾取 `VH_M_right_coronary_artery` 成功。页面错误、Console 错误、失败请求和 HTTP 错误均为 0。 |
| 八页课程浏览器 smoke | PASS | `test-results/course-demo-browser-smoke.json`；真实 `course_demo` API，依次检查八个页面；断言第一阶段仅为体静脉回流，点击第二阶段后检查右心流出；6 份讲义生成成功，页面异常为 0。原 CI 断言错误地把这两个阶段合并，已按 manifest 分阶段修正。 |
| 后端回归 | PASS | 在仓库根目录执行 `UV_CACHE_DIR=/private/tmp/cardioatlas-uv-cache uv run --locked python -m unittest discover -s tests -v`：51 项通过、3 项跳过。跳过项是此 unittest 配置未启用的 Neo4j 集成用例；真实课程旅程另行从运行中的 `course_demo` API/Neo4j 读取并完成图谱验证。 |
| GitHub Actions quality #56 | PASS | [CI run](https://github.com/MauriceLiang/CardioAtlas/actions/runs/45403291349)，提交 `a6851b0`；`backend-and-frontend`、`browser-smoke`、`course-demo-browser`、`compose-smoke` 四项全部通过，包括 Compose 全栈冷启动和命名卷备份/恢复。 |

真实课程旅程由 Headless Chrome 158 + SwiftShader 执行；本次观察到首页模型 ready 用时约 2.47 秒。它是本机软件渲染测量，不是 Metal、目标展示设备或 GPU 性能验收结果。问答界面本次实际标记为“受控模型解释”并返回 6 条证据；急症示例状态为 `blocked`。

## A4 讲义

连续课程旅程从当前 `course_demo` API 生成六份 PDF，均非空、每份 1 页 A4。`print/pdf-visual-audit.txt` 保存 `pdfinfo` 元数据；`print/rendered/` 中的 PNG 是逐份渲染检查使用的页面。视觉检查确认标题、中文正文、来源链接和课程安全边界清晰，没有裁切或重叠；浏览器检查也确认讲义包含来源和“不用于个人诊断”提示。

## 浏览器截图与视频

- `screenshots/workspace-*`：导航与路由检查截图，使用空数据 API fixture。
- `screenshots/s7-review-flow-fixture.png`：合成来源链截图，fixture only。
- `ui-journey/01-home.png` 至 `09-presentation-print.png`：真实课程 API 连续旅程截图。
- `video/page@602e1e26d8f1c6f5551cbcc52f54e3fc.webm`：同一次真实课程旅程录屏。
- `heart-flow/screenshots/`：真实 HRA 资产与模型路径的阶段截图；接口响应使用专门的健康状态与 visual manifest fixture。

## 复现命令

在已启动本地前端和显式课程模式 API 的情况下，从 `frontend/` 运行：

```bash
npm run test:unit
npm run build
CHROME_BIN='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' CARDIOATLAS_BASE_URL=http://127.0.0.1:5174 CARDIOATLAS_EVIDENCE_DIR=docs/evidence/course-demo/2026-11-24-five-workspaces npm run test:workspaces
CHROME_BIN='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' CARDIOATLAS_BASE_URL=http://127.0.0.1:5174 CARDIOATLAS_COURSE_EVIDENCE_DIR=../docs/evidence/course-demo/2026-11-24-five-workspaces npm run test:course-demo-journey
CHROME_BIN='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' CARDIOATLAS_BASE_URL=http://127.0.0.1:5174 CARDIOATLAS_COURSE_EVIDENCE_DIR=/private/tmp/cardioatlas-ci-browser-recheck node scripts/course-demo-browser-smoke.mjs
```

在仓库根目录执行后端回归：

```bash
UV_CACHE_DIR=/private/tmp/cardioatlas-uv-cache uv run --locked python -m unittest discover -s tests -v
```

其它回归脚本名见 `frontend/package.json`。本机未安装 Docker；目标设备 GPU/Metal、Windows PowerShell、教师演练和临床审核没有由本次验收覆盖。GitHub Actions 已在 Ubuntu 完成 Compose 全栈启动及命名卷备份/恢复；fixture 结果不代表真实资料审核。旧的生产发布门槛和 2026-11-19 硬件证据仍按各自原始记录解释。
