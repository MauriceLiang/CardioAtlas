> **历史记录提示（2026-12-03）**：本文保留编写时的方案、状态和验收记录，不代表当前运行模式或数据状态。项目所有者已将现有内容统一作为正式数据；当前开发进度见 [41_当前开发进度](../delivery/41_当前开发进度.md)（交付目录文档）与 [部署说明](../delivery/32_从零复现与部署运维.md)。

# Sprint 0 / G0 实施记录

**执行日期：** 2026-11-15  
**阶段结论：** Sprint 0 的 S0-01 至 S0-05 完成；G0 素材审计 PASS。满足进入 Sprint 1 的阶段门。  
**仓库状态：** 已在交付包内初始化 Git；未暂存、未提交、未推送。该目录最初没有 Git 基线，`git status` 因此会把既有规格文件和新增实现都显示为 untracked。

**启动方式更新（2026-11-28）：** 项目采用本机安装的 Neo4j；旧容器启动配置已移除，当前启动与复现方式以 [`课程演示快速开始`](course-demo/QUICK_START.md) 和 [`本机开发环境与复现流程`](32_从零复现与部署运维.md) 为准。以下测试结果仍按 2026-11-15 实际情况记录。

## 1. 需求追踪

| 任务 / 需求 | 本阶段实现 | 实际证据与状态 |
|---|---|---|
| S0-01 仓库与依赖策略 | Vue 3/TypeScript/Vite、Python 3.11.16/FastAPI、本机 Neo4j；Node/Python 版本文件和 npm/uv 锁文件 | `npm ci` 离线安装、`uv sync` 安装通过；本阶段未启动 Neo4j。 |
| S0-02 模型与许可审计 / G0 | 获取并原样复制真实 GLB；完成 SHA、GLB 节点/mesh/材质/拓扑计数、许可、来源和映射核查 | [`docs/evidence/asset_audit.md`](../evidence/asset_audit.md)、本地验证脚本及浏览器点选通过；映射仍为 draft。 |
| S0-03 Vue/Three 最小交互 | 首页与 `/explore`；真实 GLB 校验后加载，支持旋转、视角预设、拾取、高亮、重置、路由卸载和重载 | `npm run test:g0` PASS，详情见第 3 节及截图/视频。 |
| S0-04 FastAPI 与 API 基线 | `/api/v1/health`、成功/失败 envelope、request ID、CORS allowlist、Pydantic 响应；生成 `/api/v1/openapi.json` | OpenAPI 机器契约比较覆盖当前已实现的 health 成功与 503 schema。19 条契约路径中还有 18 条待后续 Sprint 实现。 |
| S0-05 运行时机器契约 | Pydantic `Entity.kind`、Relation、VisualAction、场景 ID、错误码；按用户确认以 `contracts/` 为准，不实现冲突示例中的 `Entity.type` 或 `VisualAction.actionId` | Schema 字段/必填项/额外字段和 registry enum 测试通过。 |
| FR-01 / FR-02 / FR-13 | 真实冠脉网格点选、相机交互、材质复原、来源/署名展示 | TC-001 交互证据通过；TC-013 记录 FPS，但 30 FPS 目标未在软件渲染环境达到。 |
| FR-14 / FR-15 | stable entity ID、唯一 API 前缀、health 与统一 404 envelope | 契约和 API 测试通过；FR-15 全站故障状态仍未覆盖。 |
| BE-02 / BE-16（阶段性） | API 装配、健康状态、统一响应与 request ID；未实现完整 observability | 8 项后端测试通过。 |

## 2. 修改文件

- 仓库与依赖：`.gitignore`、`frontend/.nvmrc`、`frontend/package.json`、`frontend/package-lock.json`、`backend/.python-version`、`backend/pyproject.toml`、`backend/uv.lock`、`backend/.env.example`。
- 后端：`backend/app/contracts.py`、`backend/app/assets.py`、`backend/app/main.py`、`backend/scripts/__init__.py`、`backend/scripts/verify_asset.py`、`backend/scripts/verify_openapi_contract.py`、`backend/tests/test_s0.py`。
- 前端：`frontend/index.html`、`frontend/vite.config.ts`、`frontend/tsconfig.json`、`frontend/src/main.ts`、`frontend/src/App.vue`、`frontend/src/router.ts`、`frontend/src/styles.css`、`frontend/src/api/health.ts`、`frontend/src/api/types.ts`、`frontend/src/features/heart3d/HeartCanvas.vue`、`frontend/src/views/HomeView.vue`、`frontend/src/views/ExploreView.vue`、`frontend/scripts/g0-browser-smoke.mjs`、`frontend/public/favicon.svg`、`frontend/public/assets/heart.glb`。
- 数据与交付文档：`data/assets/ATTRIBUTION.md`、`data/assets/model_asset_manifest.json`、`data/assets/mesh_map.json`、`data/registries/canonical_ids.json`、`README.md`、`CHANGELOG.md`、`docs/delivery/32_从零复现与部署运维.md`、本记录、`docs/evidence/asset_audit.md` 和以下三份 G0 运行证据。

## 3. 真实运行与测试结果

