# 医学百科详情介绍扩充验收

## 改动

- 为课程 manifest 中全部 23 个实体增加按主题组织的医学介绍，每条含 4–5 个小节，覆盖结构位置、血流连接、功能和与冠心病的通用关系。
- 介绍使用原创概述，并逐条绑定现有 NHLBI/NCBI 来源 ID；所有课程文章及来源仍为 `draft`，只在显式课程演示模式且实体、来源均在 manifest allowlist 时返回。
- 详情页展示介绍章节，并将介绍来源并入折叠来源列表。当前条目没有真实图谱关系时隐藏“知识关联”区，避免空关系提示占位。
- 更新 OpenAPI `EntityData` 契约和课程内容校验器，校验介绍的实体覆盖、来源 allowlist、章节结构与草稿状态。

## 医学资料核对

本轮新增概述对照公开资料核对，未复制来源原文：

- [NHLBI：What the Heart Looks Like](https://www.nhlbi.nih.gov/health/heart/anatomy)
- [NHLBI：How Blood Flows through the Heart](https://www.nhlbi.nih.gov/health/heart/blood-flow)
- [NHLBI：Coronary Heart Disease Causes and Prevention](https://www.nhlbi.nih.gov/health/coronary-heart-disease/causes)
- [NHLBI：Coronary Heart Disease Symptoms](https://www.nhlbi.nih.gov/health/coronary-heart-disease/symptoms)
- [NCBI Bookshelf：Anatomy, Thorax, Heart Aorta](https://www.ncbi.nlm.nih.gov/books/NBK538140/)
- [NCBI Bookshelf：Anatomy, Thorax, Heart Arteries](https://www.ncbi.nlm.nih.gov/books/NBK470522/)

内容是通用学习材料，不表示模型包含患者病变，不用于个人诊断或治疗判断；未修改任何 `reviewStatus`。

## 实际运行结果

| 检查 | 命令 | 结果 |
|---|---|---|
| 后端完整单测 | `backend/.venv/bin/python -m unittest discover -s tests -v` | 58 项通过，3 项因未启动 Neo4j 而跳过；日志见 [`backend-tests.log`](backend-tests.log) |
| 医学百科内容与来源校验 | `backend/.venv/bin/python -m scripts.validate_course_content` | PASS；23 篇介绍，manifest 16 个来源、23 个实体；见 [`content-validation.json`](content-validation.json) |
| OpenAPI 契约 | `backend/.venv/bin/python -m scripts.verify_openapi_contract` | PASS；20 个 API operation，0 个未实现契约路径；见 [`openapi-contract.json`](openapi-contract.json) |
| 前端单测 | `cd frontend && npm run test:unit` | 6/6 通过；日志见 [`frontend-tests.log`](frontend-tests.log) |
| 前端类型检查与生产构建 | `cd frontend && npm run build` | PASS；Vite 提示现有 `HeartCanvas` 代码块超过 500 KB，构建成功；见 [`frontend-build.log`](frontend-build.log) |
| 差异格式 | `git diff --check` | PASS |
| 仓库文件 SHA-256 清单 | `shasum -a 256 -c MANIFEST.sha256` | 319/319 PASS；包含本轮内容、代码、文档和运行证据。 |

## 未完成的浏览器验收

没有保存本轮截图。Playwright 尝试使用本机 Chrome 打开桌面页时，Chrome 子进程以 `SIGABRT` 退出；内置浏览器状态读取也超时。当前没有运行 Neo4j/API，因此无法完成带真实课程数据的端到端页面交互。以上浏览器视觉与真实 API 验收仍标记为未测，本记录不复用早期截图作为本轮结果。
