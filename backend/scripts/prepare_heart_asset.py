from __future__ import annotations

import argparse
import csv
import hashlib
import json
import io
import struct
import urllib.request
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ASSET_PATH = PROJECT_ROOT / "frontend" / "public" / "assets" / "heart.glb"
MANIFEST_PATH = PROJECT_ROOT / "data" / "assets" / "model_asset_manifest.json"
HEART_URL = (
    "https://cdn.humanatlas.io/digital-objects/ref-organ/"
    "heart-male/v1.3/assets/3d-vh-m-heart.glb"
)
VASCULATURE_URL = (
    "https://cdn.humanatlas.io/digital-objects/ref-organ/"
    "blood-vasculature-male/v1.3/assets/3d-vh-m-blood-vasculature.glb"
)
HEART_CROSSWALK_URL = (
    "https://cdn.humanatlas.io/digital-objects/ref-organ/"
    "heart-male/v1.3/assets/crosswalk.csv"
)
VASCULATURE_CROSSWALK_URL = (
    "https://cdn.humanatlas.io/digital-objects/ref-organ/"
    "blood-vasculature-male/v1.3/assets/crosswalk.csv"
)
HEART_SHA256 = "689df039c8bc264ea06a44cd926762976f0666c0ff2dc532d046409b185e6b0c"
VASCULATURE_SHA256 = "3a9fe60549769f3a27c15a0901a055e7c4fd3a9f4a37f39a77f5047f0166d4c3"
HEART_CROSSWALK_SHA256 = "9c8ce8f37228aaeab359ffb7c40b83904062b773bf464a7ca5d5f7f7636f9313"
VASCULATURE_CROSSWALK_SHA256 = "854c93e70886689aec0791ddfab60f57d392c92cfb2650a55012879d53f16deb"
VASCULAR_ROOT_NAME = "VH_M_blood_vasculature_of_heart"
ATTRIBUTION = (
    "3D Reference Organ for Heart, Male v1.3 and the heart vasculature subset "
    "from Blood Vasculature, Male v1.3, Human Reference Atlas (HuBMAP), "
    "Kristen Browne and Heidi Schlehlein, CC BY 4.0. Combined by CardioAtlas; "
    "node labels and ontology identifiers are retained from the source GLBs."
)
LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"

LABELS_ZH = {
    "mitral valve": "二尖瓣",
    "tricuspid valve": "三尖瓣",
    "aortic valve": "主动脉瓣",
    "pulmonary valve": "肺动脉瓣",
    "Anterior papillary muscle of left ventricle": "左心室前乳头肌",
    "Anterolateral head of lateral papillary muscle of left ventricle": "左心室外侧乳头肌前外侧头",
    "Septal papillary muscle of right ventricle": "右心室隔侧乳头肌",
    "Posterior papillary muscle of right ventricle": "右心室后乳头肌",
    "Posteromedial head of posterior papillary muscle of left ventricle": "左心室后乳头肌后内侧头",
    "left cardiac atrium": "左心房",
    "right cardiac atrium": "右心房",
    "heart left ventricle": "左心室",
    "heart right ventricle": "右心室",
    "interventricular septum": "室间隔",
    "arch of aorta": "主动脉弓",
    "ascending aorta": "升主动脉",
    "brachiocephalic artery": "头臂动脉",
    "brachiocephalic artery plus branches": "头臂动脉及其分支",
    "left common carotid artery plus branches": "左颈总动脉及其分支",
    "left subclavian artery": "左锁骨下动脉",
    "descending aorta": "降主动脉",
    "Anterior descending branch of left pulmonary artery": "左肺动脉前降支",
    "marginal branch of right coronary artery": "右冠状动脉边缘支",
    "Posterior interventricular branch of right coronary artery": "右冠状动脉后室间支",
    "Diagonal branch of anterior descending branch of left coronary artery": "左冠状动脉前降支对角支",
    "left coronary artery": "左冠状动脉",
    "right coronary artery": "右冠状动脉",
    "Left marginal artery": "左缘动脉",
    "left pulmonary artery": "左肺动脉",
    "right pulmonary artery": "右肺动脉",
    "pulmonary trunk": "肺动脉干",
    "great vein of heart": "心大静脉",
    "middle cardiac vein": "心中静脉",
    "Oblique vein of left atrium": "左心房斜静脉",
    "Anterior cardiac vein": "心前静脉",
    "coronary sinus": "冠状静脉窦",
    "Posterior vein of left ventricle": "左心室后静脉",
    "small cardiac vein": "心小静脉",
    "right inferior pulmonary vein": "右下肺静脉",
    "right superior pulmonary vein": "右上肺静脉",
    "left inferior pulmonary vein": "左下肺静脉",
    "left superior pulmonary vein": "左上肺静脉",
    "Left brachiocephalic vein": "左头臂静脉",
    "Right brachiocephalic vein": "右头臂静脉",
    "superior vena cava": "上腔静脉",
    "inferior vena cava": "下腔静脉",
}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fetch_or_read(path: Path | None, url: str, expected_hash: str) -> tuple[bytes, str]:
    if path is None:
        request = urllib.request.Request(url, headers={"User-Agent": "CardioAtlas/1.3"})
        with urllib.request.urlopen(request, timeout=60) as response:
            raw = response.read()
    else:
        raw = path.read_bytes()
    actual_hash = sha256(raw)
    if actual_hash != expected_hash:
        raise ValueError(f"源文件 SHA-256 不匹配：{url} ({actual_hash})")
    return raw, actual_hash


