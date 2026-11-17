from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from app.graph import PROJECT_ROOT


def _jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _json_records(directory: Path) -> list[dict[str, Any]]:
    if not directory.exists():
        return []
    return [json.loads(path.read_text(encoding="utf-8")) for path in sorted(directory.glob("*.json"))]


def build_rows(project_root: Path = PROJECT_ROOT) -> list[dict[str, str]]:
    data = project_root / "data"
    sources = _jsonl(data / "seeds" / "sources.jsonl")
    source_by_id = {item["id"]: item for item in sources}
    statements = _jsonl(data / "seeds" / "statements.jsonl")
    entities = _jsonl(data / "seeds" / "entities.jsonl")
    relations = _jsonl(data / "seeds" / "relations.jsonl")
    chunks = _jsonl(data / "knowledge_chunks.jsonl")
    scenes = _json_records(data / "scenes")
    topics = _json_records(data / "teaching")
    rows: list[dict[str, str]] = []

    def add(record_type: str, record_id: str, summary: str, source_ids: list[str], status: str, reviewer: str = "", reviewed_at: str = "") -> None:
        rows.append({
            "record_id": record_id,
            "record_type": record_type,
            "summary": summary,
            "source_ids": ";".join(source_ids),
            "source_urls": ";".join(str(source_by_id[source_id]["url"]) for source_id in source_ids if source_id in source_by_id),
            "review_status": status,
            "reviewer": reviewer,
            "reviewed_at": reviewed_at,
            "notes": "待人工逐条核对；此导出器不写入审核人、审核日期或审核结论。" if status != "approved" else "需保留可追溯的真实审核记录。",
        })

    for item in sources:
        add("Source", item["id"], item["title"], [item["id"]], item["reviewStatus"])
    for item in entities:
        add("Entity", item["id"], f"{item['zhName']}：{item.get('summary', '')}", item.get("sourceIds", []), item["reviewStatus"])
    for item in statements:
        add("Statement", item["id"], item["textZh"], item.get("sourceIds", []), item["reviewStatus"], item.get("reviewer") or "")
    entity_names = {item["id"]: item["zhName"] for item in entities}
    for item in relations:
        summary = f"{entity_names.get(item['fromId'], item['fromId'])} —{item['type']}→ {entity_names.get(item['toId'], item['toId'])}; Statement={item['statementId']}"
        add("Relation", item["id"], summary, item.get("sourceIds", []), item["reviewStatus"])
    for item in chunks:
        add("KnowledgeChunk", item["chunkId"], item["textZh"], [item["sourceId"]], item["reviewStatus"])
    for item in scenes:
        add("Scene", item["sceneId"], f"{item['kind']}：" + "；".join(step["label"] for step in item["steps"]), item.get("sourceIds", []), item["reviewStatus"])
    for item in topics:
        source_ids = list(dict.fromkeys(source_id for step in item["steps"] for source_id in step["sourceIds"]))
        add("Topic", item["id"], item["title"] + "：" + item.get("purpose", ""), source_ids, item["reviewStatus"])
    return rows


def render_summary(rows: list[dict[str, str]]) -> str:
    totals: dict[str, int] = {}
    for row in rows:
        totals[row["record_type"]] = totals.get(row["record_type"], 0) + 1
    lines = [
        "# CardioAtlas 内容人工复核包",
        "",
        "> 状态：候选内容待人工复核。本文件由脚本从数据文件生成；不代表内容已获医学、临床或项目组批准。",
        "",
        "## 清单概况",
        "",
        "| 类型 | 条数 | 当前审核状态 |",
        "|---|---:|---|",
    ]
    lines.extend(f"| {record_type} | {count} | draft，待人工复核 |" for record_type, count in sorted(totals.items()))
    lines.extend([
        "",
        "逐条记录、来源链接、审核人及审核日期字段见同目录 `content_review_log.csv`。审核人和审核日期目前留空；请审核人本人填写结论及意见。",
        "",
        "## 必须优先核对的内容",
        "",
        "1. 左右冠状动脉及分支的供血范围，尤其是左前降支、回旋支、右缘支和后降支的说法及适用范围。",
        "2. 斑块、血管变窄、冠脉供血变化之间的因果表述，确保没有定量狭窄、血流或个体预后结论。",
        "3. 胸部不适、气促、颈部不适和无症状冠心病的描述，保持非特异性，不从症状推断诊断。",
        "4. 急症说明保持地区通用；来源页面中的美国急救号码不可直接复制到地区未知的界面。",
        "5. 每条知识片段的原创转述准确性、来源许可边界和 URL 可访问性。",
        "6. Three.js 模型 mesh 与冠脉实体的对应关系，以及狭窄场景明确标记为原理示意、不代表患者影像或仿真。",
        "",
        "## 审核流程",
        "",
        "- 审核人按 CSV 的 `record_id` 逐条核对来源、事实和引用范围。",
        "- 在 CSV 填写真实姓名/角色、审核日期、结论和具体意见；需要临床审核的内容由具备相应资质的真实审核人完成。",
        "- 只有数据文件和审核日志完成一致更新后，才可将记录状态改为 `approved`；`approved` 不等于临床验证。",
        "- 内容校验可验证字段、ID 和引用关系，但不会替代人工来源核查或医学审核。",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="导出内容候选人工复核 CSV 与摘要，不伪造审核记录")
    parser.add_argument("--csv", type=Path, default=PROJECT_ROOT / "docs" / "evidence" / "content_review_log.csv")
    parser.add_argument("--summary", type=Path, default=PROJECT_ROOT / "docs" / "evidence" / "content_review_summary.md")
    args = parser.parse_args()
    rows = build_rows()
    fields = ["record_id", "record_type", "summary", "source_ids", "source_urls", "review_status", "reviewer", "reviewed_at", "notes"]
    args.csv.parent.mkdir(parents=True, exist_ok=True)
    with args.csv.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    args.summary.parent.mkdir(parents=True, exist_ok=True)
    args.summary.write_text(render_summary(rows), encoding="utf-8")
    print(json.dumps({"result": "PASS", "records": len(rows), "csv": str(args.csv), "summary": str(args.summary)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
