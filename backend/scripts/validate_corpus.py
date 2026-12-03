from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from app.contracts import KnowledgeChunk, ReviewStatus
from app.curated import CHUNK_MAX_CHARS, CuratedSourceDocument, load_curated_documents
from app.graph import PROJECT_ROOT, load_seed_data


def _load_chunks(path: Path) -> dict[str, KnowledgeChunk]:
    records: dict[str, KnowledgeChunk] = {}
    if not path.exists():
        return records
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            record = KnowledgeChunk.model_validate_json(line)
        except Exception as exc:
            raise ValueError(f"{path.name}:{line_number} 不是有效的 KnowledgeChunk") from exc
        records[record.chunkId] = record
    return records


def build_curated_report(
    project_root: Path = PROJECT_ROOT,
    documents: list[CuratedSourceDocument] | None = None,
) -> dict[str, Any]:
    errors: list[str] = []
    try:
        documents = load_curated_documents(project_root) if documents is None else documents
        seed = load_seed_data(project_root / "data" / "seeds")
        registry = json.loads((project_root / "data" / "registries" / "source_host_allowlist.json").read_text(encoding="utf-8"))
        existing_chunks = _load_chunks(project_root / "data" / "knowledge_chunks.jsonl")
    except (OSError, ValueError) as exc:
        return {
            "result": "FAIL",
            "errors": [str(exc)],
            "reviewStatusMutationAllowed": False,
        }

    sources = {item.id: item for item in seed["sources"]}
    statements = {item.id: item for item in seed["statements"]}
    entities = {item.id: item for item in seed["entities"]}
    hosts = {entry["hostname"] for entry in registry.get("hosts", []) if isinstance(entry, dict) and entry.get("hostname")}
    if not hosts:
        errors.append("source_host_allowlist.json 没有登记任何域名")
    seen_documents: dict[str, str] = {}
    seen_chunk_ids: dict[str, str] = {}
    document_reports: list[dict[str, Any]] = []

    if not documents:
        errors.append("data/corpus/ 下没有可校验的语料文件")

    for document in documents:
        if document.sourceId in seen_documents:
            errors.append(f"{document.sourceId} 被多个语料文件重复声明")
        seen_documents[document.sourceId] = "curated"
        source = sources.get(document.sourceId)
        section_keys: set[str] = set()
        section_statement_ids: set[str] = set()
        chunk_ids: list[str] = []
        statement_count = 0
        entity_ids_in_document: set[str] = set()

        if source is None:
            errors.append(f"{document.sourceId} 未在 sources.jsonl 登记")
        else:
            if str(source.url) != str(document.url):
                errors.append(f"{document.sourceId} 的语料 URL 与来源登记不一致")
            if source.title != document.title:
                errors.append(f"{document.sourceId} 的语料标题与来源登记不一致")
            if source.licenseNote != document.licenseNote:
                errors.append(f"{document.sourceId} 的许可说明与来源登记不一致")
            if source.checkedAt != document.checkedAt:
                errors.append(f"{document.sourceId} 的核对日期与来源登记不一致")
            if source.reviewStatus == ReviewStatus.DEPRECATED:
                errors.append(f"{document.sourceId} 的来源已标记为 deprecated")
            parsed = urlparse(str(document.url))
            if parsed.scheme != "https" or parsed.hostname not in hosts:
                errors.append(f"{document.sourceId} 的 URL 不在来源域名清单 中：{document.url}")
        if document.reviewStatus != "approved":
            errors.append(f"{document.sourceId} 必须使用 approved 状态")

        for section in document.sections:
            if section.sectionKey in section_keys:
                errors.append(f"{document.sourceId} 存在重复 sectionKey：{section.sectionKey}")
            section_keys.add(section.sectionKey)

            chunk_id = f"chunk.{document.sourceId.split('.', 1)[1]}.{section.sectionKey}"
            if chunk_id in seen_chunk_ids:
                errors.append(f"chunk ID 冲突：{chunk_id}")
            seen_chunk_ids[chunk_id] = document.sourceId
            existing_record = existing_chunks.get(chunk_id)
            if existing_record is not None and (
                existing_record.sourceId != document.sourceId
                or not set(existing_record.statementIds).issubset(set(section.statementIds))
                or str(existing_record.url) != str(document.url)
            ):
                errors.append(f"chunk ID 与现有数据冲突：{chunk_id}")
            if not re.fullmatch(r"[a-z]+(\.[a-z0-9_]+)+", chunk_id):
                errors.append(f"chunk ID 不符合规范：{chunk_id}")
            chunk_ids.append(chunk_id)

            if re.search(r"[<>]|!\[", section.heading):
                errors.append(f"{chunk_id} 的标题包含 HTML 或图片标记")

            if len(set(section.statementIds)) != len(section.statementIds):
                errors.append(f"{chunk_id} 存在重复 statementId")
            if len(set(section.entityIds)) != len(section.entityIds):
                errors.append(f"{chunk_id} 存在重复 entityId")

            total_chars = 0
            for statement_id in section.statementIds:
                if statement_id in section_statement_ids:
                    errors.append(f"{chunk_id} 的 {statement_id} 也出现在同一来源的其他章节")
                section_statement_ids.add(statement_id)
                statement = statements.get(statement_id)
                if statement is None:
                    errors.append(f"{chunk_id} 引用了不存在的 Statement：{statement_id}")
                    continue
                if document.sourceId not in statement.sourceIds:
                    errors.append(f"{chunk_id} 的 {statement_id} 没有登记来源 {document.sourceId}")
                if statement.reviewStatus == ReviewStatus.DEPRECATED:
                    errors.append(f"{chunk_id} 的 {statement_id} 已标记为 deprecated")
                if statement.reviewStatus != ReviewStatus.APPROVED:
                    errors.append(f"{chunk_id} 的 {statement_id} 尚未正式发布")
                total_chars += len(statement.textZh)
                statement_count += 1
            if total_chars > CHUNK_MAX_CHARS:
                errors.append(f"{chunk_id} 的正文合计 {total_chars} 字，超过 {CHUNK_MAX_CHARS} 字上限")

            for entity_id in section.entityIds:
                entity = entities.get(entity_id)
                if entity is None:
                    errors.append(f"{chunk_id} 引用了不存在的 Entity：{entity_id}")
                    continue
                if entity.reviewStatus == ReviewStatus.DEPRECATED:
                    errors.append(f"{chunk_id} 的 {entity_id} 已标记为 deprecated")
                if entity.reviewStatus != ReviewStatus.APPROVED:
                    errors.append(f"{chunk_id} 的 {entity_id} 尚未正式发布")
                entity_ids_in_document.add(entity_id)

        document_reports.append(
            {
                "sourceId": document.sourceId,
                "sectionCount": len(document.sections),
                "statementCount": statement_count,
                "entityCount": len(entity_ids_in_document),
                "chunkIds": chunk_ids,
            }
        )

    status_counts = Counter(
        item.reviewStatus.value
        for group in (seed["sources"], seed["statements"], seed["entities"])
        for item in group
    )
    return {
        "result": "PASS" if not errors else "FAIL",
        "errors": errors,
        "documentCount": len(documents),
        "documents": document_reports,
        "existingChunkCount": len(existing_chunks),
        "reviewStatusCounts": dict(sorted(status_counts.items())),
        "note": "本校验检查结构与来源链；approved 表示项目正式发布状态，不代表医护人员审核或临床验证。",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="校验正式语料的格式与来源链")
    parser.add_argument("--output", type=Path, help="可选：将校验报告写入指定路径")
    args = parser.parse_args()
    report = build_curated_report()
    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0 if report["result"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
