# 内容来源权威性验收 — 2026-12-01

> **历史状态说明（2026-12-03）：** 本文件记录当时的数据状态与验收规则。项目所有者已于 2026-12-03 明确指定现有数据统一作为正式数据，因此本文中的 `draft` 状态与“不得改为 `approved`”仅为历史记录，已由当前项目指令取代。最新状态见 [当前开发进度](../../delivery/41_当前开发进度.md)。来源权威性与原创摘要记录仍可作为背景证据。

**验收规则（项目所有者 2026-12-01 确认）：** 课程内容只要来源为官方或权威机构，并保留原创中文摘要与完整引用链，即视为内容验收通过；不要求临床医生签字。记录仍保持 `draft`，不改为 `approved`，也不声明临床审核。

## 结论

**通过。** 23 个来源全部属于官方/权威机构；87 条 Statement、51 个 KnowledgeChunk、23 条 Relation 均可追溯到这些来源，缺失引用 0，域名越界 0。

## 来源清单

| 机构 | 域名 | 来源数 | 支撑的 Statement | 支撑的 Chunk |
|---|---|---:|---:|---:|
| 美国 NIH / NHLBI | www.nhlbi.nih.gov | 7 | 41 | 31 |
| 美国 NLM / NIH MedlinePlus | medlineplus.gov | 4 | 28 | 13 |
| NCBI Bookshelf | www.ncbi.nlm.nih.gov | 9 | 0 | 0 |
| 美国心脏协会 AHA | www.heart.org | 1 | 1 | 1 |
| 美国 AHRQ | www.ahrq.gov | 1 | 1 | 1 |
| MDPI JCM（同行评审，CC BY 4.0） | www.mdpi.com | 1 | 16 | 5 |

所有页面均在 `data/registries/source_host_allowlist.json` 登记，核对日期为 2026-11-16 至 2026-12-01。

## 逐条核对

| 来源 ID | 机构 | Statement | Chunk | 百科条目 |
|---|---|---:|---:|---:|
| source.nhlbi_heart_blood_flow | NIH/NHLBI | 9 | 9 | 16 |
| source.nhlbi_chd_causes | NIH/NHLBI | 7 | 6 | 6 |
| source.nhlbi_chd_symptoms | NIH/NHLBI | 4 | 6 | 4 |
| source.nhlbi_heart_anatomy | NIH/NHLBI | 2 | 2 | 7 |
| source.nhlbi_chd_diagnosis | NIH/NHLBI | 5 | 2 | 0 |
| source.nhlbi_chd_treatment | NIH/NHLBI | 11 | 4 | 0 |
| source.nhlbi_chd_living_with | NIH/NHLBI | 3 | 2 | 0 |
| source.medlineplus_coronary_artery_disease | NLM/NIH | 10 | 4 | 1 |
| source.medlineplus_heart_attack | NLM/NIH | 12 | 6 | 2 |
| source.medlineplus_angina | NLM/NIH | 4 | 2 | 0 |
| source.medlineplus_cardiac_rehabilitation | NLM/NIH | 2 | 1 | 0 |
| source.aha_heart_attack_warning_signs | AHA | 1 | 1 | 0 |
| source.ahrq_teachback | AHRQ | 1 | 1 | 0 |
| source.mdpi_jcm_cad_review_2024 | MDPI JCM | 16 | 5 | 0 |
| source.ncbi_aorta | NCBI Bookshelf | 0 | 0 | 1 |
| source.ncbi_heart_arteries | NCBI Bookshelf | 0 | 0 | 7 |
| source.ncbi_papillary_muscles | NCBI Bookshelf | 0 | 0 | 0 |
| source.ncbi_heart_veins | NCBI Bookshelf | 0 | 0 | 0 |
| source.ncbi_lung_veins | NCBI Bookshelf | 0 | 0 | 0 |
| source.ncbi_brachiocephalic_veins | NCBI Bookshelf | 0 | 0 | 0 |
| source.ncbi_superior_vena_cava | NCBI Bookshelf | 0 | 0 | 0 |
| source.ncbi_inferior_vena_cava | NCBI Bookshelf | 0 | 0 | 0 |
| source.ncbi_pulmonary_arteries | NCBI Bookshelf | 0 | 0 | 0 |

## 备注

- 7 个 NCBI Bookshelf 来源目前没有被任何 Statement、Chunk 或百科条目引用，只存在于注册表与 manifest 中（`ncbi_papillary_muscles`、`heart_veins`、`lung_veins`、`brachiocephalic_veins`、`superior_vena_cava`、`inferior_vena_cava`、`pulmonary_arteries`）。它们本身是权威来源，不影响验收；如不再计划补充解剖内容，可在后续清理中移除。
- 所有内容为项目原创中文摘要，未复制原文、图片或整段文字；来源仅保留元数据与链接。
- 引用链由 `scripts/validate_content.py` 与 `scripts/validate_course_content.py` 持续校验。
- 全部 214 条记录仍为 `draft`；本报告是课程验收判断，不是临床审核或发布批准。

## 复现

```bash
cd backend && PYTHONPATH=. .venv/bin/python scripts/validate_content.py
cd backend && PYTHONPATH=. .venv/bin/python scripts/validate_course_content.py
```
