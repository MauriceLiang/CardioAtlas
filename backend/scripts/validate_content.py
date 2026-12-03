from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

from app.content import (
    EncyclopediaArticleRecord,
    MeshEducationRecord,
    SceneCatalogRecord,
    _read_json_records,
    _read_jsonl,
)
from app.contracts import Entity, KnowledgeChunk, ReviewStatus, SourceRecord, StatementRecord, VisualActionType
from app.graph import PROJECT_ROOT, load_seed_data


def _load_registry(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def build_report(project_root: Path = PROJECT_ROOT) -> dict[str, Any]:
    data_root = project_root / "data"
    errors: list[str] = []
    try:
        seed = load_seed_data(data_root / "seeds")
    except (OSError, ValueError) as exc:
        return {
            "result": "FAIL",
            "schemaAndReferences": "invalid",
            "errors": [str(exc)],
            "publicationEligible": False,
            "publicationStatus": "invalid",
            "medicalReview": "No clinician review is claimed; approved status follows the project owner's publication directive.",
        }

    sources = {item.id: item for item in seed["sources"]}
    entities = {item.id: item for item in seed["entities"]}
    statements = {item.id: item for item in seed["statements"]}
    relations = {item.id: item for item in seed["relations"]}
    chunks = _read_jsonl(data_root / "knowledge_chunks.jsonl", KnowledgeChunk)
    scenes = _read_json_records(data_root / "scenes", SceneCatalogRecord)
    mesh_education = _read_jsonl(data_root / "heart_mesh_education.jsonl", MeshEducationRecord)
    encyclopedia_articles = _read_jsonl(data_root / "encyclopedia_articles.jsonl", EncyclopediaArticleRecord)

    chunk_by_id = {item.chunkId: item for item in chunks}
    scene_by_id = {item.sceneId: item for item in scenes}
    if len(chunk_by_id) != len(chunks):
        errors.append("knowledge_chunks.jsonl 存在重复 chunkId")
    if len(scene_by_id) != len(scenes):
        errors.append("scenes/ 存在重复 sceneId")

    for chunk in chunks:
        source = sources.get(chunk.sourceId)
        if source is None:
            errors.append(f"{chunk.chunkId} 引用了不存在的来源 {chunk.sourceId}")
        elif str(source.url) != str(chunk.url):
            errors.append(f"{chunk.chunkId} 的 URL 与来源记录不一致")
        if not set(chunk.statementIds).issubset(statements):
            errors.append(f"{chunk.chunkId} 引用了不存在的 Statement {sorted(set(chunk.statementIds) - set(statements))}")
        for statement_id in chunk.statementIds:
            statement = statements.get(statement_id)
            if statement and chunk.sourceId not in statement.sourceIds:
                errors.append(f"{chunk.chunkId} 的来源 {chunk.sourceId} 不支持 {statement_id}")
        if not set(chunk.entityIds).issubset(entities):
            errors.append(f"{chunk.chunkId} 引用了不存在的 Entity {sorted(set(chunk.entityIds) - set(entities))}")

    for record in mesh_education:
        missing_sources = set(record.sourceIds) - set(sources)
        if missing_sources:
            errors.append(f"{record.sourceConceptId} 的网格科普引用了不存在的来源 {sorted(missing_sources)}")

    for article in encyclopedia_articles:
        if article.entityId not in entities:
            errors.append(f"百科条目引用了不存在的实体 {article.entityId}")
        missing_sources = set(article.sourceIds) - set(sources)
        if missing_sources:
            errors.append(f"{article.entityId} 的百科条目引用了不存在的来源 {sorted(missing_sources)}")

    known_meshes: set[str] = set()
    mesh_map_path = data_root / "assets" / "mesh_map.json"
    manifest_path = data_root / "assets" / "model_asset_manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        mesh_map = json.loads(mesh_map_path.read_text(encoding="utf-8"))
        known_meshes = set(manifest["asset"]["meshNames"])
    except (OSError, KeyError, TypeError, json.JSONDecodeError) as exc:
        errors.append(f"无法读取 mesh manifest 或映射：{exc}")
        mesh_map = {"mappings": []}
    mapping_by_entity = {mapping["entityId"]: mapping for mapping in mesh_map.get("mappings", [])}
    for mapping in mesh_map.get("mappings", []):
        if mapping.get("reviewStatus") != ReviewStatus.APPROVED.value:
            errors.append(f"{mapping.get('entityId', 'unknown')} 的网格映射未正式发布")
        if mapping.get("entityId") not in entities:
            errors.append(f"网格映射引用了不存在的实体：{mapping.get('entityId')}")
        missing_meshes = set(mapping.get("meshNames", [])) - known_meshes
        if missing_meshes:
            errors.append(f"{mapping.get('entityId')} 的网格名不在实际 GLB manifest 中：{sorted(missing_meshes)}")

    def check_action(owner: str, action: Any) -> None:
        if action.targetId not in entities:
            errors.append(f"{owner} 的 visualAction 引用了不存在的实体 {action.targetId}")
        if action.sceneId and action.sceneId not in scene_by_id:
            errors.append(f"{owner} 的 visualAction 引用了不存在的场景 {action.sceneId}")
        if action.type in {VisualActionType.FOCUS_MESH, VisualActionType.HIGHLIGHT_MESH}:
            mesh_name = (action.parameters or {}).get("meshName")
            mapping = mapping_by_entity.get(action.targetId)
            if mesh_name not in known_meshes:
                errors.append(f"{owner} 的 meshName 不在实际 GLB manifest 中：{mesh_name}")
            if mapping is None or mesh_name not in mapping.get("meshNames", []):
                errors.append(f"{owner} 的 meshName 与实体映射不匹配：{action.targetId} / {mesh_name}")
        if action.type in {VisualActionType.OPEN_MECHANISM, VisualActionType.SHOW_DIAGRAM}:
            if not action.sceneId:
                errors.append(f"{owner} 的 {action.type.value} 缺少 sceneId")

    for scene in scenes:
        missing_sources = set(scene.sourceIds) - set(sources)
        if missing_sources:
            errors.append(f"{scene.sceneId} 引用了不存在的来源 {sorted(missing_sources)}")
        for step in scene.steps:
            missing_step_sources = set(step.sourceIds) - set(sources)
            if missing_step_sources:
                errors.append(f"{scene.sceneId}/{step.stepId} 引用了不存在的来源 {sorted(missing_step_sources)}")
            if not set(step.sourceIds).issubset(scene.sourceIds):
                errors.append(f"{scene.sceneId}/{step.stepId} 来源未包含在场景来源清单中")
            check_action(f"{scene.sceneId}/{step.stepId}", step.visualAction)

    registry_path = data_root / "registries" / "canonical_ids.json"
    try:
        registry = _load_registry(registry_path)
        registered_sets = {
            "entityIds": set(registry.get("entityIds", [])),
            "sourceIds": set(registry.get("sourceIds", [])),
            "statementIds": set(registry.get("statementIds", [])),
            "relationIds": set(registry.get("relationIds", [])),
            "chunkIds": set(registry.get("chunkIds", [])),
            "sceneIds": set(registry.get("sceneIds", [])),
        }
        actual_sets = {
            "entityIds": set(entities),
            "sourceIds": set(sources),
            "statementIds": set(statements),
            "relationIds": set(relations),
            "chunkIds": set(chunk_by_id),
            "sceneIds": set(scene_by_id),
        }
        for key, actual in actual_sets.items():
            absent = actual - registered_sets[key]
            if absent:
                errors.append(f"canonical_ids.json 缺少 {key}: {sorted(absent)}")
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"canonical_ids.json 无法读取：{exc}")

    collections = {
        "sources": list(sources.values()),
        "entities": list(entities.values()),
        "statements": list(statements.values()),
        "relations": list(relations.values()),
        "knowledgeChunks": chunks,
        "scenes": scenes,
        "meshEducation": mesh_education,
        "encyclopediaArticles": encyclopedia_articles,
    }
    review_counts = Counter(
        item.reviewStatus.value
        for records in collections.values()
        for item in records
        if hasattr(item, "reviewStatus")
    )
    unapproved = [
        {"id": getattr(item, "id", getattr(item, "chunkId", getattr(item, "sceneId", getattr(item, "entityId", getattr(item, "sourceConceptId", ""))))), "reviewStatus": item.reviewStatus.value, "recordType": record_type}
        for record_type, records in collections.items()
        for item in records
        if item.reviewStatus != ReviewStatus.APPROVED
    ]
    mapping_counts = Counter(mapping.get("reviewStatus", "missing") for mapping in mesh_map.get("mappings", []))
    seed_counts = {key: len(seed[key]) for key in ("sources", "statements", "entities", "relations")}
    counts = {key: len(records) for key, records in collections.items()}
    return {
        "result": "PASS" if not errors else "FAIL",
        "schemaAndReferences": "valid" if not errors else "invalid",
        "errors": errors,
        "seedHash": seed["seedHash"],
        "graphVersion": seed["graphVersion"],
        "recordCounts": {**counts, "seedTotal": sum(seed_counts.values())},
        "reviewStatusCounts": dict(sorted(review_counts.items())),
        "meshMappingStatusCounts": dict(sorted(mapping_counts.items())),
        "unapprovedRecords": unapproved,
        "publicationEligible": not unapproved and not errors,
        "publicationStatus": "formal" if not unapproved and not errors else "invalid",
        "medicalReview": "No clinician review is claimed; approved status follows the project owner's publication directive.",
        "sourceCheck": "Record schemas, URLs, and source references checked; no claim of clinical validation is made.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="验证正式种子、检索片段、场景、百科与网格科普引用")
    parser.add_argument("--output", type=Path, help="可选：将验证报告写入指定路径")
    args = parser.parse_args()
    report = build_report()
    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0 if report["result"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
