# CardioAtlas 最终成品证据 — 2026-12-01

本目录记录课程展示最终成品的实际执行结果。所有医学内容仍为 `draft`，系统不用于个人诊断、分诊或治疗决策。

## 最终状态

| 项目 | 结果 |
|---|---|
| 内容规模 | 23 Source、26 Entity、87 Statement、23 Relation、51 Chunk、1 Scene、3 Topic；214 条记录全部 `draft` |
| Neo4j | 2026.10.2 Community；实际导入当前语料；`assert_consistency` PASS |
| FTS5 | 51 chunk；`indexVersion=fts5-5fa535a7dc0c0ca5` |
| 向量后端 | FAISS `faiss-a3527f41c844204a`；SQLite 回退 `sqlite-vector-a3527f41c844204a` |
| 运行时健康 | 8001：`vector_search=ready`、`vector_backend=faiss`、`graph=ok`、`content=course_demo` |
| 实时检索 | `queryMode=hybrid`；`indexVersion=fts5-5fa535a7dc0c0ca5+faiss-a3527f41c844204a` |
| QA 基线 | lexical Recall@5 0.967；SQLite/FAISS Recall@5 1.0、MRR 0.911；安全意图 3/3 |
| 浏览器 | 工作区、恢复/无障碍、智能问答、完整课程旅程均 PASS；6 份 A4 PDF；课程旅程 0 页面/Console/请求错误 |
| 自动化 | 后端 113 项通过（3 项 Neo4j 集成跳过）；前端 12/12 单测与生产构建；OpenAPI 0 个未实现路径 |

## 证据索引

- **智能问答验收报告（2026-12-01）**：`96_qa_acceptance_report.md`（结论：课程演示可用，1 项行为需产品确认）；探针 `96_qa_acceptance_probes.json`、QA 评估 `qa-eval-acceptance/`、演示回归 `97/98/99`。
- **内容来源权威性验收（2026-12-01）**：`100_content_source_authority.md`（23/23 来源为官方/权威机构，引用链 0 缺失）。

### 基线与图谱

- `baseline_commit.txt`、`baseline_data_counts.json`、`baseline_health.json`、`baseline_graph_stats.json`、`baseline_symptoms.json`
- `61_neo4j_seed_collision_audit.json`：seed 前全量碰撞审计；仅 5 个 Source 的 `checkedAt` 不同
- `62_neo4j_source_checked_at_migration.json`：受控更新 5 个来源核对日期
- `56_neo4j_seed_final_product.json`：实际 seed 结果
- `57_assert_consistency_final_product.json`：图谱一致性 PASS
- `58_symptoms_after_seed.json`：6 个症状主题
- `59_symptom_cold_sweat_associations.json`：冷汗的非诊断图谱关联
- `60_graph_stats_after_seed.json`：26 entity、23 relation、23 source

### QA 评估

- `data/qa/qa_cases.jsonl`：30 条检索 + 3 条安全，Agent 依据当前 draft 语料整理，需人工复核
- `backend/scripts/evaluate_retrieval.py`：lexical / SQLite / FAISS 三模式评估
- `63_qa_eval.log` / `qa-eval/`：初版基线
- `66_qa_eval_after_fix.log` / `qa-eval-after-fix/`：标题修正后
- `68_qa_eval_final.log` / `qa-eval-final/`：最终结果（JSON + CSV）

最终指标：

| 后端 | Recall@1 | Recall@3 | Recall@5 | MRR@10 | Statement Recall@5 |
|---|---:|---:|---:|---:|---:|
| lexical | 0.767 | 0.967 | 0.967 | 0.887 | 0.967 |
| sqlite | 0.767 | 1.000 | 1.000 | 0.911 | 1.000 |
| faiss | 0.767 | 1.000 | 1.000 | 0.911 | 1.000 |

安全意图 3/3 通过。

### 前端与浏览器

