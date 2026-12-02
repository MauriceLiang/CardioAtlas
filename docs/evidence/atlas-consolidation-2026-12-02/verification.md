# 2026-12-02 医学百科合并与专题移除

## 范围

- 医学百科合并为单一知识目录 `/atlas`：疾病条目详情新增「常见表现」，症状条目详情新增「相关疾病主题」，均来自现有 `MAY_PRESENT_WITH` 关系。
- 移除 `/atlas/symptoms`、`/atlas/topics` 及其视图、路由、子导航。
- 移除专题数据 `data/teaching/`（12 个专题）、专题/讲义/打印 API、契约、前端打印与 PDF 流程。
- 移除后端 `GET /api/v1/symptoms`、`/symptoms/{id}/associations`、`/present/topics*` 与相关仓储方法。
- `/symptoms` 兼容重定向到 `/atlas?entityId=...`，`/present` 重定向到 `/atlas`。
- 更新 `AGENTS.md`、README、契约说明、数据说明和当前页面规格；历史交付记录保留并注明范围变化。

## 结果

| 命令 | 结果 |
|---|---|
| `python -m scripts.validate_content` | PASS；24 Source / 81 Entity / 198 Statement / 99 Relation / 92 KnowledgeChunk / 1 Scene |
| `python -m scripts.validate_corpus` | PASS；92 chunks |
| `python -m scripts.validate_course_content` | PASS；495 条候选全部 `draft` |
| `python -m scripts.verify_openapi_contract` | PASS；22 个操作，0 个未实现契约路径 |
| 后端 unittest | 113 tests OK（3 项 Neo4j 集成按环境跳过） |
| 前端 `npm run test:unit` | 12/12 |
| 前端 `npm run build` | 通过 |
| s2 浏览器冒烟 | PASS；81 个目录条目；390px 无横向溢出 |
| s6 恢复与可访问性 | PASS；6 个路由；无 console error、无未命名控件、键盘可达全部可见控件 |
| workspace-navigation | PASS；5 个工作区；旧路由重定向正确 |
| course-demo-browser-smoke | PASS；`/`、`/atlas`、`/graph`、`/flow`、`/assistant`、`/explore` |
| course-demo-journey | PASS；9 个步骤，含目录到图谱、3D 定位和急症拦截 |
| s7 fixture 旅程 | PASS；目录条目 → 来源 → 图谱 → 3D |
| 智能问答症状关联 | PASS；输入“胸部不适”后展开关联知识，来源与图谱边可见，“查看知识条目”指向 `/atlas?entityId=symptom.chest_discomfort` |

## 内容与治理

- 专题移除后，课程候选总数为 495：24 Source、81 Entity、198 Statement、99 Relation、92 KnowledgeChunk、1 Scene。
- 所有内容仍为 `draft`；`reviewStatusMutationAllowed` 保持 `false`，未把任何记录改为 `approved`。
- 症状与疾病的关系仍由既有 Statement 和 Source 支持，未新增无来源关联。
- 条目详情的症状区块带有“仅用于一般知识学习，不能判断个人是否患病”的说明。

## 未验证 / 限制

- 未做真实目标用户测试或临床有效性测试。
- 未重新导入 Neo4j：本次未改动 Source/Entity/Statement/Relation/Scene，专题数据原本不进入图谱。
- 未重跑 QA 检索评测：chunk 与来源链未变化。
- 历史 `docs/evidence/` 中 2026-12-02 之前包含专题与 PDF 的记录保持原样，仅作为历史交付证据。
- 前端冒烟复用了本机已在 5174 运行的 Vite 开发服务器；构建产物另行通过 `npm run build` 验证。
