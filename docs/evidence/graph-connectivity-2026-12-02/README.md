# 2026-12-02 图谱连通性修复

## 问题

完整图谱此前有 5 个连通分量：

- 疾病主题簇 49 个节点；
- 解剖结构簇 29 个节点；
- 孤立节点：主动脉、室间隔、压力。

心脏与冠心病没有直接关系，两个主簇完全分离。

## 新增关系（6 条）

| 关系 | 类型 | 支持陈述 / 来源 |
|---|---|---|
| 冠心病 → 心脏 | `AFFECTS` 影响 | `cad_is_a_common_type_of_heart_disease` / MedlinePlus CAD |
| 冠心病 → 冠状动脉 | `AFFECTS` 影响 | `cad_develops_with_plaque_buildup` / MedlinePlus CAD |
| 动脉粥样斑块累积 → 冠状动脉 | `AFFECTS` 影响 | `plaque_buildup_narrows_coronary_arteries` / MedlinePlus CAD |
| 冠状动脉 → 主动脉 | `PART_OF` 属于 | `coronary_arteries_branch_from_aorta` / NHLBI 血流 |
| 左冠状动脉 → 室间隔 | `SUPPLIES` 供血至 | `left_coronary_supply` / NHLBI 血流 |
| 压力 → 冠心病 | `ABOUT` 关于 | `stress_management_listed_in_cad_prevention` / MedlinePlus CAD |

说明：

- `AFFECTS` 是本轮新增的关系类型，表示疾病或机制影响解剖结构/功能，不表示因果强度或个人风险。
- 压力在来源中仅被描述为生活方式管理建议，未被列为独立危险因素；因此使用中性的 `ABOUT` 连接，而不是 `MAY_CONTRIBUTE_TO`。

## 结果

- 关系总数 99 → 105；候选总数 495 → 501。
- Neo4j 已重新导入：81 Entity / 105 Relation。
- 连通分量 5 → 1；孤立节点 3 → 0。
- 完整图谱 API 返回 81 节点 / 105 关系；关系类型新增「影响 3」。
- 图谱图例与右栏统计同步显示 105 条关系。

叶子节点的连接也已增强：单条关系使用更短的弹簧距离（82，普通 110）和更高的弹力（0.55，普通 0.25），边的宽度与不透明度提高（`is-leaf`），避免只有一条关系的节点在视觉上像孤岛。

截图：`full-graph.png`、`full-graph-leaf.png`。

## 验证

| 检查 | 结果 |
|---|---|
| `validate_content` | PASS；105 Relations |
| `validate_course_content` | PASS |
| 后端 unittest | 113 tests OK |
| OpenAPI 契约 | PASS；23 个操作 |
| 前端 typecheck / build | PASS |
| 前端单测 | 22/22 |
| 图谱物理验收 | 17/17 |
| 完整图谱浏览器检查 | 81 节点 / 105 关系；心脏—冠心病边存在；无 console error |

## 未验证 / 限制

- 关系仍全部为 `draft`，未做医学专项审核。
- `AFFECTS` 是较宽的语义类型，只表达“影响/涉及”，不代表严重程度或因果机制。
- 未做真实目标用户测试。
