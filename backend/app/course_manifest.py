from __future__ import annotations

import json
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = PROJECT_ROOT / "data" / "demo" / "course_content_manifest.json"
ID_FIELDS = (
    "sourceIds",
    "statementIds",
    "entityIds",
    "relationIds",
    "supportRelationIds",
    "chunkIds",
    "sceneIds",
    "topicIds",
)


def load_course_manifest(project_root: Path = PROJECT_ROOT) -> dict[str, Any]:
    path = project_root / "data" / "demo" / "course_content_manifest.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"课程内容 manifest 无法读取：{path}") from exc
    if payload.get("schemaVersion") != "1.0.0" or payload.get("mode") != "course_demo":
        raise ValueError("课程内容 manifest 版本或模式无效")
    if payload.get("reviewStatusMutationAllowed") is not False:
        raise ValueError("课程 manifest 不得允许修改正式审核状态")
    for field in ID_FIELDS:
        values = payload.get(field)
        if not isinstance(values, list) or any(not isinstance(value, str) or not value for value in values):
            raise ValueError(f"课程内容 manifest 的 {field} 必须是字符串 ID 列表")
        if len(values) != len(set(values)):
            raise ValueError(f"课程内容 manifest 的 {field} 存在重复 ID")
    if not isinstance(payload.get("meshMappings"), list):
        raise ValueError("课程内容 manifest 缺少 meshMappings")
    if not isinstance(payload.get("sourceHostAllowlist"), list):
        raise ValueError("课程内容 manifest 缺少来源域名 allowlist")
    return payload


def course_ids(manifest: dict[str, Any]) -> set[str]:
    return {record_id for field in ID_FIELDS for record_id in manifest[field]}


def course_id_set(manifest: dict[str, Any], field: str) -> set[str]:
    if field not in ID_FIELDS:
        raise ValueError(f"未知的课程内容 ID 集合：{field}")
    return set(manifest[field])
