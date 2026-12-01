from __future__ import annotations

import argparse
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.contracts import KnowledgeChunk, StatementRecord
from app.course_manifest import load_course_manifest
from app.curated import CuratedSourceDocument, chunk_id_for, load_curated_documents
from app.graph import PROJECT_ROOT, load_seed_data
from scripts.validate_corpus import build_curated_report

CHUNK_TARGET_CHARS = 800


@dataclass
class IngestPlan:
    new_records: list[dict[str, Any]]
    unchanged: list[str]
    conflicts: list[str]
    errors: list[str]
    document_reports: list[dict[str, Any]]

    @property
    def ok(self) -> bool:
        return not self.errors and not self.conflicts


def _read_chunk_lines(path: Path) -> tuple[list[str], dict[str, KnowledgeChunk]]:
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    records: dict[str, KnowledgeChunk] = {}
    for line_number, line in enumerate(lines, 1):
        try:
            record = KnowledgeChunk.model_validate_json(line)
        except Exception as exc:
            raise ValueError(f"{path.name}:{line_number} 不是有效的 KnowledgeChunk") from exc
        records[record.chunkId] = record
    return lines, records


def _split_statements(
    statements: list[StatementRecord],
    limit: int = CHUNK_TARGET_CHARS,
) -> list[list[StatementRecord]]:
    groups: list[list[StatementRecord]] = []
    current: list[StatementRecord] = []
    current_chars = 0
    for statement in statements:
        text_chars = len(statement.textZh)
        if text_chars > limit:
            raise ValueError(f"{statement.id} 单条正文超过 {limit} 字，无法安全切分")
        if current and current_chars + text_chars > limit:
            groups.append(current)
            current = []
            current_chars = 0
        current.append(statement)
        current_chars += text_chars
    if current:
        groups.append(current)
    return groups


def _candidate_records(
    document: CuratedSourceDocument,
    source: Any,
    statements: dict[str, StatementRecord],
    manifest: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[str]]:
    records: list[dict[str, Any]] = []
    errors: list[str] = []
    if document.sourceId not in set(manifest["sourceIds"]):
        errors.append(f"{document.sourceId} 不在课程 manifest 的 sourceIds 中")
    for section in document.sections:
        section_errors: list[str] = []
        missing = set(section.statementIds) - set(manifest["statementIds"])
        if missing:
            section_errors.append(f"{document.sourceId}/{section.sectionKey} 的 Statement 不在课程 manifest：{sorted(missing)}")
        missing = set(section.entityIds) - set(manifest["entityIds"])
        if missing:
            section_errors.append(f"{document.sourceId}/{section.sectionKey} 的 Entity 不在课程 manifest：{sorted(missing)}")
        section_statements = []
        for statement_id in section.statementIds:
            statement = statements.get(statement_id)
            if statement is None:
                section_errors.append(f"{document.sourceId}/{section.sectionKey} 缺少 Statement：{statement_id}")
                continue
            section_statements.append(statement)
        if section_errors or not section_statements:
            errors.extend(section_errors)
            continue
        try:
            groups = _split_statements(section_statements)
        except ValueError as exc:
            errors.append(str(exc))
            continue
        base_id = chunk_id_for(document, section)
        for index, group in enumerate(groups):
            chunk_id = base_id if index == 0 else f"{base_id}_part{index + 1}"
            title = section.heading if len(groups) == 1 else (
                section.heading if index == 0 else f"{section.heading}（第{index + 1}部分）"
            )
            payload = {
                "chunkId": chunk_id,
                "sourceId": document.sourceId,
                "statementIds": [statement.id for statement in group],
                "title": title,
                "url": str(source.url),
                "textZh": "\n".join(statement.textZh for statement in group),
                "entityIds": list(section.entityIds),
                "reviewStatus": "draft",
                "licenseNote": document.licenseNote,
                "checkedAt": document.checkedAt.isoformat(),
                "revision": document.revision,
            }
            try:
                record = KnowledgeChunk.model_validate(payload)
            except Exception as exc:
                errors.append(f"{chunk_id} 不符合 KnowledgeChunk 契约：{exc}")
                continue
            records.append(record.model_dump(mode="json"))
    return records, errors


def _same_record(left: dict[str, Any], right: KnowledgeChunk) -> bool:
    current = right.model_dump(mode="json")
    return all(left.get(key) == current.get(key) for key in current)


