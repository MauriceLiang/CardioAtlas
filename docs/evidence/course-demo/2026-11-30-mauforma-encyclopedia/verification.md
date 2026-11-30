# 2026-11-30 医学百科页面优化验收

## 范围

按项目 MauForma 技能继续优化医学百科目录、症状学习和专题讲解三页（`/atlas`、`/atlas/symptoms`、`/atlas/topics`）。重点是减少重复入口、统一筛选和版本选择控件，并让窄屏工作区更清楚地分配列表与详情空间。保留医学用途边界、来源、专题讲解、打印和现有路由行为。

关联需求：图谱实体/关系查询（FR-06）、症状卡与图谱关联（FR-04）、固定宣教专题（FR-11）、知识卡打印（FR-12）、来源与版权追溯（FR-13）、错误恢复（FR-15）及安全/隐私边界（FR-18）。本轮只调整界面呈现与交互，没有变更图谱数据、医学内容或安全逻辑。

## 改动

- 移除页面标题区中重复的子页面快捷链接，保留常驻的三级导航。
- 专题讲解的版本选择器改用项目已有的 Element Plus `ElSelect`，视觉与目录类型筛选统一，并保留 URL 查询状态和键盘切换。
- 专题和症状页在窄屏下依据是否已选内容分配列表与详情面板空间；长内容仍在各自面板内滚动。
- 收敛专题分步、打印等操作的圆角和尺寸，使其与筛选控件的视觉层级一致。

## 验收结果

| 检查 | 实际结果 |
| --- | --- |
| `cd frontend && npm run build` | 通过。Vite 提示 `HeartCanvas` 产物 chunk 约 631 kB；本轮没有调整该 3D 分包。 |
| `cd frontend && npm run test:unit` | 6/6 通过。 |
| `git diff --check` | 通过。 |
| MauForma 页面组合与标题前缀 review validator | 三个页面均通过 review completeness 检查；其状态明确为 `REVIEW_COMPLETE_NOT_VISUALLY_VERIFIED` / `STATIC_REVIEW_COMPLETE_NOT_VISUALLY_VERIFIED`，人工视觉复核另行完成。结果见 [`mauforma-review-results.json`](mauforma-review-results.json)。 |
| Chromium / Playwright 实际页面 | 三页在 1440×900 与 390×844 均正常呈现；移动端文档尺寸为 390×844，没有整页横向溢出或纵向滚动。长目录/详情由所属面板滚动。页面错误 0。状态与尺寸见 [`browser-review.json`](browser-review.json)。 |
| 目录筛选交互 | 实际展开 Element Plus 类型选择器，以键盘选中“疾病主题”；URL 为 `?kind=condition`，结果 1 条，页面错误 0。见 [`catalog-filter-interaction.json`](catalog-filter-interaction.json) 和 [`catalog-type-open.png`](catalog-type-open.png)。 |
| 专题版本交互 | 实际展开版本选择器，以键盘切换“专业版”；URL 保留 `audience=professional`，点击“下一步”后显示“第 2 / 4 步”。见 [`browser-review.json`](browser-review.json) 和 [`topic-version-open.png`](topic-version-open.png)。 |
| 视口几何扫描 | 已运行 MauForma rendered-layout 扫描，报告见 [`mauforma-layout/`](mauforma-layout/)。目录页扫描在三个视口报告了 4–5 个文字与控件交叉候选，症状窄屏报告 1 个候选；截图人工核对后，这些候选对应内部滚动列表被面板边界裁剪的项目，未发现列表与详情面板之间的真实覆盖。专题页三个视口均为 `REVIEW_REQUIRED`、0 个 issue。所有页面的表面边界扫描为 0。扫描器有 0px 页面结束留白 warning，因此布局扫描不记为全通过。 |

页面组合及紧凑标签审计不是自动的视觉或无障碍认证。实际状态截图、桌面/窄屏截图、展开菜单和交互证据均保存在本目录；基线截图以 `before-` 开头。

## 截图索引

- 目录：[桌面](catalog-desktop.png)、[窄屏选中态](catalog-selected-mobile.png)、[类型选择菜单](catalog-type-open.png)。
- 症状：[桌面](symptoms-desktop.png)、[窄屏](symptoms-mobile.png)、[选中状态桌面](symptoms-selected-desktop.png)、[选中状态窄屏](symptoms-selected-mobile.png)。
- 专题：[桌面](topics-desktop.png)、[窄屏](topics-mobile.png)、[选中状态桌面](topics-selected-desktop.png)、[选中状态窄屏](topics-selected-mobile.png)、[版本菜单](topic-version-open.png)。
- MauForma 视口扫描截图与报告：[`mauforma-layout/catalog/`](mauforma-layout/catalog/)、[`mauforma-layout/symptoms/`](mauforma-layout/symptoms/)、[`mauforma-layout/topics/`](mauforma-layout/topics/)。

未测：200% 文字缩放、目标设备上的 GPU 性能、教师或真实用户可用性测试。本次没有改动医学事实或课程内容清单。
