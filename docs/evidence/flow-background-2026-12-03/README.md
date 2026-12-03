# 2026-12-03 默认冠脉循环与正常循环背景精简

## 调整

- `/flow` 默认进入冠脉循环的“冠状动脉供血”阶段；旧 `/mechanism` 与 `coronary_stenosis` 深链也重定向到冠脉循环。
- 原“全心循环”改名为“正常循环背景”，保留 5 个模型内阶段：
  1. 体静脉回流 · 上下腔静脉入右心房
  2. 右心流出 · 肺动脉分流
  3. 肺静脉回流 · 四支进入左心房
  4. 左心流出 · 主动脉瓣入主动脉
  5. 主动脉输出 · 体循环
- 移除两个模型外阶段：肺循环气体交换、体循环组织交换与静脉回流。两者没有模型内路径，只显示相邻路线作位置参考，和冠心病主线关系最远。
- 心肌微循环仍保留为冠脉循环的模型外阶段，画布以冠脉供血和冠状静脉回流路径作位置参考。
- 冠脉循环保留 3 个阶段和五种阻塞情形对比；阻塞情形只在冠脉供血和心肌微循环出现。

## 数据与路径

- 血流路径资产从 10 个阶段降为 8 个阶段（正常循环背景 5 + 冠脉循环 3），模型内路径仍为 22 条。
- `frontend/public/assets/hra-heart-flow-routes.json` 与 `data/assets/hra_heart_flow_manifest.json` 同步移除两个阶段并重新编号，`phaseCount=8`、`routeCount=22`，新 SHA-256 与字节长度已更新。
- 生成脚本 `scripts/generate_hra_heart_flow_routes.py` 的阶段定义同步移除两项，保证重新生成结果一致。

## 导航与兼容

- `/flow` 无参数时重定向到 `/flow?mode=coronary&phase=coronary-arterial-supply`。
- `/flow?mode=whole` 仍可进入 5 阶段正常循环背景；不存在的旧阶段会回退到该模式第一阶段。
- `/mechanism?sceneId=...` 与 `/explore?demo=coronary_stenosis` 重定向到冠脉循环。
- 血流相关机制的视觉动作链接改为“在血流演示中查看冠脉血流”，目标为 `mode=coronary`。

## 验证

| 检查 | 结果 |
|---|---|
| `npm run typecheck` | PASS |
| `npm run test:unit` | 30/30 |
| `npm run build` | PASS |
| `npm run test:heart-flow` | PASS；正常循环背景 5 阶段、冠脉 3 阶段、22 条路径、五种阻塞情形与并排对比 |
| `npm run test:workspaces` | PASS；`/flow` 默认、无效参数归一化与旧 `/mechanism`、`/explore` 深链均指向冠脉循环 |
| `npm run test:s2` | PASS；显式 `mode=whole` 的 5 阶段路径与移动端无横向溢出 |
| `course-demo-journey` | NOT RUN；需要 8080 课程演示服务，本轮只有 5174 前端与 8001 API |
| 默认入口 | `/flow` 自动进入冠脉循环；模式按钮顺序为“冠脉循环 / 正常循环背景” |
| 移动 390×844 | 无横向溢出（scrollWidth = clientWidth = 390）；3D 画布高 254 px |
| console / pageerror | 0 |

截图：

- `screenshots/flow-default-coronary.png`：默认进入冠脉循环与阻塞情形。
- `screenshots/whole-background.png`：正常循环背景 5 阶段。
- `screenshots/flow-default-mobile.png`：390×844 默认入口。
- `screenshots/coronary-lad-partial-compare.png`、`coronary-lad-occlusion-compare.png`、`coronary-rca-partial-compare.png`：阻塞情形对比。
- `test-results/whole-heart-flow.json`：8 阶段、22 条路径、675,653 个三角形；部分狭窄可见粒子 4，完全闭塞各隐藏 2 个下游粒子。

## 未验证 / 限制

- 被移除的两个模型外阶段不再通过 UI 或深链展示；如需恢复，需要重新加入生成脚本和 manifest。
- 正常循环背景仍只覆盖当前 HRA 可验证的模型内路径，不补造肺部或全身毛细血管。
- 回旋支、左主干、多支病变和侧支循环仍未覆盖。
- 未做真实病人或学生的可用性测试。