| 命令 / 操作 | 结果 |
|---|---|
| `uv run python -m unittest discover -s tests -v`（`backend/`） | **PASS：8/8**。覆盖 health envelope/request ID、404 错误 envelope、CORS allowlist、OpenAPI 路由/契约、Pydantic machine schema、registry enum、真实 GLB hash 与冠脉映射。运行中有 Starlette 提示 `httpx` TestClient 后端未来将弃用的 DeprecationWarning；测试未失败。 |
| `uv run python -m scripts.verify_openapi_contract`（`backend/`） | **PASS**：`/api/v1/health`，`operationId=getHealth`，比对 200/503 response schemas；18 个后续契约路径尚未实现。 |
| `uv run python -m scripts.verify_asset`（`backend/`） | **PASS**：SHA-256 `b80a727d…ac35a946`；GLB v2，2,524,400 bytes，11 meshes，56,404 vertices，96,724 triangles。 |
| `npm run build`（`frontend/`） | **PASS**：`vue-tsc --noEmit` 和 Vite production build 通过。3D 路由 chunk 为 596.90 kB（151.89 kB gzip），Vite 发出大 chunk 警告；3D 路由为按需加载。 |
| `npm run test:g0`（前后端已启动） | **PASS**：Chrome Headless 157 / SwiftShader，1440×900；左右冠脉都通过真实鼠标点选映射；旋转距离 7.24；10 次选择/重置后材质数回到基线；11 geometries、96,724 triangles；路由离开释放 canvas、重进加载；无 JS、console 或 HTTP 错误。 |
| `GET /api/v1/health`（Uvicorn 实际进程） | **PASS：HTTP 200**，返回真实 `degraded`、`graph=not_integrated`、`content=not_loaded`、`visual_asset=verified`，含 `request_id`。 |

Playwright 当前环境测得约 **15 FPS**，使用 SwiftShader 软件渲染，低于 NFR-02 的 30 FPS 参考目标。该结果只说明此测试环境的表现；真实桌面 GPU 性能尚未验证，不据此宣称达到目标。

## 4. 启动与测试命令

分别打开两个终端：

```bash
cd backend
uv sync
uv run uvicorn app.main:app --host 127.0.0.1 --port 8001
```

```bash
cd frontend
npm ci
npm run dev
```

浏览器打开 `http://127.0.0.1:5174/`。运行自动检查：

```bash
cd backend
uv run python -m unittest discover -s tests -v
uv run python -m scripts.verify_openapi_contract
uv run python -m scripts.verify_asset
```

```bash
cd frontend
npm run build
npm run test:g0
```

`test:g0` 需要前后端服务都在运行；结果写入 `docs/evidence/`。

## 5. 来源、许可和医学边界

- 模型来源为 [OrganUI Heart](https://github.com/organui/heart-3d)，其模型来源/转换说明见 [MODEL_PROVENANCE.md](https://github.com/organui/heart-3d/blob/main/docs/MODEL_PROVENANCE.md)。上游 GLB 的底层 BodyParts3D 4.0 素材按 [官方许可页](https://dbarchive.biosciencedbc.jp/en/bodyparts3d/lic.html)标示为 CC BY 4.0；已按要求署名并保留来源与转换说明。该模型许可与 OrganUI 应用代码许可分开处理。
- 当前 GLB 只有分组冠脉 mesh，不能点选独立分支；参考模型没有患者特定病灶或狭窄几何。两侧 mesh 映射保持 `draft`，未经过临床解剖审核。
- 当前界面不接收个人健康描述，不发送健康文本到模型，不提供个人诊断或治疗建议。首页“不评估个人症状”的边界表述已对照 [NHLBI 冠心病症状资料](https://www.nhlbi.nih.gov/health/coronary-heart-disease/symptoms)和 [AHA 心梗警示症状资料](https://www.heart.org/health-topics/heart-attack/warning-signs-of-a-heart-attack)；本 Sprint 未建立可发布的医学知识实体/关系。
- 本阶段没有启动 Neo4j，也未执行图谱集成测试。当时开发机的 Neo4j 为 `2026.10.2`，与计划中的 `5.26 LTS` 不同，因此没有将其结果记作目标版本验证。

## 6. 未完成项与风险

- **S0 已完成，G0 PASS；进入 Sprint 1。** Neo4j 5.26.33 的真实启动、约束、幂等导入和来源路径尚待 Sprint 1。
- 3D 软件渲染当前 15 FPS；真实 GPU 目标验证待完成。生产构建仍报告 596.90 kB 的按需 3D 路由 chunk。
- 其余 18 条 OpenAPI 路径、P0 其余六页、Neo4j 知识图谱、症状/机制/图谱/检索/LLM、宣教固定脚本均尚未实现。
- 需要医学专业人员审核结构映射和任何后续公开医学陈述。所有尚未审核内容应保持 draft，不纳入发布 seed。
- `TC-014` 干净机器全流程复现未执行。

## 7. G0 证据

- 首页健康状态：[`docs/evidence/g0-home.png`](../evidence/g0-home.png)
- 3D 模型和结构列表：[`docs/evidence/g0-heart-explorer.png`](../evidence/g0-heart-explorer.png)
- 实测结果 JSON：[`docs/evidence/g0-browser-results.json`](../evidence/g0-browser-results.json)
- 浏览器交互录屏：[`docs/evidence/g0-demo.webm`](../evidence/g0-demo.webm)
