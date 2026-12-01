# 清洗后语料目录

本目录存放**经过核对的原创中文摘要组织稿**，不是第三方网页原文。它按来源和章节组织现有 `Statement`，供后续确定性切 chunk、嵌入和检索使用。

## 文件格式

每个来源一个 JSON 文件：`<sourceId>.json`。

```json
{
  "schemaVersion": "1.0.0",
  "sourceId": "source.nhlbi_chd_symptoms",
  "title": "Coronary Heart Disease Symptoms",
  "url": "https://www.nhlbi.nih.gov/health/coronary-heart-disease/symptoms",
  "checkedAt": "2026-11-30",
  "licenseNote": "只保存来源元数据与原创短摘要；不复制网页图片、视频或整段说明文字。",
  "reviewStatus": "draft",
  "revision": "0.1",
  "sections": [
    {
      "sectionKey": "symptom_spectrum",
      "heading": "冠心病可能相关的常见表现",
      "statementIds": [
        "statement.chd_may_include_chest_discomfort"
      ],
      "entityIds": [
        "condition.coronary_heart_disease",
        "symptom.chest_discomfort"
      ]
    }
  ]
}
```

## 规则

- 事实正文只来自 `data/seeds/statements.jsonl` 中已登记的原创摘要；本目录不复制第三方全文、图片或长段文字。
- `reviewStatus` 只能是 `draft`。本目录与导入脚本都不会把任何记录改为 `approved`。
- `sourceId`、`url`、`licenseNote` 必须与 `data/seeds/sources.jsonl` 的登记一致。
- 每个 `statementId` 必须存在，且该 Statement 的 `sourceIds` 必须包含本文件的 `sourceId`。
- 每个 `entityId` 必须存在；每节最多 20 个 entity。
- `sectionKey` 只能使用小写字母、数字和下划线，且在同一个来源文件内唯一；chunk ID 由 `chunk.<sourceSlug>.<sectionKey>` 确定性生成。
- 一节内所有 Statement 的正文合计不超过 2000 字；超过时拆成多节。
- 一个 chunk 不跨来源；不同来源的章节必须放在不同文件中。
- 新增来源前，先在 `data/seeds/sources.jsonl` 登记，并核对 URL、许可和 `checkedAt`。

## 工作流

```bash
cd backend
PYTHONPATH=. .venv/bin/python scripts/validate_corpus.py
PYTHONPATH=. .venv/bin/python scripts/ingest_corpus.py --dry-run
PYTHONPATH=. .venv/bin/python scripts/ingest_corpus.py --write
```

`ingest_corpus.py` 只做增量追加，不覆盖已有 Statement 或 chunk；写入前必须通过 `validate_content.py` 和 `validate_course_content.py`。
