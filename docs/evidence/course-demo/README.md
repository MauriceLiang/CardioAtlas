# 课程展示实测证据

> 实测日期：2026-11-18（Asia/Shanghai）
>
> 目标设备：MacBook Pro M1 Pro
>
> 范围：课堂软件演示，不是医疗服务。没有真实患者资料、临床审核或教师用户研究。

## 实测环境

| 项目 | 实际环境 |
|---|---|
| OS / GPU | macOS 15.7.7 / Apple M1 Pro |
| 浏览器 | Chrome 158；WebGL renderer `ANGLE (Apple, ANGLE Metal Renderer: Apple M1 Pro, Unspecified Version)` |
| 视口 | Playwright 1440 × 900 |
| 前端 | Node 24.22.3、npm 11.19.1；项目 `.nvmrc` 为 24.22.1 |
| 后端 | Python 3.11.16、uv 0.13.9；项目锁定 Python 3.11.16 |
| 图数据库 | 临时隔离 Neo4j Community 2026.10.2；监听回环临时端口，数据目录只在 `/private/tmp/cardioatlas-course-neo4j-20261118` |
| Compose | **未测**：本机无 Docker CLI；未连接或改动任何其他 Neo4j 数据库 |

## 结果摘要

- 后端 unittest：**45/45 通过**，包括隔离 Neo4j 正式模式 draft 门禁和课程预览集成测试；见 [`backend-tests.log`](backend-tests.log)。
- OpenAPI 契约检查：**PASS**，核对 19 个 API operation，0 个未实现契约路径；见 [`openapi-contract.json`](openapi-contract.json)。
- 数据迁移、幂等种子导入、课程校验、FTS5 建索引均通过；课程索引 23/23 chunks；见 [`data-pipeline.log`](data-pipeline.log)、[`content-validation.json`](content-validation.json)。
- 前端单元测试：**3/3 通过**；Vue 类型检查与 Vite 生产构建通过；见 [`frontend-tests.log`](frontend-tests.log)。构建有 `HeartCanvas` 分包超过 500 KB 的性能提示。
- API 健康状态实际返回课程模式、Neo4j `ok`、retrieval `ready`；见 [`api-health.json`](api-health.json)。实际课程 mesh 清单见 [`visual-manifest.json`](visual-manifest.json)。
- 完整 UI 点击旅程 **PASS**，覆盖首页、症状来源、关系图/百科、3D 冠脉定位、四步机制、带引用摘录、急症拦截、三个专题 × 两种受众的 6 份 PDF。页面错误、Console error、失败请求、HTTP 错误均为 0；见 [`course-demo-journey.json`](course-demo-journey.json)。录像为无口播的当前浏览器自动旅程，不是教师演练或真人用户测试。
- G0 **PASS**：Metal renderer，实测 60 FPS；模型 6,917,536 bytes；主页模型 ready 524 ms、G0 整段到模型就绪 1,162 ms、组件实测 asset load 51 ms；左冠脉列表选中、右冠脉画布拾取、拖动旋转、10 轮两冠脉选择及复位、返回后资源释放和重新进入均通过。复位后 owned materials 回到基线；见 `g0/test-results/g0-browser-results.json`、`g0/screenshots/`、`g0/traces/g0-demo.webm`。
- 6 份讲义均 1 页 A4；每份引用、课程用途和非诊断说明完整可读，无裁切、空白页或分页孤段；逐份见 [`print/pdf-visual-inspection.md`](print/pdf-visual-inspection.md)、[`print/pdfinfo.log`](print/pdfinfo.log) 和 6 张渲染页 PNG。
- 生产依赖审计 0 项；完整依赖树有 6 项 high，来自 build/dev 工具链中的 `picomatch`。最终 Nginx runtime image 只复制 `dist`；完整依赖风险仍需随交付注明。原始审计见 [`npm-audit-full.json`](npm-audit-full.json)（退出码 1，见 [`npm-audit-full-status.txt`](npm-audit-full-status.txt)）和 [`npm-audit-production.json`](npm-audit-production.json)。

## 可复核命令

在 backend `cwd` 使用隔离 Neo4j 凭据运行：

```bash
uv sync --locked
uv run --locked python -m unittest discover -s tests -v
uv run --locked python -m scripts.migrate
uv run --locked python -m scripts.seed_graph
uv run --locked python -m scripts.validate_course_content
uv run --locked python -m scripts.build_course_index
```

在 frontend `cwd` 运行：

```bash
npm ci
npm run test:unit
npm run build
CHROME_BIN='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' CARDIOATLAS_BASE_URL=http://127.0.0.1:5174 CARDIOATLAS_WEBGL_BACKEND=metal CARDIOATLAS_EVIDENCE_DIR=docs/evidence/course-demo/g0 npm run test:g0
CHROME_BIN='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' CARDIOATLAS_BASE_URL=http://127.0.0.1:5174 CARDIOATLAS_COURSE_EVIDENCE_DIR=../docs/evidence/course-demo COURSE_DEMO_HEADLESS=false COURSE_DEMO_GPU=true npm run test:course-demo-journey
```

当前机器没有 Docker，不能用本地运行结果替代 Compose 冷启动或 Windows PowerShell 验收。当前分支 CI 结果要在推送后追加，不把历史 workflow #25 写成当前分支结论。