def parse_glb(raw: bytes, label: str) -> tuple[dict[str, Any], bytes]:
    if len(raw) < 20:
        raise ValueError(f"{label} 不是有效的 GLB")
    magic, version, declared_length = struct.unpack_from("<4sII", raw, 0)
    if magic != b"glTF" or version != 2 or declared_length != len(raw):
        raise ValueError(f"{label} GLB 头或长度不匹配")
    document: dict[str, Any] | None = None
    binary = b""
    offset = 12
    while offset < len(raw):
        chunk_length, chunk_type = struct.unpack_from("<I4s", raw, offset)
        start = offset + 8
        end = start + chunk_length
        if end > len(raw):
            raise ValueError(f"{label} 存在越界 GLB chunk")
        if chunk_type == b"JSON":
            document = json.loads(raw[start:end].decode("utf-8").rstrip(" \t\r\n\0"))
        elif chunk_type == b"BIN\0":
            binary = raw[start:end]
        offset = end
    if document is None or "buffers" not in document:
        raise ValueError(f"{label} 缺少 GLB JSON 或内部 buffer")
    return document, binary


def descendants(nodes: list[dict[str, Any]], root: int) -> list[int]:
    result: list[int] = []

    def visit(index: int) -> None:
        if index in result:
            raise ValueError("GLB 节点层级存在循环")
        result.append(index)
        for child in nodes[index].get("children", []):
            visit(child)

    visit(root)
    return result


def index_references(mesh: dict[str, Any]) -> tuple[list[int], list[int]]:
    accessor_ids: list[int] = []
    material_ids: list[int] = []
    for primitive in mesh.get("primitives", []):
        accessor_ids.extend(primitive.get("attributes", {}).values())
        if primitive.get("indices") is not None:
            accessor_ids.append(primitive["indices"])
        for target in primitive.get("targets", []):
            accessor_ids.extend(target.values())
        if primitive.get("material") is not None:
            material_ids.append(primitive["material"])
    return list(dict.fromkeys(accessor_ids)), list(dict.fromkeys(material_ids))


def accessor_component_count(accessor_type: str) -> int:
    component_counts = {
        "SCALAR": 1,
        "VEC2": 2,
        "VEC3": 3,
        "VEC4": 4,
        "MAT2": 4,
        "MAT3": 9,
        "MAT4": 16,
    }
    if accessor_type not in component_counts:
        raise ValueError(f"GLB accessor 类型不支持：{accessor_type}")
    return component_counts[accessor_type]


