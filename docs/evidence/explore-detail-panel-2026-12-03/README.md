# 2026-12-03 心脏探索页详情栏改版

仅调整 `/explore` 右侧「选中结构详情」的展示与内容组织；未改 3D 拾取、网格可见性、实体映射接口或医学内容数据。

## 改版内容

- 移除技术字段展示：`HRA 源名称`、`概念编号`、`已关联知识实体：anatomy.*`。
- 标题与「清除选择」置于同一行，清除操作在长内容下始终可及。
- 内容按信息类别分组，使用细分割线与小号分组标签：
  - **解剖与作用**：`/visual/mesh-education` 的原创中文说明。
  - **参与的血流演示**：从 `data/assets/hra_heart_flow_manifest.json` 中查找包含所选网格的阶段，链接到 `/flow?mode=<mode>&phase=<phaseId>`。
  - **学习边界**：沿用接口返回的免责声明。
  - **资料来源**：逐条列出接口返回的来源标题与外链。
- 删除重复标题：原先 `h2` 与知识区 `h3` 都显示结构名，现只保留一个标题。
- 删除「此模型结构尚未关联已审知识实体」提示；未映射结构直接显示有来源的结构说明，不再暴露内部 ID。
- 已审实体映射通过 `.detail-card[data-selected-entity-id]` 保留为状态属性，不进入可见文案；正式模式下草稿映射仍不会呈现为已审实体。

## 移动端修复

原 760px 布局把页面固定为三行、详情栏高度约 246px，且 `overflow: visible` 导致较长内容被父容器裁掉、无法滚动。现详情栏在 ≤760px 时内部纵向滚动（`overflow-y: auto`），资料来源可到达。

## 正式模式

按要求关闭课程演示模式后，正式 API 仅发布 `approved` 内容；当前 `heart_mesh_education.jsonl` 全部为 `draft`，因此 `/api/v1/visual/mesh-education` 返回 `404 CONTENT_NOT_APPROVED`。

- 详情栏显示「该结构的介绍尚未发布；正式模式只显示已审核内容。」，不再显示无效的「重试」。
- 网络错误或 `500` 等暂时性故障仍显示「暂时无法加载」与「重试」。
- 「参与的血流演示」来自本地清单，不受内容审核门禁影响。

运行时验证：正式模式下选择三尖瓣，可见上述未发布提示且重试按钮数量为 0；拦截接口返回 `500 INTERNAL_ERROR` 时，提示恢复为「暂时无法加载」且重试按钮出现。

## 运行时验证

| 检查 | 结果 |
|---|---|
| `npm run typecheck` | PASS |
| `npm run test:unit` | 30/30 |
| `npm run build` | PASS |
| `npm run test:journey-fixture`（`CHROME_BIN` 指向本机 Chrome） | PASS |
| 首页 → `/explore` 共享帧转场 | PASS，overlay 清理后画布 opacity 1 |
| 三尖瓣详情 → 血流阶段链接 | PASS，跳转 `/flow?mode=whole&phase=right-heart-pulmonary-outflow`，演示浮层显示「右心房 → 三尖瓣 → 右心室 …」 |
| 1440×900 / 1024×768 / 390×844 | 无横向溢出；长标题不压住「清除选择」 |
| 390×844 详情栏滚动 | `scrollHeight 461 / clientHeight 245`，滚动到底后资料来源位于视口内 |
| console / pageerror | 0 |

`test:g0` 未重跑；其已知失败「草稿网格映射不能显示为已审核实体」与本次改动无关，断言已同步改为检查 `.detail-card[data-selected-entity-id]`。`test:course-demo-journey` 未运行（需先启动 8080 课程演示服务）。

## 截图

- `before-panel.png`：改版前，含源名称、概念编号与重复标题。
- `tricuspid-desktop.png`、`tricuspid-panel-hover.png`：1440×900 与血流项悬停态。
- `coronary-panel.png`：已映射实体（左冠状动脉），不再显示实体 ID。
- `empty-desktop.png`：未选择结构。
- `tricuspid-1024.png`：1024×768。
- `tricuspid-mobile.png`、`tricuspid-mobile-scrolled.png`：390×844，滚动前后。
- `flow-phase.png`：点击「右心流出 · 肺动脉分流」后的血流演示。
- `formal-mode-panel.png`：关闭课程演示模式后，介绍尚未发布且不提供重试。

## 限制

- 51 个结构中 41 个出现在血流演示路线中；乳头肌、室间隔等 10 个结构不会显示「参与的血流演示」分组，这是数据事实，未补造路线。
- 详情栏仍只能展示 `heart_mesh_education.jsonl` 中的单段说明；本次未扩充医学文本，也未改变 `draft` 状态。
- 未测试真实 Safari/Firefox 与屏幕阅读器实际朗读顺序；键盘焦点样式沿用项目全局规则。
