# 2026-12-03 主页写实模型飞入心脏探索页

## 调整

写实心脏模型只保留在主页；心脏探索页不再显示写实模型，也不再有“整体外观 / 细部定位”切换。

- 主页右侧的写实模型窗口是唯一入口。点击「开始探索」后，该窗口左移、放大，落入探索页的 3D 画布位置，并在落点处逐渐转换为可定位的 HRA 结构模型。
- 探索页只保留 HRA 结构模型：左侧为 51 个源结构列表，中间为 3D 画布，右侧为选中结构详情。
- 移除探索页的写实模型、模型切换按钮、“学习层级”步骤和“认识心脏 / 认识冠心病”介绍；这些内容不再服务于探索任务。

## 转场实现

1. 点击「开始探索」时，在主页画布上调用 `HeartCanvas.captureFrame()`，取得当前写实模型的 webp 快照，并测量 `.home-heart-stage` 的屏幕矩形与卡片圆角。
2. 快照由 App 级的 `ExploreFlightOverlay` 以 `position: fixed` 渲染在主页模型窗口的精确位置；此时路由仍是 `/`，因此点击前后画面完全对齐。
3. 路由切换到 `/explore` 后，探索页在 `requestAnimationFrame` 中上报画布目标矩形；快照用 900 ms 的 `cubic-bezier(.22,.61,.36,1)` 从主页矩形移动到目标矩形，同时左移并放大。
4. 飞行期间 HRA 画布保持 `opacity: 0`，避免同时出现两套心脏。
5. 快照落地后，HRA 画布与快照在 560–620 ms 内交叉淡入淡出，完成从写实模型到结构模型的转换；随后移除快照。
6. 探索页左右栏与工具栏以 640 ms 的轻微上移淡入，围绕模型落点展开。

实测（1440×900）：

| 项目 | 值 |
|---|---|
| 主页模型窗口 | x=636 y=187 746×685 |
| 探索页画布目标 | x=296 y=145 763×755 |
| 快照起点 | 与主页窗口完全一致（同一帧内已就位） |
| 落地时间 | 约 1.03 s |
| 转换完成 | 约 1.66 s，随后移除快照 |
| 飞行期间 HRA 画布 | opacity 0.00 |
| 落地后 | 快照 0.93→0，画布 0.08→1 交叉淡入 |

降级：

- `prefers-reduced-motion: reduce` 时不做飞行，直接导航到探索页。
- 视口宽度 ≤ 760 px 时不做飞行，直接导航；主页与探索页在移动端为纵向布局，模型不在首屏，飞行会从屏幕外开始。
- 主页模型尚未就绪或截图失败时，直接导航，探索页照常加载 HRA 模型。

## 验证

| 检查 | 结果 |
|---|---|
| `npm run typecheck` | PASS |
| `npm run test:unit` | 30/30 |
| `npm run build` | PASS |
| `npm run test:workspaces` | PASS |
| `npm run test:recovery` | PASS；包含 `/explore` 的可访问名称、Tab 遍历与移动端无横向溢出 |
| 《心脏探索》桌面 | 51 个结构、无模型切换按钮、快照落点与目标矩形一致 |
| 移动 390×844 | 不触发飞行；`overlayCount=0`，scrollWidth=390 |
| reduced motion | 不触发飞行；`overlayCount=0` |
| console / pageerror | 0 |
| `npm run test:g0` | FAIL；在「草稿网格映射不能显示为已审核实体」断言处 `1 !== 0`。该断言依赖后端视觉映射清单的发布状态，与本次改动无关，未在本轮修复 |

截图：

- `screenshots/home.png`：主页写实模型与「开始探索」。
- `screenshots/flight-01-start.png`：快照在主页窗口原位。
- `screenshots/flight-02-move.png`：左移放大途中。
- `screenshots/flight-03-convert.png`：落地后写实快照与 HRA 模型交叉淡入。
- `screenshots/explore.png`：转换完成后的结构模型探索页。
- `screenshots/explore-selected.png`：选中结构后的详情。
- `screenshots/home-mobile.png`、`explore-mobile.png`：390×844。
- `browser-results.json`：逐 100 ms 的快照矩形、透明度、目标矩形与降级结果。

## 未验证 / 限制

- 未在真实低端 GPU 上测量飞行帧率；快照通过 `left/top/width/height` 动画移动，已设置 `will-change`，但仍不是合成器级 transform 动画。
- 写实快照与 HRA 模型的交叉淡入会短暂出现两套心脏的叠影（约 600 ms），这是两种不同几何体之间的转换，不是同一模型的形变。
- 移动端不播放飞行，属于有意降级；未设计移动端专用转场。
- 未做真实用户可用性测试。

## 变更文件

- `frontend/src/views/HomeView.vue`
- `frontend/src/views/ExploreView.vue`
- `frontend/src/components/ExploreFlightOverlay.vue`
- `frontend/src/lib/exploreFlight.ts`
- `frontend/src/App.vue`
- `frontend/src/features/heart3d/HeartCanvas.vue`（新增 `captureFrame()`）
- `frontend/src/styles.css`
- `frontend/scripts/g0-browser-smoke.mjs`（移除已不存在的模型切换步骤）
