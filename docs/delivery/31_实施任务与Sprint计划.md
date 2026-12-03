> **历史记录提示（2026-12-03）**：本文保留编写时的方案、状态和验收记录，不代表当前运行模式或数据状态。项目所有者已将现有内容统一作为正式数据；当前开发进度见 [41_当前开发进度](../delivery/41_当前开发进度.md)（交付目录文档）与 [部署说明](../delivery/32_从零复现与部署运维.md)。

# 31 Agent 可执行任务清单、依赖顺序与每阶段验收

> 适合拆成 Agent 子任务/PR。**仅为计划**，时间按实际团队进度确定，不能拿“1周完成”当验收。

> 当前实测状态（2026-11-15）：Sprint 0 G0 通过；Sprint 1 G1 未通过，24 条内容均为 draft；Sprint 2/3 有可运行代码但未完成验收；Sprint 4 自动化子集通过，阶段验收未通过。证据见 `36`–`40` 实施记录。下面未勾选项仍未通过完整阶段门；部分代码已实现不等于 task 完成。

## Sprint 0 — 仓库/模型/契约基线（最高优先级）

- [x] `S0-01` 初始化 `frontend/`,`backend/`,`data/`,`docs/`,`contracts/`；Git、ignore、Node/Python/Neo4j 依赖版本策略。
- [x] `S0-02` 获得心脏 GLB 并核对授权；导出 mesh 清单、SHA-256、真实冠脉网格 IDs、版权文件；无法通过必须出变更提案。
- [x] `S0-03` 建立 Vue 3/Three.js 路由最小演示：加载、旋转、点选、重置、切换路由释放资源。
- [x] `S0-04` 构建 FastAPI、统一响应模型、`/api/v1/health`、环境变量和 `.env.example`；自动生成 OpenAPI 并与合同比对。
- [x] `S0-05` 冻结 canonical ID/Scene/VisualAction 与错误码；将 `contracts/` 转为运行类型。
- **验收**：可真实运行的一页 3D + health；素材审计和接口类型检查通过，旧版 `archive` 仅保留不参与构建。

## Sprint 1 — 知识基础与真实 API

- [ ] `S1-01` 内容团队填充/核对 Sources、Statements、Entities、Relations；记录审核人、限制和出处。
- [x] `S1-02` 建 Neo4j 约束/幂等导入/查询与统计；错误方向和无来源关系校验（本机 Neo4j 实测；见 Sprint 1 记录）。
- [ ] `S1-03` 实现 `CatalogService`, `GraphService`, `VisualService` 和各自 API；整合 3D 显示内容。
- [x] `S1-04` 实现 `/atlas`、`/graph` 与结构深链（深链加载已实测；尚无已审核内容可验证正常图谱展示）。
- **验收**：真实 Cypher 截图、两次 seed 节点数不变、sourceId 追溯、3D 结构双向查询。

## Sprint 2 — 医学主题视觉闭环

- [ ] `S2-01` 实现 `SymptomService` 预设知识卡+安全说明；`/symptoms` 与关联图谱。
- [ ] `S2-02` `MechanismService` + 原理动画：healthy/plaque/narrowed/reduced_supply_concept、暂停/重播/阶段深链。
- [ ] `S2-03` `PresentationService`：三套审校专题、专业/患者双版、Teach-back、打印 A4。
- [ ] `S2-04` 完成首页/探索/症状/机制/图谱/百科/宣教共 7 页的真实业务互动。
- **验收**：不启动 LLM 也能演示症状→证据→结构→狭窄动画→打印；示意标识和权限无误。

## Sprint 3 — RAG + AI 技术闭环

- [ ] `S3-01` 本地 FTS5/Chroma index 构建；记录中文 embedding 模型版本与许可，检索回归测试。
- [ ] `S3-02` `SafetyService` 急症和个人诊断拦截；`LLMClient` 配置切换/超时与脱敏。
- [ ] `S3-03` `AssistantService` 合并 graph+retrieval、输出 JSON、引文/视觉动作白名单、拒答/降级。
- [ ] `S3-04` 实现 `/assistant` 与模型/机制联动，完成 8 个 P0 页面。
- **验收**：正常、无证据、急症、LLM断网、伪 citation/mesh 六类场景全部真实执行。

## Sprint 4 — 测试、视觉收尾、课程材料

- [ ] `S4-01` 单元/集成/契约/E2E、安全用例，记录原始结果。
- [ ] `S4-02` 1440×900、1366×768、鼠标/键盘、低动画、打印检查；卡片间距和控件质量复核。
- [ ] `S4-03` 样本任务 U1–U5 可用性测试，不虚构改进比率。
- [ ] `S4-04` clean checkout 复现，锁定包版本/镜像和数据 hash，写书稿式报告、截图、演示视频（少于10分钟）。
- **验收**：全部 P0 DoD；P1 只在核心质量达标后考虑。

## 每个任务的 PR 模板

`目标 → 关联 FR/BE/TC → 变动路径 → 数据/契约影响 → 实际命令 → 通过/失败证据 → 截图 → 医学/版权风险 → 回滚方式`。任何任务在缺少实际运行证据时不得标记 Done。