def append_accessor_data(
    accessor_source: dict[str, Any],
    source_document: dict[str, Any],
    source_binary: bytes,
    output_binary: bytearray,
    output_buffer_views: list[dict[str, Any]],
) -> tuple[dict[str, Any], int]:
    if accessor_source.get("sparse"):
        raise ValueError("当前 HRA 模型出现未预期的 sparse accessor")
    accessor = dict(accessor_source)
    old_view_id = accessor.get("bufferView")
    if old_view_id is None:
        raise ValueError("HRA 访问器缺少 bufferView")
    old_view = source_document["bufferViews"][old_view_id]
    component_size = {
        5120: 1,
        5121: 1,
        5122: 2,
        5123: 2,
        5125: 4,
        5126: 4,
    }.get(accessor["componentType"])
    if component_size is None:
        raise ValueError(f"GLB accessor componentType 不支持：{accessor['componentType']}")
    element_size = component_size * accessor_component_count(accessor["type"])
    stride = old_view.get("byteStride", element_size)
    source_offset = old_view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    byte_length = (
        (accessor["count"] - 1) * stride + element_size
        if accessor["count"]
        else 0
    )
    end = source_offset + byte_length
    if end > len(source_binary):
        raise ValueError("GLB accessor 超出源二进制长度")
    while len(output_binary) % 4:
        output_binary.append(0)
    new_view = {
        "buffer": 0,
        "byteOffset": len(output_binary),
        "byteLength": byte_length,
    }
    if old_view.get("byteStride") is not None:
        new_view["byteStride"] = stride
    if old_view.get("target") is not None:
        new_view["target"] = old_view["target"]
    if old_view.get("name") is not None:
        new_view["name"] = f"{old_view['name']}-{len(output_buffer_views)}"
    view_id = len(output_buffer_views)
    output_buffer_views.append(new_view)
    output_binary.extend(source_binary[source_offset:end])
    accessor["bufferView"] = view_id
    accessor.pop("byteOffset", None)
    return accessor, view_id


