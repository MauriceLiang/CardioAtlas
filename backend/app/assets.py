from __future__ import annotations

import hashlib
import json
import struct
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ASSET_PATH = PROJECT_ROOT / "frontend" / "public" / "assets" / "heart.glb"
SHOWCASE_ASSET_PATH = PROJECT_ROOT / "frontend" / "public" / "assets" / "heart-realistic-neshallads.glb"
PREVIOUS_SHOWCASE_ASSET_PATH = PROJECT_ROOT / "frontend" / "public" / "assets" / "heart-bodyparts3d-v4-original.glb"
ASSET_MANIFEST_PATH = PROJECT_ROOT / "data" / "assets" / "model_asset_manifest.json"
MESH_MAP_PATH = PROJECT_ROOT / "data" / "assets" / "mesh_map.json"


class AssetVerificationError(ValueError):
    pass


def inspect_glb(path: Path = ASSET_PATH) -> dict[str, Any]:
    raw = path.read_bytes()
    if len(raw) < 20 or raw[:4] != b"glTF":
        raise AssetVerificationError("文件不是有效的 GLB")
    version, declared_length = struct.unpack_from("<II", raw, 4)
    if version != 2 or declared_length != len(raw):
        raise AssetVerificationError("GLB 版本或总长度不匹配")

    json_length, chunk_type = struct.unpack_from("<II", raw, 12)
    if chunk_type != 0x4E4F534A or 20 + json_length > len(raw):
        raise AssetVerificationError("GLB 缺少有效 JSON chunk")
    document = json.loads(raw[20 : 20 + json_length].decode("utf-8").rstrip(" \t\r\n\0"))

    mesh_by_index = document.get("meshes", [])
    nodes: list[dict[str, Any]] = []
    for node in document.get("nodes", []):
        mesh_index = node.get("mesh")
        if mesh_index is None:
            continue
        mesh = mesh_by_index[mesh_index]
        vertices = 0
        triangles = 0
        for primitive in mesh.get("primitives", []):
            if primitive.get("mode", 4) != 4:
                raise AssetVerificationError(f"网格 {node.get('name')} 不是三角形图元")
            position_accessor = document["accessors"][primitive["attributes"]["POSITION"]]
            vertices += position_accessor["count"]
            indices = primitive.get("indices")
            triangles += (
                document["accessors"][indices]["count"] // 3
                if indices is not None
                else position_accessor["count"] // 3
            )
        nodes.append(
            {
                "name": node.get("name", ""),
                "meshName": mesh.get("name", ""),
                "vertices": vertices,
                "triangles": triangles,
            }
        )

    return {
        "sha256": hashlib.sha256(raw).hexdigest(),
        "byteLength": len(raw),
        "glbVersion": version,
        "copyright": document.get("asset", {}).get("copyright"),
        "nodeCount": len(document.get("nodes", [])),
        "meshCount": len(mesh_by_index),
        "totalVertices": sum(node["vertices"] for node in nodes),
        "totalTriangles": sum(node["triangles"] for node in nodes),
        "meshNames": [node["name"] for node in nodes],
        "meshes": nodes,
        "materials": [material.get("name", "") for material in document.get("materials", [])],
    }


def verify_model_asset() -> dict[str, Any]:
    manifest = json.loads(ASSET_MANIFEST_PATH.read_text(encoding="utf-8"))
    mesh_map = json.loads(MESH_MAP_PATH.read_text(encoding="utf-8"))
    audit = inspect_glb()

    expected = manifest["asset"]
    for key in ("sha256", "byteLength", "meshCount", "totalVertices", "totalTriangles", "meshNames"):
        if expected[key] != audit[key]:
            raise AssetVerificationError(
                f"{key} 与模型不匹配：manifest={expected[key]!r}, actual={audit[key]!r}"
            )

    if mesh_map["assetSha256"] != audit["sha256"]:
        raise AssetVerificationError("mesh_map 的 assetSha256 与模型不匹配")
    actual_names = set(audit["meshNames"])
    seen_entity_ids: set[str] = set()
    for mapping in mesh_map["mappings"]:
        if mapping["entityId"] in seen_entity_ids:
            raise AssetVerificationError(f"重复 entityId 映射：{mapping['entityId']}")
        seen_entity_ids.add(mapping["entityId"])
        if not mapping["meshNames"] or not set(mapping["meshNames"]) <= actual_names:
            raise AssetVerificationError(f"映射引用不存在的 mesh：{mapping['entityId']}")

    required_coronaries = {
        "anatomy.left_coronary_artery": "VH_M_left_coronary_artery",
        "anatomy.right_coronary_artery": "VH_M_right_coronary_artery",
    }
    actual_mappings = {item["entityId"]: item["meshNames"] for item in mesh_map["mappings"]}
    for entity_id, mesh_name in required_coronaries.items():
        if actual_mappings.get(entity_id) != [mesh_name]:
            raise AssetVerificationError(f"冠脉映射不匹配：{entity_id}")

    showcase_expected = manifest.get("showcase")
    if not showcase_expected or showcase_expected.get("file") != "/assets/heart-realistic-neshallads.glb":
        raise AssetVerificationError("缺少写实外观展示模型的审核清单")
    if showcase_expected.get("role") != "showcase" or showcase_expected.get("selectableAnatomy") is not False:
        raise AssetVerificationError("写实模型必须明确标记为外观展示资产，且不可用于解剖拾取")
    showcase_audit = inspect_glb(SHOWCASE_ASSET_PATH)
    for key in ("sha256", "byteLength", "meshCount", "totalVertices", "totalTriangles", "meshNames"):
        if showcase_expected.get(key) != showcase_audit[key]:
            raise AssetVerificationError(
                f"showcase.{key} 与模型不匹配：manifest={showcase_expected.get(key)!r}, actual={showcase_audit[key]!r}"
            )
    audit["showcaseAsset"] = {
        key: showcase_audit[key]
        for key in ("sha256", "byteLength", "meshCount", "totalVertices", "totalTriangles", "meshNames")
    }

    previous_expected = manifest.get("previousShowcase")
    if not previous_expected or previous_expected.get("file") != "/assets/heart-bodyparts3d-v4-original.glb":
        raise AssetVerificationError("缺少上一版外观模型的历史资产清单")
    previous_audit = inspect_glb(PREVIOUS_SHOWCASE_ASSET_PATH)
    for key in ("sha256", "byteLength", "meshCount", "totalVertices", "totalTriangles", "meshNames"):
        if previous_expected.get(key) != previous_audit[key]:
            raise AssetVerificationError(
                f"previousShowcase.{key} 与模型不匹配：manifest={previous_expected.get(key)!r}, actual={previous_audit[key]!r}"
            )
    audit["previousShowcaseAsset"] = {
        key: previous_audit[key]
        for key in ("sha256", "byteLength", "meshCount", "totalVertices", "totalTriangles", "meshNames")
    }

    return audit