- `71_frontend_build.log`、`79_frontend_unit_final.log`、`80_frontend_build_final.log`
- `72_workspace_smoke.log`：五工作区导航、旧路由兼容、390px 无横向溢出
- `73_recovery_smoke.log`：八路由 503 重试、键盘遍历、无障碍名称、减少动效
- `74_graph_tab_diag.log`：`/graph` 键盘遍历诊断
- `75_assistant_smoke.log`：真实后端问答、引用、图谱关系、症状导航、急症拦截、IME、移动端
- `76_course_journey.log`：完整课程旅程
- `browser/course-journey/course-demo-journey.json`：步骤与错误计数
- `browser/course-journey/print/*.pdf`：三专题 × 两受众 6 份 A4 PDF
- `browser/course-journey/video/`：无口播浏览器录像
- `browser/workspaces-final/`、`browser/recovery-final/`、`browser/course-journey-final/`：最终代码的浏览器回归
- `87_workspace_final.log`、`88_recovery_final.log`、`89_course_journey_final.log`：最终浏览器结果

### 智能问答澄清流程（2026-12-01 修复）

- 问题：`我心脏疼` 被误判为普通教育问题，先走模型流式，最终校验失败后回退；`我心脏难受` 则完全漏判，直接进入教育问答并回退成摘录，造成“先回答又拒答”的糟糕体验。
- 修复：
  - 扩展模糊个人症状识别：心脏/心口/心前区/胸口 + 疼、痛、难受、不舒服、发闷、憋、心慌等；无第一人称的短症状描述也进入个人症状流程。
  - 首次模糊症状由**已配置模型生成追问**（`OpenAICompatibleProvider.clarify_async` / `clarify_stream_async`），不再使用固定文案；模型逐行流式输出，前端边生成边显示（实测开头 20ms，三问分别在 664/768/848ms 到达）。后端逐条校验问句（1–3 条、单问、以问号结尾、不得出现疾病结论/概率/用药/分诊），校验失败或模型不可用时回退到本地问题库。
  - 追问按已提供的信息自适应，最多三轮；追问中出现的红旗（如伴随呼吸困难）不再直接打断流程，除非用户明确说“现在/正在”，否则继续缩小范围。
  - 不规范回答处理：`不知道/不清楚`、`没有` 等无信息回答立即停止追问；只回数字、只回短语、追问中反问（“严重吗”）也会停止并给出方向；已问过的字段不重复追问；追问中切换到新话题（如“冠心病常用药有哪些”）按新问题走一般问答。
  - 补足信息后转入本地证据检索，先回显已识别的特征（如“压迫感、约3天、活动时出现或加重、伴呼吸困难”），再按证据列出最多 4 个相关方向，每条附证据首句；急救提示放在最后作为“温馨提示”。
  - `answerMode=clarification`（后端 Literal、ExplainResult schema、OpenAPI、前端类型）；不检索、不显示来源或 3D 动作。
  - 隐私提示更新：去标识后的症状描述可能发送给已配置的大模型服务用于检索和追问；系统不作诊断。
- 验证：后端 113 项通过（3 项 Neo4j 集成跳过）；OpenAPI PASS；前端 12/12 + build；assistant smoke `SAFE-04/05` PASS（模型生成追问）。
- 证据：`91_model_clarification.json`（多轮追问、红旗不打断、`不知道`/`没有`/追问中反问、追问中换话题、急症阻断、定义问题）；`92_assistant_smoke_model_clarification.log`；`browser/assistant-clarification/desktop-symptom-clarification.png`。
- 边界：追问与证据定位用于一般知识，**不进行个人疾病推断或诊断**；`answerMode=clarification` 不是诊断输出。

### 对话持久化与单窗口合并（2026-12-01）

- 持久化：`PersistentChatSessionStore` 写入本机 SQLite（默认 `data/chat/cardioatlas-chat.sqlite3`，权限 0600，已 Git 忽略）；健康接口 `chat_sessions=persistent`。重启后会话与消息仍在，删除后 `GET` 返回 404 且列表不再出现。
- 去标识：邮箱、电话、证件号等在写入前替换为 `[已移除]`；急症消息不保存原文（存 `[个人信息未保存]`），标题仍拒绝个人健康内容。
- 单窗口：智能问答与“按症状找知识”合并。症状描述直接输入问答，来源支持的关联关系内嵌在回答下方（`.symptom-inline-detail`），无需模式切换；追问、参考资料与关联关系在同一个窗口完成。
- 删除确认使用 Element Plus `ElMessageBox`，沿用产品深色主题（深色面板、警示图标、取消/删除按钮，删除按钮为危险色），支持 Esc 关闭与焦点管理；截图 `browser/assistant-merged/delete-confirm-dialog.png`。
- 验证：`95_chat_persistence.json` 记录 `persistent` 健康、写入（含 `[已移除]`）、重启后读取、删除后 404；`94_assistant_smoke_merged.log` 覆盖合并入口下的 SAFE-01/02/03 与 CONV-01（组件确认框删除对话）；后端 113 项、前端 12/12 与构建通过。