def build_plan(project_root: Path = PROJECT_ROOT) -> IngestPlan:
    curated_report = build_curated_report(project_root)
    if curated_report["result"] != "PASS":
        return IngestPlan([], [], [], [f"语料校验失败：{error}" for error in curated_report.get("errors", [])], [])

    documents = load_curated_documents(project_root)
    seed = load_seed_data(project_root / "data" / "seeds")
    manifest = load_course_manifest(project_root)
    _, existing = _read_chunk_lines(project_root / "data" / "knowledge_chunks.jsonl")
    sources = {item.id: item for item in seed["sources"]}
    statements = {item.id: item for item in seed["statements"]}

    candidates: list[dict[str, Any]] = []
    errors: list[str] = []
    document_reports: list[dict[str, Any]] = []
    for document in documents:
        source = sources.get(document.sourceId)
        if source is None:
            errors.append(f"{document.sourceId} 未登记来源")
            continue
        records, candidate_errors = _candidate_records(document, source, statements, manifest)
        errors.extend(candidate_errors)
        if records:
            candidates.extend(records)
        document_reports.append(
            {
                "sourceId": document.sourceId,
                "sectionCount": len(document.sections),
                "candidateCount": len(records),
                "candidateIds": [item["chunkId"] for item in records],
            }
        )

    seen: set[str] = set()
    new_records: list[dict[str, Any]] = []
    unchanged: list[str] = []
    conflicts: list[str] = []
    for candidate in sorted(candidates, key=lambda item: (item["sourceId"], item["chunkId"])):
        chunk_id = candidate["chunkId"]
        if chunk_id in seen:
            errors.append(f"候选 chunk ID 重复：{chunk_id}")
            continue
        seen.add(chunk_id)
        if chunk_id in existing:
            if _same_record(candidate, existing[chunk_id]):
                unchanged.append(chunk_id)
            else:
                conflicts.append(chunk_id)
        else:
            new_records.append(candidate)

    return IngestPlan(new_records, unchanged, conflicts, errors, document_reports)


def _atomic_write(path: Path, text: str) -> None:
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, path)


def apply_plan(project_root: Path, plan: IngestPlan) -> dict[str, Any]:
    chunk_path = project_root / "data" / "knowledge_chunks.jsonl"
    registry_path = project_root / "data" / "registries" / "canonical_ids.json"
    manifest_path = project_root / "data" / "demo" / "course_content_manifest.json"

    lines, existing = _read_chunk_lines(chunk_path)
    new_ids = [item["chunkId"] for item in plan.new_records]
    if not new_ids:
        return {
            "writtenChunkIds": [],
            "knowledgeChunkCount": len(existing),
            "registryChunkCount": len(json.loads(registry_path.read_text(encoding="utf-8")).get("chunkIds", [])),
            "manifestChunkCount": len(json.loads(manifest_path.read_text(encoding="utf-8")).get("chunkIds", [])),
        }
    appended = [
        json.dumps(item, ensure_ascii=False, separators=(",", ":"))
        for item in plan.new_records
    ]
    _atomic_write(chunk_path, "\n".join([*lines, *appended]) + "\n")

    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    registry_chunk_ids = sorted(set(registry.get("chunkIds", [])) | set(existing) | set(new_ids))
    registry["chunkIds"] = registry_chunk_ids
    _atomic_write(registry_path, json.dumps(registry, ensure_ascii=False, indent=2) + "\n")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["chunkIds"] = sorted(set(manifest.get("chunkIds", [])) | set(new_ids))
    _atomic_write(manifest_path, json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")

    return {
        "writtenChunkIds": new_ids,
        "knowledgeChunkCount": len(existing) + len(new_ids),
        "registryChunkCount": len(registry_chunk_ids),
        "manifestChunkCount": len(manifest["chunkIds"]),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="从 data/corpus 增量生成知识 chunk；默认只预览，不写入")
    parser.add_argument("--write", action="store_true", help="实际写入 chunk、registry 和课程 manifest")
    parser.add_argument("--output", type=Path, help="可选：将报告写入指定路径")
    args = parser.parse_args()

    plan = build_plan()
    report: dict[str, Any] = {
        "result": "PASS" if plan.ok else "FAIL",
        "mode": "write" if args.write else "dry-run",
        "documents": plan.document_reports,
        "newChunkIds": [item["chunkId"] for item in plan.new_records],
        "newChunks": plan.new_records,
        "unchangedChunkIds": plan.unchanged,
        "conflicts": plan.conflicts,
        "errors": plan.errors,
        "reviewStatusMutationAllowed": False,
    }
    if args.write and plan.ok:
        report["applied"] = apply_plan(PROJECT_ROOT, plan)
    elif args.write:
        report["applied"] = None
        report["result"] = "FAIL"

    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0 if report["result"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
