# 来源摘要组织稿

本目录存放来源元数据与原创中文摘要的章节组织稿，不复制第三方网页原文。章节引用 `data/seeds/statements.jsonl` 中已登记的 Statement，供确定性切分、嵌入和检索使用。

## 文件格式

每个来源一个 `<sourceId>.json` 文件，包含 `schemaVersion`、`sourceId`、`title`、`url`、`checkedAt`、`licenseNote`、`reviewStatus`、`revision` 与 `sections`。当前记录状态统一为 `approved`。

## 规则

- 正文应为有来源支持的原创摘要，不复制第三方全文、图片或长段文字。
- `sourceId`、`url`、`licenseNote` 与 `checkedAt` 必须与 `data/seeds/sources.jsonl` 一致。
- 每个 `statementId` 必须存在，且该 Statement 的 `sourceIds` 必须包含本文件的来源。
- 每个 `entityId` 必须存在；每节最多 20 个 entity。
- `sectionKey` 使用小写字母、数字和下划线，且在同一来源内唯一；chunk ID 由 `chunk.<sourceSlug>.<sectionKey>` 确定性生成。
- 一节内正文合计不超过 2000 字；超过时拆分为多个章节。
- 一个 chunk 不跨来源；新增来源前先核对 URL、许可、日期及来源登记。

## 工作流

```bash
cd backend
PYTHONPATH=. .venv/bin/python scripts/validate_corpus.py
PYTHONPATH=. .venv/bin/python scripts/ingest_corpus.py --dry-run
PYTHONPATH=. .venv/bin/python scripts/ingest_corpus.py --write
PYTHONPATH=. .venv/bin/python scripts/validate_content.py
```

`ingest_corpus.py` 只做增量追加，不覆盖已有 Statement 或 chunk；生成记录使用正式 `approved` 状态。校验通过表示结构与来源引用满足规则，不表示临床验证。