def merge_document(
    heart: dict[str, Any],
    heart_bin: bytes,
    vasculature: dict[str, Any],
    vasculature_bin: bytes,
    source_binaries: dict[str, bytes],
    source_crosswalks: dict[str, dict[str, dict[str, str]]],
) -> tuple[dict[str, Any], bytes, list[dict[str, Any]]]:
    if heart.get("images") or vasculature.get("images"):
        raise ValueError("该合并器只支持当前两个无纹理 HRA 模型")
    heart_nodes = heart["nodes"]
    vascular_nodes = vasculature["nodes"]
    heart_roots = heart["scenes"][heart.get("scene", 0)].get("nodes", [])
    if len(heart_roots) != 1:
        raise ValueError("心脏 GLB 的根节点结构与已核验输入不一致")
    vascular_root = next(
        (i for i, node in enumerate(vascular_nodes) if node.get("name") == VASCULAR_ROOT_NAME),
        None,
    )
    if vascular_root is None:
        raise ValueError(f"血管 GLB 中找不到心脏血管子树 {VASCULAR_ROOT_NAME}")

    node_sources = [
        (heart, heart_nodes, descendants(heart_nodes, heart_roots[0]), "heart"),
        (
            vasculature,
            vascular_nodes,
            descendants(vascular_nodes, vascular_root),
            "blood_vasculature",
        ),
    ]
    output_nodes: list[dict[str, Any]] = []
    output_meshes: list[dict[str, Any]] = []
    output_accessors: list[dict[str, Any]] = []
    output_buffer_views: list[dict[str, Any]] = []
    output_materials: list[dict[str, Any]] = []
    output_binary = bytearray()
    structure_records: list[dict[str, Any]] = []
    scene_roots: list[int] = []

    for source, source_nodes, included_nodes, source_kind in node_sources:
        node_map = {old: len(output_nodes) + offset for offset, old in enumerate(included_nodes)}
        included_mesh_ids = list(
            dict.fromkeys(
                source_nodes[index]["mesh"]
                for index in included_nodes
                if source_nodes[index].get("mesh") is not None
            )
        )
        mesh_map = {old: len(output_meshes) + offset for offset, old in enumerate(included_mesh_ids)}
        mesh_accessor_ids: list[int] = []
        mesh_material_ids: list[int] = []
        for old_mesh_id in included_mesh_ids:
            accessor_ids, material_ids = index_references(source["meshes"][old_mesh_id])
            mesh_accessor_ids.extend(accessor_ids)
            mesh_material_ids.extend(material_ids)
        mesh_accessor_ids = list(dict.fromkeys(mesh_accessor_ids))
        mesh_material_ids = list(dict.fromkeys(mesh_material_ids))

        accessor_base = len(output_accessors)
        accessor_map = {old: accessor_base + offset for offset, old in enumerate(mesh_accessor_ids)}
        for accessor_id in mesh_accessor_ids:
            accessor, _ = append_accessor_data(
                source["accessors"][accessor_id],
                source,
                source_binaries[source_kind],
                output_binary,
                output_buffer_views,
            )
            output_accessors.append(accessor)

        material_base = len(output_materials)
        material_map = {
            old: material_base + offset for offset, old in enumerate(mesh_material_ids)
        }
        output_materials.extend(dict(source["materials"][i]) for i in mesh_material_ids)

        for old_mesh_id in included_mesh_ids:
            mesh = dict(source["meshes"][old_mesh_id])
            primitives = []
            for primitive_source in mesh.get("primitives", []):
                primitive = dict(primitive_source)
                primitive["attributes"] = {
                    key: accessor_map[value]
                    for key, value in primitive_source["attributes"].items()
                }
                if primitive_source.get("indices") is not None:
                    primitive["indices"] = accessor_map[primitive_source["indices"]]
                if primitive_source.get("material") is not None:
                    primitive["material"] = material_map[primitive_source["material"]]
                if primitive_source.get("targets"):
                    primitive["targets"] = [
                        {key: accessor_map[value] for key, value in target.items()}
                        for target in primitive_source["targets"]
                    ]
                primitives.append(primitive)
            mesh["primitives"] = primitives
            output_meshes.append(mesh)

        for old_node_id in included_nodes:
            node = dict(source_nodes[old_node_id])
            if node.get("mesh") is not None:
                node["mesh"] = mesh_map[node["mesh"]]
            if node.get("children") is not None:
                node["children"] = [node_map[child] for child in node["children"]]
            if node.get("skin") is not None or node.get("camera") is not None:
                raise ValueError("当前模型包含本合并器不支持的 skin 或 camera 节点")
            output_nodes.append(node)
            if node.get("mesh") is not None:
                node_name = node.get("name", "")
                crosswalk_row = source_crosswalks[source_kind].get(node_name)
                if crosswalk_row is None:
                    raise ValueError(f"官方 crosswalk 未包含节点 {node_name}")
                source_concept_id = crosswalk_row["OntologyID"]
                source_label = crosswalk_row["label"]
                extras = node.get("extras", {})
                if extras.get("ontologyid") != source_concept_id or extras.get("label") != source_label:
                    raise ValueError(f"GLB extras 与官方 crosswalk 不一致：{node_name}")
                structure_records.append(
                    {
                        "name": node_name,
                        "sourceLabel": source_label,
                        "displayNameZh": LABELS_ZH.get(source_label, source_label),
                        "sourceConceptId": source_concept_id,
                        "sourceAsset": source_kind,
                        "vertices": sum(
                            source["accessors"][primitive["attributes"]["POSITION"]]["count"]
                            for primitive in source["meshes"][source_nodes[old_node_id]["mesh"]].get("primitives", [])
                        ),
                        "triangles": sum(
                            source["accessors"][primitive["indices"]]["count"] // 3
                            if primitive.get("indices") is not None
                            else source["accessors"][primitive["attributes"]["POSITION"]]["count"] // 3
                            for primitive in source["meshes"][source_nodes[old_node_id]["mesh"]].get("primitives", [])
                        ),
                    }
                )

        source_root = heart_roots[0] if source_kind == "heart" else vascular_root
        scene_roots.append(node_map[source_root])

    document = {
        "asset": {
            "version": "2.0",
            "generator": "CardioAtlas HRA source-preserving GLB merge",
            "copyright": ATTRIBUTION,
        },
        "scene": 0,
        "scenes": [{"nodes": scene_roots}],
        "nodes": output_nodes,
        "meshes": output_meshes,
        "accessors": output_accessors,
        "bufferViews": output_buffer_views,
        "buffers": [{"byteLength": len(output_binary)}],
        "materials": output_materials,
    }
    return document, bytes(output_binary), structure_records


