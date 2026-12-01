from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from app.assets import verify_model_asset
from app.course_manifest import ID_FIELDS, load_course_manifest
from app.graph import PROJECT_ROOT, load_seed_data
from scripts.validate_content import build_report


def _jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _json_records(path: Path) -> list[dict[str, Any]]:
    return [json.loads(item.read_text(encoding="utf-8")) for item in sorted(path.glob("*.json"))]


def _visible_copy(record: Any) -> list[str]:
    values: list[str] = []
    if isinstance(record, dict):
        for key, value in record.items():
            if key in {"reviewStatus", "checkedAt", "revision", "url", "id", "sourceId", "sourceIds", "entityIds", "factIds", "statementIds", "meshName", "meshNames", "sceneId", "targetId", "type", "parameters", "visualAction"}:
                continue
            values.extend(_visible_copy(value))
    elif isinstance(record, list):
        for value in record:
            values.extend(_visible_copy(value))
    elif isinstance(record, str):
        values.append(record)
    return values


def _load_host_registry(project_root: Path) -> set[str]:
    path = project_root / "data" / "registries" / "source_host_allowlist.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    hosts: set[str] = set()
    for entry in payload.get("hosts", []):
        hostname = entry.get("hostname") if isinstance(entry, dict) else None
        if not isinstance(hostname, str) or not hostname:
            raise ValueError("source_host_allowlist.json 的 hostname 无效")
        hosts.add(hostname)
    if not hosts:
        raise ValueError("source_host_allowlist.json 没有登记任何域名")
    return hosts


