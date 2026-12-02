# 2026-12-02 知识图谱实时力导向改造

## 范围

- `/graph` 改为单一实时力导向画布：Cytoscape.js 负责绘制与命中，D3-force 负责物理模拟。
- 删除力导向 / 环状 / 层次三种旧布局切换，保留邻域与有向路径两种业务查询。
- 节点改为实心圆，半径由当前结果中的直接邻居数决定；显示名称在圆下方。
- 支持真实拖拽：节点跟手，直接邻居逐帧受弹力牵引；释放后解除约束并按阻尼收敛，不回到拖动前坐标。
- 单击只选择并更新右栏，不移动相机；双击主动定位；滚轮以指针为锚点缩放；拖动空白平移。
- 拖动中的 Cytoscape active overlay（圆角方块阴影）已关闭，节点保持实心圆外观。
- 保留文字列表、来源追溯、百科跳转和 3D 定位。医学百科抽屉与智能问答的 `ChatSubgraph.vue` 未迁移。

## 代码结构

| 文件 | 职责 |
|---|---|
| `frontend/src/lib/graph/graphPhysics.ts` | 固定物理参数、度数/半径、确定性初始化、平行边去重、异常数据与拖拽约束 |
| `frontend/src/lib/graph/graphStyles.ts` | 圆形节点、标签、边、高亮和隐藏样式 |
| `frontend/src/lib/graph/queryGate.ts` | 查询代际，防止旧响应覆盖新结果 |
| `frontend/src/composables/useForceSimulation.ts` | D3 模拟、预热、增量数据、拖动、冷却、暂停与释放 |
| `frontend/src/components/graph/ForceGraphCanvas.vue` | Cytoscape 生命周期、增量渲染、拖拽/双击/高亮、相机、标签碰撞 |
| `frontend/src/views/GraphView.vue` | 查询、原子结果提交、详情与竞态修复；不做图布局 |
| `frontend/tests/unit/graph-physics.test.mjs` | 半径、度数、确定性、增量、异常数据、收敛、拖拽约束、查询代际 |
| `frontend/scripts/graph-physics-smoke.mjs` | 真实鼠标拖拽、邻居牵引、回弹、缩放、点击、路径、竞态与键盘回归 |

固定参数见 `graphPhysics.ts` 的 `GRAPH_PHYSICS`，不对用户开放配置。

## 实际执行与结果

| 命令 / 检查 | 结果 |
|---|---|
| `npm run typecheck` | PASS |
| `npm run test:unit` | 21/21；新增 9 项图谱物理测试 |
| `npm run build` | PASS；生产构建不含 `__cardioGraphDebug` |
| `npm run test:graph-physics` | PASS；17 项 KG-01～KG-16 检查 |
| s6 恢复与可访问性 | PASS |
| workspace-navigation | PASS |
| s7 fixture 旅程 | PASS |
| course-demo-journey | PASS；9 个步骤 |

真实课程网络为 44 节点 / 56 边，实测：

- 拖动跟手误差 p95 = 0.83 CSS px（目标 ≤ 4）。
- 拖动时直接邻居连续位移 97.57 CSS px（目标 ≥ 8）。
- 拖动期间 `alphaTarget = 0.25`；释放后 `alphaTarget = 0`，alpha 从 0.30 逐步降至 0.018，最终低于阈值停机。
- 单击不改变 pan；双击改变 pan；按钮缩放与滚轮缩放不改变模型坐标，也不重新加热模拟。
- 查询失败时保留上一次结果，重试恢复；路径查询显示 2 节点 / 1 条有向关系。
- 稳定后 1.4 秒窗口内新增 tick = 0。

原始数据：`test-results/graph-physics.json`；截图：`screenshots/kg-01-initial.png`、`kg-04-after-release.png`、`kg-10-path.png`。

## 未验证 / 限制

- 目标设备（M1 Pro / Metal）的连续帧率未在本轮复测。Headless Chrome + SwiftShader 下 rAF p95 约 50 ms，仅用于回归，不作为真实设备 FPS 结论；方案中的 ≤20 ms 目标尚未在目标设备确认。
- 未单独构造 81/99 fixture 网络；实际课程 API 返回 44/56 已覆盖，底层候选为 81 Entity / 99 Relation。
- 标签碰撞使用 Cytoscape 屏幕包围盒近似，密集网络会隐藏部分低优先级标签；完整名称可通过右栏和键盘列表查看。
- 医学百科抽屉与智能问答仍使用原静态 `ChatSubgraph`，本轮未统一。
- 未做真实目标用户可用性测试。
