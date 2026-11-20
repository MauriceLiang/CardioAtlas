# 冠脉血流：真实 CFD 三维回放验收

日期：2026-11-20

入口：`/explore?mode=previous&demo=coronary_cfd`；旧 `/mechanism` 深链重定向到同一 3D CFD 视图。

## 实现与数据证据

- 页面将相匹配的 VMR 病例流体域几何和流场轨迹加载到同一个 Three.js 3D 视窗。血管表面使用透明材质；70 个动态粒子沿预先积分的时变 CFD 路径线移动。
- 源结果为 VMR `0140_H_CORO_KD` 的 `KDR13_FSI.vtu`，PHASTA 1.5 time-resolved FSI 体数据。源 VTU SHA-256：`dfda0cb5691876f3bfdacf43535e5c3e0f1c16f20ade423303020b936fe30d59`；网格 106,315 点、583,400 四面体。
- 读取 `velocity_05000` 至 `velocity_05950` 的 20 帧速度向量；入口由速度向量与外向边界法向的符号识别。中点 RK2 按 0.0030151 秒步长积分，生成 70 条有效路径线。模型 GLB 有 41,974 个表面三角面。
- 页面展示该公开病例的主动脉根部与冠脉流体域，不叠加到 BodyParts3D 或 HRA 整心上。VMR 病例资料将该病例标为川崎病相关冠脉瘤研究病例。
- 回放假设与限制已在右侧面板说明：20 帧以 0.60302 秒窗口循环，速度在帧间线性插值并由最后一帧接回第一帧；边界使用原始参考网格位置，不显示 FSI 壁面形变。浏览器回放预计算轨迹，不现场求解 CFD。
- 来源与许可文档：[`CORONARY_CFD_SOURCE.md`](../../../../delivery/course-demo/CORONARY_CFD_SOURCE.md)；前端静态资产目录内带 VMR `README-COPYRIGHT`。

## 实际执行结果

- `cd frontend && npm run build`：**PASS**。Vue 类型检查和 Vite 生产构建通过；仍有既有 `HeartCanvas` 621 kB 分包提示。
- `cd frontend && npm run test:unit`：**PASS**，3/3。
- `cd frontend && CHROME_BIN='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' npm run test:cfd-flow`：**PASS**。实际加载 GLB 与路径线 JSON（均 HTTP 200，运行时 SHA-256 校验通过）；渲染三角面 83,948（双面材质两侧），路径线 70 条、动画粒子 70 个；播放、暂停、回到周期起点和 2×速度控制通过；0 页面错误、0 外部请求。
- 自动化原始结果：[`coronary-flow-actual-cfd.json`](./actual-cfd/test-results/coronary-flow-actual-cfd.json)。
- 浏览器截图：[`coronary-flow-actual-cfd.png`](./actual-cfd/screenshots/coronary-flow-actual-cfd.png)。

## 历史夹具记录

同目录的 `automated-fixture/` 是旧版原理步骤夹具测试记录，只证明当时的界面夹具可操作；它没有加载 CFD 源数据，不作为本次真实 CFD 演示的验收证据。当前实现与本次证据以 `actual-cfd/` 为准。

## 范围说明

本验收证明页面展示的是公开 CFD 速度场数据积分出的轨迹及同源模型表面。它不证明临床准确度、患者级预测或实时 CFD 计算，也不替代课程项目的 C1–C6 全量验收。
