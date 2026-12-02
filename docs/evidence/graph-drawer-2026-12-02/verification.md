# 2026-12-02 知识目录图谱抽屉

## 范围

- 知识条目详情中的「查看图谱」由跳转 `/graph` 改为打开右侧图谱抽屉。
- 抽屉复用目录详情已加载的一跳邻域数据，展示实体数、关系数、Cytoscape 关系图和带来源的关系列表。
- 抽屉底部保留「在知识图谱中打开」，需要完整图谱交互时再进入 `/graph`。
- 桌面端宽 560px；760px 以下全宽显示。

## 交互与可访问性

- `role="dialog"`、`aria-modal="true"`，标题绑定当前条目名称。
- 打开时焦点进入关闭按钮；Escape 关闭；Tab/Shift+Tab 在抽屉内循环；关闭后焦点回到触发按钮。
- 打开期间锁定页面滚动，点击遮罩关闭。
- 关系列表中的实体链接指向 `/atlas?entityId=...`，可在目录内继续阅读关联条目。
- `prefers-reduced-motion` 下关闭滑入动画。

## 实际执行与结果

| 命令 / 检查 | 结果 |
|---|---|
| `npm run typecheck` | PASS |
| `npm run test:unit` | 12/12 |
| `npm run build` | PASS |
| s7 fixture 旅程 | PASS；打开抽屉、显示“2 个实体 · 1 条关系”、从抽屉进入 `/graph` |
| course-demo-journey | PASS；9 个步骤 |
| s6 恢复与可访问性 | PASS；6 个路由，Tab 可达全部可见控件 |
| 桌面 1440px | 抽屉 560px，图谱与关系列表可见 |
| 移动 390px | 抽屉全宽 390px，无横向溢出 |

截图：`screenshots/atlas-graph-drawer.png`、`screenshots/atlas-graph-drawer-mobile.png`。

## 未验证 / 限制

- 抽屉展示的是一跳直接关联，不包含完整图谱页的路径查询、布局切换和缩放工具；这些仍在 `/graph`。
- 未做真实目标用户可用性测试。
