# 2026-12-03 首页沉浸式改造与转场保护

按《CardioAtlas 首页沉浸式改造与转场保护方案》实施。范围仅限首页视觉、文案、写实模型显示与首页进入探索页的转场兼容；未改医学内容、后端、路由信息架构、HRA 资源与结构映射。

## 首页改造

- 首页改为统一深色背景、左侧文案、右侧写实模型的开放式布局。
- 删除模型外围卡片：`.home-showcase` 现在 border 0、border-radius 0、透明背景、无投影，也不再显示独立标题栏。
- 文案改为「探索心脏，认识冠心病。」与方案中的说明；主入口仍为「开始探索」，次入口「医学百科」。
- 模型下增加交互提示与教育用途说明：
  - 桌面：拖动旋转 · 滚轮缩放
  - 触屏：拖动旋转 · 双指缩放
  - 医学教育用途，不作为临床诊断依据。
- 模型仍可拖动与缩放；实测拖动后 `cameraPosition` 从 `[0, 0.207, 3.795]` 变为 `[-1.619, 0.888, 3.322]`。
- 模型加载失败仍显示「3D 模型暂不可用」与重试按钮。

## 透明 showcase 渲染

- 仅 `mode === 'showcase'` 使用透明背景：`scene.background = null`、`WebGLRenderer({ alpha: true })`、`setClearColor(0, 0)`；reference/flow 仍为原不透明配置。
- showcase 补光初值：半球光 1.55、主光 1.3、补光 0.85、补光位置 `(-3, 0.5, 3)`、曝光 1.04，并增加背侧弱方向光 0.3。reference 的所有光照、材质与流动逻辑未改。
- `captureFrame()` 增加 `state === 'ready'` 守卫和 data URL 前缀校验；仍为同步 `renderFrame()` 后 `toDataURL('image/webp', 0.9)`，未引入 `preserveDrawingBuffer` 或额外 WebGL 实例。
- 快照透明性实测：752×693，四角像素均为 `[0, 0, 0, 0]`。

## 转场保护

保留原协议：App 级 `ExploreFlightOverlay`、900ms 飞行、`cubic-bezier(.22,.61,.36,1)`、HRA 560ms 渐显、覆盖层 620ms 渐隐、侧栏/详情/工具栏 640ms。

新增/加固：

- 覆盖层改为透明图像、无投影、`object-fit: contain`，圆角 0。
- 首页只测 `.home-heart-stage` 的矩形；透明度提示与署名在源矩形外。快照与 canvas 边缘误差 ≤1px。
- 新增 `handoffReady = entering && landed && canvasSettled`，由 `.is-handoff-ready` 驱动 HRA 渐显；覆盖层也只在 landed 且 settled 后渐隐。两者共享同一条件，慢加载不会提前露出 HRA。
- 覆盖层增加 generation token、取消与定时器清理、8s 交接保护、resize 安全结束、路由离开清理；`runFade` 只执行一次。
- 首页在已有 flight 时不再重复创建；导航 Promise 失败会清理 flight。
- 移动端 ≤760px、`prefers-reduced-motion`、模型未就绪或截图失败仍直接导航；原生修饰键点击保持浏览器行为。

## 验证

| 检查 | 结果 |
|---|---|
| `npm run typecheck` | PASS |
| `npm run test:unit` | 30/30 |
| `npm run build` | PASS |
| `npm run test:workspaces` | PASS |
| `npm run test:recovery` | PASS |
| `npm run test:heart-flow` | PASS |
| `npm run test:home-flight` | PASS，11 组运行时检查 |
| `npm run test:g0` | FAIL，仍为「草稿网格映射不能显示为已审核实体」`1 !== 0`；与本次无关，未改断言 |
| `npm run test:course-demo-journey` | NOT RUN，8080 课程演示服务未启动 |
| Playwright WebKit / 真实 Safari | NOT RUN，本机未安装 Playwright WebKit；未安装新依赖 |
| 低端 GPU 帧率 | NOT TESTED |

`test:home-flight` 运行时数据：

| 项目 | 结果 |
|---|---|
| 首页卡片 | border 0px、radius 0px、背景透明、无投影、无标题栏 |
| stage / canvas | 616.3125,114,751.6875,692.625 / 752×693；边缘误差 ≤1px |
| 快照四角 alpha | 全部 0 |
| 点击瞬间 | 路由仍为 `/`，覆盖层矩形与源矩形一致（616.31,114,751.69,692.63，误差 ≤1px），随后才开始移动 |
| 飞行 | 覆盖层 100ms 采样持续左移放大；HRA 画布在交接前始终 `opacity: 0` |
| 落地 | 覆盖层与目标 763×755 在误差 2px 内 |
| 交接 | 快照与 HRA 同时渐变，最终 overlay 0、canvas 1 |
| 慢加载（GLB +2s） | 落地后覆盖层停在目标，HRA `opacity: 0` 且无 `is-handoff-ready`；加载完成后正常交接 |
| 8s 交接超时 | 覆盖层被清理，显示真实 loading UI |
| 飞行中 resize | 覆盖层清理，目标页直接显示，无横向溢出 |
| 飞行中返回 | 覆盖层清理，回到首页 |
| 移动 390×844 | 不触发飞行；overlay 0，无横向溢出；触屏提示可见 |
| reduced motion | 不触发飞行 |
| console / pageerror | 0 |

## 截图

- `screenshots/home-before.png`：改造前卡片式首页。
- `screenshots/home.png`：改造后无卡片首页。
- `screenshots/home-failure-retry.png`：模型失败与重试。
- `screenshots/home-mobile.png`、`explore-mobile.png`：390×844。
- `screenshots/flight-01-start.png`：点击瞬间快照位于源位置。
- `screenshots/flight-02-move.png`：透明快照左移放大。
- `screenshots/flight-03-convert.png`：落地后的转换。
- `screenshots/slow-load-waiting.png`：HRA 慢加载时快照停在目标。
- `screenshots/explore.png`：最终 HRA 探索页。
- `flight-results.json`：以上运行时检查的原始数据。

## 未验证 / 限制

- 按项目所有者 2026-12-03 要求，首页已移除写实模型的可见署名行。CC BY 4.0 的署名与来源仍保留在 `data/assets/model_asset_manifest.json` 和本证据中；公开部署前需另行确认许可要求的署名方式。
- 写实快照与 HRA 模型为两种不同几何体，交接时约 600ms 的短暂叠影属于既有方案，不是解剖形变。
- `object-fit: contain` 在目标宽高比与首页画布不完全一致时会保留透明留白；模型不会被拉伸或裁剪。
- 首页补光参数为桌面实拍下的视觉判断，未做正式 A/B 光度测量；若后续更换模型需重新校准。
- 首页在极短视口依赖 `.home-view` 内部滚动；已检查 390×844、760、761、1024、1280、1440×900，未覆盖所有设备。
- 未做真实用户可用性测试，未验证真实 macOS Safari 的 alpha 合成。

## 变更文件

- `frontend/src/views/HomeView.vue`
- `frontend/src/features/heart3d/HeartCanvas.vue`
- `frontend/src/components/ExploreFlightOverlay.vue`
- `frontend/src/views/ExploreView.vue`
- `frontend/src/styles.css`
- `frontend/scripts/g0-browser-smoke.mjs`
- `frontend/scripts/s6-recovery-accessibility-smoke.mjs`
- `frontend/scripts/home-explore-flight-smoke.mjs`（新增）
- `frontend/package.json`（新增 `test:home-flight`）
- `docs/product/04_多页面信息架构与视觉交互.md`