def write_glb(path: Path, document: dict[str, Any], binary: bytes) -> bytes:
    json_data = json.dumps(document, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    json_data += b" " * ((-len(json_data)) % 4)
    binary_data = binary + b"\0" * ((-len(binary)) % 4)
    total_length = 12 + 8 + len(json_data) + 8 + len(binary_data)
    raw = bytearray(struct.pack("<4sII", b"glTF", 2, total_length))
    raw.extend(struct.pack("<I4s", len(json_data), b"JSON"))
    raw.extend(json_data)
    raw.extend(struct.pack("<I4s", len(binary_data), b"BIN\0"))
    raw.extend(binary_data)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return bytes(raw)


def write_manifest(
    raw: bytes,
    document: dict[str, Any],
    structures: list[dict[str, Any]],
    heart_hash: str,
    vasculature_hash: str,
    heart_crosswalk_hash: str,
    vasculature_crosswalk_hash: str,
) -> None:
    names = [item["name"] for item in structures]
    manifest = {
        "schemaVersion": "1.3.0",
        "asset": {
            "assetId": "asset.heart.reference",
            "assetVersion": "hra-male-heart-v1.3-cardiac-vasculature-v1.3",
            "file": "/assets/heart.glb",
            "sourceRepo": "https://humanatlas.io/3d-reference-library",
            "sourceUrl": HEART_URL,
            "license": "CC BY 4.0",
            "licenseUrl": LICENSE_URL,
            "attribution": ATTRIBUTION,
            "sha256": sha256(raw),
            "byteLength": len(raw),
            "glbVersion": 2,
            "nodeCount": len(document["nodes"]),
            "meshCount": len(document["meshes"]),
            "totalVertices": sum(item["vertices"] for item in structures),
            "totalTriangles": sum(item["triangles"] for item in structures),
            "meshNames": names,
            "materials": [
                material.get("name", "") for material in document.get("materials", [])
            ],
            "meshes": structures,
            "sources": [
                {
                    "title": "3D Reference Organ for Heart, Male v1.3",
                    "creators": ["Kristen Browne", "Heidi Schlehlein"],
                    "url": HEART_URL,
                    "doi": "https://doi.org/10.48539/HBM564.WKNG.249",
                    "license": "CC BY 4.0",
                    "sha256": heart_hash,
                    "crosswalkUrl": HEART_CROSSWALK_URL,
                    "crosswalkSha256": heart_crosswalk_hash,
                },
                {
                    "title": "3D Reference Organ for Blood Vasculature, Male v1.3",
                    "creators": ["Kristen Browne", "Heidi Schlehlein"],
                    "url": VASCULATURE_URL,
                    "doi": "https://doi.org/10.48539/HBM473.XTPP.725",
                    "license": "CC BY 4.0",
                    "sha256": vasculature_hash,
                    "crosswalkUrl": VASCULATURE_CROSSWALK_URL,
                    "crosswalkSha256": vasculature_crosswalk_hash,
                    "selectedSubtree": VASCULAR_ROOT_NAME,
                },
            ],
            "conversionChain": [
                "CardioAtlas retains all geometry and node metadata from the official HRA male heart v1.3 GLB.",
                "CardioAtlas adds the heart vasculature subtree from the official HRA male blood vasculature v1.3 GLB; unrelated vessels are omitted.",
                "Source geometry, source labels, ontology identifiers, coordinates, and materials are preserved; the two GLBs are repackaged into one selectable reference scene.",
            ],
            "reviewStatus": {
                "assetIntegrity": "verified_locally",
                "license": "verified_against_human_reference_atlas_release_metadata",
                "clinicalAnatomyReview": "not_performed_in_CardioAtlas",
            },
            "limitations": [
                "The HRA reference represents one male Visible Human subject; it is not patient-specific and does not describe every person's anatomy.",
                "This is static reference geometry, not a heartbeat, hemodynamic simulation, diagnostic model, or treatment-planning model.",
                "Some source node names conflict with source label or ontology metadata; the interface displays the retained source label and ontology ID, not an inferred name.",
                "CardioAtlas publishes mesh-to-knowledge mappings as formal teaching material under the project owner's directive; no clinical anatomy review is claimed.",
            ],
        },
    }
    MANIFEST_PATH.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="合并官方 HRA 男性心脏及心脏血管网格，输出 CardioAtlas GLB。"
    )
    parser.add_argument("--heart-source", type=Path)
    parser.add_argument("--vasculature-source", type=Path)
    parser.add_argument("--heart-crosswalk", type=Path)
    parser.add_argument("--vasculature-crosswalk", type=Path)
    parser.add_argument("--output", type=Path, default=ASSET_PATH)
    args = parser.parse_args()

    heart_raw, heart_hash = fetch_or_read(args.heart_source, HEART_URL, HEART_SHA256)
    vasculature_raw, vasculature_hash = fetch_or_read(
        args.vasculature_source, VASCULATURE_URL, VASCULATURE_SHA256
    )
    heart_crosswalk_raw, heart_crosswalk_hash = fetch_or_read(
        args.heart_crosswalk, HEART_CROSSWALK_URL, HEART_CROSSWALK_SHA256
    )
    vasculature_crosswalk_raw, vasculature_crosswalk_hash = fetch_or_read(
        args.vasculature_crosswalk,
        VASCULATURE_CROSSWALK_URL,
        VASCULATURE_CROSSWALK_SHA256,
    )
    source_crosswalks = {
        "heart": {
            row["node_name"]: row
            for row in csv.DictReader(io.StringIO(heart_crosswalk_raw.decode("utf-8-sig")))
        },
        "blood_vasculature": {
            row["node_name"]: row
            for row in csv.DictReader(io.StringIO(vasculature_crosswalk_raw.decode("utf-8-sig")))
        },
    }
    heart, heart_bin = parse_glb(heart_raw, "HRA male heart")
    vasculature, vasculature_bin = parse_glb(vasculature_raw, "HRA male vasculature")
    document, binary, structures = merge_document(
        heart,
        heart_bin,
        vasculature,
        vasculature_bin,
        {"heart": heart_bin, "blood_vasculature": vasculature_bin},
        source_crosswalks,
    )
    if len({item["name"] for item in structures}) != len(structures):
        raise ValueError("合并后的网格节点名不唯一")
    output_raw = write_glb(args.output, document, binary)
    write_manifest(
        output_raw,
        document,
        structures,
        heart_hash,
        vasculature_hash,
        heart_crosswalk_hash,
        vasculature_crosswalk_hash,
    )
    print(
        json.dumps(
            {
                "output": str(args.output),
                "sha256": sha256(output_raw),
                "byteLength": len(output_raw),
                "nodeCount": len(document["nodes"]),
                "meshCount": len(document["meshes"]),
                "totalVertices": sum(item["vertices"] for item in structures),
                "totalTriangles": sum(item["triangles"] for item in structures),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