def build_course_report(project_root: Path = PROJECT_ROOT) -> dict[str, Any]:
    data_root = project_root / "data"
    errors: list[str] = []
    base = build_report(project_root)
    if base["result"] != "PASS":
        errors.extend(f"通用内容校验：{message}" for message in base.get("errors", []))

    try:
        manifest = load_course_manifest(project_root)
        host_registry = _load_host_registry(project_root)
        seed = load_seed_data(data_root / "seeds")
        chunks = _jsonl(data_root / "knowledge_chunks.jsonl")
        scenes = _json_records(data_root / "scenes")
        topics = _json_records(data_root / "teaching")
        mesh_map = json.loads((data_root / "assets" / "mesh_map.json").read_text(encoding="utf-8"))
        asset_manifest = json.loads((data_root / "assets" / "model_asset_manifest.json").read_text(encoding="utf-8"))
        model = verify_model_asset()
        mesh_education = _jsonl(data_root / "demo" / "heart_mesh_education.jsonl")
        encyclopedia_articles = _jsonl(data_root / "demo" / "encyclopedia_articles.jsonl")
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        return {"result": "FAIL", "errors": [*errors, f"无法读取课程交付数据：{exc}"], "reviewStatusMutationAllowed": False}

    for field in ID_FIELDS:
        if not manifest[field]:
            errors.append(f"课程 manifest 的 {field} 不能为空")
    if set(manifest["sourceHostAllowlist"]) != host_registry:
        errors.append("sourceHostAllowlist 必须与 source_host_allowlist.json 完全一致")
    if manifest["emergencyContactPolicy"] != "local_emergency_services":
        errors.append("急救联系策略必须使用地区中性表达")

    records = {
        "sourceIds": {item.id: item for item in seed["sources"]},
        "statementIds": {item.id: item for item in seed["statements"]},
        "entityIds": {item.id: item for item in seed["entities"]},
        "relationIds": {item.id: item for item in seed["relations"]},
        "chunkIds": {item["chunkId"]: item for item in chunks},
        "sceneIds": {item["sceneId"]: item for item in scenes},
        "topicIds": {item["id"]: item for item in topics},
    }
    for field, items in records.items():
        missing = set(manifest[field]) - set(items)
        if missing:
            errors.append(f"manifest {field} 有不存在的 ID：{sorted(missing)}")

    source_ids = set(manifest["sourceIds"])
    statement_ids = set(manifest["statementIds"])
    entity_ids = set(manifest["entityIds"])
    relation_ids = set(manifest["relationIds"])
    chunk_ids = set(manifest["chunkIds"])
    scene_ids = set(manifest["sceneIds"])
    topic_ids = set(manifest["topicIds"])

    sources = {item.id: item for item in seed["sources"]}
    statements = {item.id: item for item in seed["statements"]}
    entities = {item.id: item for item in seed["entities"]}
    relations = {item.id: item for item in seed["relations"]}
    chunk_by_id = {item["chunkId"]: item for item in chunks}
    scene_by_id = {item["sceneId"]: item for item in scenes}
    topic_by_id = {item["id"]: item for item in topics}
    hosts = set(manifest["sourceHostAllowlist"])

    for source_id in source_ids & sources.keys():
        source = sources[source_id]
        parsed = urlparse(str(source.url))
        if parsed.scheme != "https" or parsed.hostname not in hosts:
            errors.append(f"{source_id} 的来源 URL 不在 HTTPS 域名 allowlist 中：{source.url}")

    chunks_by_statement: dict[str, set[str]] = {}
    for chunk_id in chunk_ids & chunk_by_id.keys():
        chunk = chunk_by_id[chunk_id]
        if chunk["sourceId"] not in source_ids:
            errors.append(f"{chunk_id} 引用了不在课程 manifest 的来源 {chunk['sourceId']}")
        if not set(chunk["statementIds"]).issubset(statement_ids):
            errors.append(f"{chunk_id} 引用了不在课程 manifest 的 Statement")
        if not set(chunk["entityIds"]).issubset(entity_ids):
            errors.append(f"{chunk_id} 引用了不在课程 manifest 的 Entity")
        for statement_id in chunk["statementIds"]:
            chunks_by_statement.setdefault(statement_id, set()).add(chunk_id)
        source_record = sources.get(chunk["sourceId"])
        if source_record is not None and str(chunk["url"]) != str(source_record.url):
            errors.append(f"{chunk_id} 的 URL 与来源记录不一致")
    for statement_id in statement_ids & statements.keys():
        statement = statements[statement_id]
        if not set(statement.sourceIds).issubset(source_ids):
            errors.append(f"{statement_id} 引用了不在课程 manifest 的来源")
        if not chunks_by_statement.get(statement_id):
            errors.append(f"{statement_id} 没有课程检索 Chunk 与来源追踪链")

    expected_support_ids = {
        f"rel.supports.{statement.id.split('.', 1)[1]}.{source_id.split('.', 1)[1]}"
        for statement_id in statement_ids
        if (statement := statements.get(statement_id)) is not None
        for source_id in statement.sourceIds
        if source_id in source_ids
    }
    if set(manifest["supportRelationIds"]) != expected_support_ids:
        errors.append("supportRelationIds 必须与课程 Statement→Source 引用链完全一致")

    for relation_id in relation_ids & relations.keys():
        relation = relations[relation_id]
        if relation.fromId not in entity_ids or relation.toId not in entity_ids:
            errors.append(f"{relation_id} 的关系端点不在课程 Entity allowlist 中")
        if relation.statementId not in statement_ids or not set(relation.sourceIds).issubset(source_ids):
            errors.append(f"{relation_id} 的 Statement/Source 不在课程 allowlist 中")

    for topic_id in topic_ids & topic_by_id.keys():
        topic = topic_by_id[topic_id]
        for step in topic["steps"]:
            if not set(step["sourceIds"]).issubset(source_ids) or not set(step["factIds"]).issubset(statement_ids):
                errors.append(f"{topic_id}/{step['id']} 有不在课程 manifest 的来源或事实")
            for fact_id in step["factIds"]:
                fact = statements.get(fact_id)
                if fact is not None and not set(fact.sourceIds).issubset(set(step["sourceIds"])):
                    errors.append(f"{topic_id}/{step['id']} 未列出 {fact_id} 的全部来源")

    for scene_id in scene_ids & scene_by_id.keys():
        scene = scene_by_id[scene_id]
        if not set(scene["sourceIds"]).issubset(source_ids):
            errors.append(f"{scene_id} 引用了不在课程 manifest 的来源")
        for step in scene["steps"]:
            if not set(step["sourceIds"]).issubset(source_ids):
                errors.append(f"{scene_id}/{step['stepId']} 引用了不在课程 manifest 的来源")

    actual_meshes = set(model["meshNames"])
    expected_education_ids = {
        item.get("sourceConceptId")
        for item in asset_manifest["asset"].get("meshes", [])
        if item.get("sourceConceptId")
    }
    metadata_meshes = asset_manifest["asset"].get("meshes", [])
    if any(not item.get("sourceConceptId") for item in metadata_meshes):
        errors.append("每个真实模型网格都必须包含可用于介绍映射的 HRA sourceConceptId")
    declared_education_ids = set(manifest["meshEducationConceptIds"])
    education_by_id = {item.get("sourceConceptId"): item for item in mesh_education}
    if len(education_by_id) != len(mesh_education):
        errors.append("heart_mesh_education.jsonl 的 sourceConceptId 存在重复项")
    if declared_education_ids != expected_education_ids:
        errors.append("meshEducationConceptIds 必须完整覆盖实际模型中的每个唯一 HRA 概念编号")
    if set(education_by_id) != declared_education_ids:
        errors.append("网格介绍记录必须与课程 manifest 的 meshEducationConceptIds 完全一致")
    for concept_id, item in education_by_id.items():
        if item.get("reviewStatus") != "draft":
            errors.append(f"{concept_id} 的课程网格介绍必须保持 draft 状态")
        if not set(item.get("sourceIds", [])).issubset(source_ids):
            errors.append(f"{concept_id} 引用了不在课程 manifest 中的来源")
        if not item.get("title") or not item.get("textZh"):
            errors.append(f"{concept_id} 缺少标题或医学知识介绍")

    article_by_entity = {item.get("entityId"): item for item in encyclopedia_articles}
    if len(article_by_entity) != len(encyclopedia_articles):
        errors.append("encyclopedia_articles.jsonl 的 entityId 存在重复项")
    if set(article_by_entity) != entity_ids:
        missing_articles = sorted(entity_ids - set(article_by_entity))
        unexpected_articles = sorted(set(article_by_entity) - entity_ids)
        errors.append(
            "课程百科介绍必须完整且仅覆盖 manifest 实体 "
            f"(缺少={missing_articles}, 越界={unexpected_articles})"
        )
    for entity_id, item in article_by_entity.items():
        if item.get("reviewStatus") != "draft":
            errors.append(f"{entity_id} 的课程百科介绍必须保持 draft 状态")
        article_sources = set(item.get("sourceIds", []))
        if not article_sources or not article_sources.issubset(source_ids):
            errors.append(f"{entity_id} 的课程百科介绍必须引用 manifest 来源")
        sections = item.get("sections", [])
        if not 2 <= len(sections) <= 6:
            errors.append(f"{entity_id} 的课程百科介绍必须包含 2–6 个章节")
        for section in sections:
            if not section.get("heading") or not section.get("paragraphs"):
                errors.append(f"{entity_id} 的课程百科介绍存在空标题或段落")
            if any(not isinstance(paragraph, str) or not paragraph.strip() for paragraph in section.get("paragraphs", [])):
                errors.append(f"{entity_id} 的课程百科介绍存在空段落")

    actual_mappings = {
        (item["entityId"], mesh_name)
        for item in mesh_map["mappings"]
        for mesh_name in item["meshNames"]
        if item.get("reviewStatus") in {"approved", "draft"}
    }
    declared_mappings = {
        (item.get("entityId"), mesh_name)
        for item in manifest["meshMappings"]
        for mesh_name in item.get("meshNames", [])
    }
    if manifest["meshAssetSha256"] != model["sha256"]:
        errors.append("课程 mesh manifest 的模型 SHA-256 与实际资产不一致")
    if declared_mappings != actual_mappings:
        errors.append("课程 meshMappings 必须与当前清单中真实映射完全一致")
    for entity_id, mesh_name in declared_mappings:
        if entity_id not in entity_ids:
            errors.append(f"mesh 映射实体不在课程 manifest：{entity_id}")
        if mesh_name not in actual_meshes:
            errors.append(f"mesh 名称不在真实 GLB 中：{mesh_name}")

    copy_records = [*chunks, *scenes, *topics, *mesh_education, *encyclopedia_articles]
    for record in copy_records:
        copy_text = " ".join(_visible_copy(record))
        if re.search(r"(?<!\d)(?:911|9[\s-]?1[\s-]?1|999|112|120|119|000)(?!\d)", copy_text):
            errors.append("课程展示文案中包含地区限定的急救号码")
        for unsupported in ("个体供血分布存在差异", "冠状动脉在活动或压力下", "用自己的话复述", "不是知识或能力考试"):
            if unsupported in copy_text:
                errors.append(f"课程展示文案保留了已知超出来源的措辞：{unsupported}")
        if re.search(r"待人工.*审核|等待.*审核|候选稿.*审核", copy_text):
            errors.append("面向展示的文案包含内部人工审核状态")

    return {
        "result": "PASS" if not errors else "FAIL",
        "errors": errors,
        "manifest": str((project_root / "data" / "demo" / "course_content_manifest.json").relative_to(project_root)),
        "manifestCounts": {field: len(manifest[field]) for field in ID_FIELDS},
        "courseMode": manifest["mode"],
        "reviewStatusMutationAllowed": manifest["reviewStatusMutationAllowed"],
        "reviewStatusCounts": base.get("reviewStatusCounts", {}),
        "seedHash": seed["seedHash"],
        "meshAssetSha256": manifest["meshAssetSha256"],
        "meshEducationConceptCount": len(education_by_id),
        "meshEducationCoveredMeshes": sum(
            1 for item in metadata_meshes if item.get("sourceConceptId") in education_by_id
        ),
        "encyclopediaArticleCount": len(article_by_entity),
        "encyclopediaArticleSha256": hashlib.sha256(
            (data_root / "demo" / "encyclopedia_articles.jsonl").read_bytes()
        ).hexdigest(),
        "sourceDomains": sorted(hosts),
        "sourceCheck": "HTTPS、域名 allowlist、引用链、实际 GLB 网格及已知文案风险已由脚本检查；医学内容仍为 draft，不代表临床审核。",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="校验课程演示 allowlist、来源链、文案边界和真实 mesh 映射")
    parser.add_argument("--output", type=Path, help="可选：将 JSON 验收报告写入指定路径")
    args = parser.parse_args()
    report = build_course_report()
    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0 if report["result"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
