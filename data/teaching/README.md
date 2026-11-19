# 固定宣教专题

每个专题以独立 JSON 文件保存，并遵守 `contracts/topic.schema.json`。正式模式只发布 `approved` 内容；显式开启 `CARDIOATLAS_DEMO_MODE=true` 时，课程 API 只展示 `data/demo/course_content_manifest.json` 列出的来源链完整内容，底层记录仍保持原有 `reviewStatus`。专业版和通用版基于同一事实 ID。

当前目录包含冠脉供血、狭窄机制、症状与诊断边界三个课程演示专题。它们依据公开机构来源编写原创短摘要，仍保留 `draft` 状态；课程演示不等于正式发布、临床审核或医疗服务。修改展示范围时，需同步更新课程 manifest 并运行课程内容校验。