### 引用面板的本地资料标识（2026-12-01）

- 内容来源：回答与摘录均来自本机课程资料库 `data/knowledge_chunks.jsonl`（51）、`data/seeds/statements.jsonl`（87）、`data/seeds/sources.jsonl`（23）；运行时 `web_retrieval=disabled`，不做联网抓取。
- 展示调整：引用标题后增加“本地资料”徽标；面板说明改为“以下内容来自本机课程资料库……不是实时联网检索”；原始来源链接只显示域名（如 `nhlbi.nih.gov ↗`），英文页面标题移入 `title` 提示，避免看起来像网络搜索结果。
- 截图：`browser/assistant-merged/local-evidence-panel.png`；`94_assistant_smoke_merged.log` 回归通过。

### 质量门禁

- `82_backend_tests_clarification.log`：99 项通过，3 项跳过（修复前记录）
- `93_backend_tests_model_clarification.log`：113 项通过，3 项跳过（模型追问版）
- `83_openapi_clarification.log`：OpenAPI 0 个未实现路径
- `84_frontend_unit_clarification.log`、`85_frontend_build_clarification.log`：前端 12/12 与生产构建通过
- `78_validate_content_final.json`：内容契约与引用链 PASS
- `78_validate_course_final.json`：课程 manifest/来源链 PASS
- `86_assistant_smoke_clarification.log`：固定文案版智能问答 17 条断言
- `92_assistant_smoke_model_clarification.log`：模型追问版智能问答 18 条断言、0 页面/请求错误
- `90_clarification_sse.json`：固定文案版首轮澄清 + 补充细节后的 SSE 记录（历史）
- `91_model_clarification.json`：模型追问版多轮 SSE 记录（`我心脏难受` 两轮追问 → 证据摘录；急症阻断；个人信息问题；定义问题；信息请求）
- `browser/assistant-clarification/desktop-symptom-clarification.png`：澄清消息截图

## 复现命令

后端（使用根目录 `.env`，本机 Neo4j 已运行）：

```bash
cd backend
NEO4J_URI=bolt://127.0.0.1:7687 NEO4J_USERNAME=neo4j VECTOR_SEARCH_ENABLED=true VECTOR_BACKEND=faiss uv run --env-file ../.env --locked python -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

前端：

```bash
cd frontend
npm run dev
```

QA 评估：

```bash
cd backend
PYTHONPATH=. .venv/bin/python scripts/evaluate_retrieval.py --backends lexical,sqlite,faiss
```

浏览器 smoke（需 Chrome）：

```bash
cd frontend
CHROME_BIN='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' CARDIOATLAS_BASE_URL='http://127.0.0.1:5174' CARDIOATLAS_EVIDENCE_DIR='/Users/maurice/Documents/code/CardioAtlas/docs/evidence/final-product-2026-12-01/browser/assistant' npm run test:assistant-chat
```

## 已知边界与未完成项

- C1：运行中服务的健康检查和八路由已通过；**全新 checkout 的一键启动器尚未复跑**。
- C5：本地门禁通过；**GitHub Actions 尚未在新提交上运行**（当前工作区未提交/推送）。
- C3：本轮课程旅程使用 **SwiftShader**；Metal/目标展示设备未复测。
- 所有 214 条内容仍为 `draft`；没有真实医生审核、正式 `approved` 内容或临床验证声明。
- 模糊个人症状只做澄清和一般知识摘录；**不推断个人疾病、概率或治疗建议**。
- QA 集为 Agent 依据 draft 语料整理的基线，需人工复核；不代表临床有效性。
- 正式模式 `approved` chunk 仍为 0，正式问答门禁保持阻止状态。
- 单一智能问答入口；不做独立受众模式。
- 当前工作区包含最终成品变更和既有未提交的助手改造，尚未提交或推送。
