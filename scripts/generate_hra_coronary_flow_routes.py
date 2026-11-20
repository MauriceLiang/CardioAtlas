#!/usr/bin/env python3
"""Derive a labelled anatomical path from the bundled HRA heart GLB.

The path is a surface-geometry visualization, not a CFD solution. It follows
the actual ascending-aorta, left-coronary, and LAD triangle meshes and keeps
their source asset hash for browser-side integrity checks.
Requires Python 3, NumPy, and VTK.
"""

from __future__ import annotations

import hashlib
import json
import struct
from pathlib import Path

import numpy as np
import vtk
from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray, vtk_to_numpy


ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "frontend/public/assets/heart.glb"
OUTPUT = ROOT / "frontend/public/assets/hra-coronary-flow-routes.json"
MANIFEST = ROOT / "data/assets/hra_coronary_flow_manifest.json"

AORTA = "VH_M_ascending_aorta"
AORTIC_VALVE = "VH_M_aortic_valve"
LEFT_MAIN = "VH_M_left_coronary_artery"
LAD = "VH_M_left_anterior_descending_artery"
REQUIRED_MESHES = [AORTA, AORTIC_VALVE, LEFT_MAIN, LAD]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_glb(path: Path) -> tuple[dict, bytes]:
    data = path.read_bytes()
    if data[:4] != b"glTF":
        raise ValueError(f"Not a GLB file: {path}")
    offset = 12
    document = None
    binary = b""
    while offset < len(data):
        length, chunk_type = struct.unpack_from("<I4s", data, offset)
        offset += 8
        chunk = data[offset : offset + length]
        offset += length
        if chunk_type == b"JSON":
            document = json.loads(chunk.decode("utf-8").rstrip(" \0"))
        elif chunk_type == b"BIN\0":
            binary = chunk
    if document is None:
        raise ValueError("GLB has no JSON scene")
    return document, binary


def accessor_array(document: dict, binary: bytes, accessor_index: int) -> np.ndarray:
    accessor = document["accessors"][accessor_index]
    view = document["bufferViews"][accessor["bufferView"]]
    dtype = {5123: "<u2", 5125: "<u4", 5126: "<f4"}[accessor["componentType"]]
    components = {"SCALAR": 1, "VEC3": 3}[accessor["type"]]
    item_size = np.dtype(dtype).itemsize
    stride = view.get("byteStride", item_size * components)
    offset = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    return np.ndarray(
        (accessor["count"], components),
        dtype=dtype,
        buffer=binary,
        offset=offset,
        strides=(stride, item_size),
    )


def node_matrix(node: dict) -> np.ndarray:
    if "matrix" in node:
        return np.asarray(node["matrix"], dtype=np.float64).reshape((4, 4), order="F")
    translation = np.asarray(node.get("translation", [0, 0, 0]), dtype=np.float64)
    scale = np.asarray(node.get("scale", [1, 1, 1]), dtype=np.float64)
    x, y, z, w = node.get("rotation", [0, 0, 0, 1])
    rotation = np.asarray(
        [
            [1 - 2 * y * y - 2 * z * z, 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * x * x - 2 * z * z, 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * x * x - 2 * y * y],
        ],
        dtype=np.float64,
    )
    matrix = np.eye(4)
    matrix[:3, :3] = rotation @ np.diag(scale)
    matrix[:3, 3] = translation
    return matrix


def load_named_meshes(document: dict, binary: bytes) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    nodes = document["nodes"]
    meshes = document["meshes"]
    result: dict[str, tuple[np.ndarray, np.ndarray]] = {}

    def visit(node_index: int, parent: np.ndarray) -> None:
        node = nodes[node_index]
        transform = parent @ node_matrix(node)
        if "mesh" in node:
            vertex_parts = []
            triangle_parts = []
            for primitive in meshes[node["mesh"]]["primitives"]:
                positions = accessor_array(document, binary, primitive["attributes"]["POSITION"]).astype(np.float64)
                positions = (np.column_stack([positions, np.ones(len(positions))]) @ transform.T)[:, :3]
                indices = primitive.get("indices")
                triangles = (
                    np.arange(len(positions), dtype=np.int64).reshape(-1, 3)
                    if indices is None
                    else accessor_array(document, binary, indices).reshape(-1, 3).astype(np.int64)
                )
                triangle_parts.append(triangles + sum(len(part) for part in vertex_parts))
                vertex_parts.append(positions)
            result[node["name"]] = (np.concatenate(vertex_parts), np.concatenate(triangle_parts))
        for child in node.get("children", []):
            visit(child, transform)

    for node_index in document["scenes"][document.get("scene", 0)]["nodes"]:
        visit(node_index, np.eye(4))
    return result


def polydata(points: np.ndarray, faces: np.ndarray) -> vtk.vtkPolyData:
    vtk_points = vtk.vtkPoints()
    vtk_points.SetData(numpy_to_vtk(points.astype(np.float32), deep=True))
    cells = vtk.vtkCellArray()
    cells.SetData(
        numpy_to_vtkIdTypeArray(np.arange(0, len(faces) * 3 + 1, 3, dtype=np.int64), deep=True),
        numpy_to_vtkIdTypeArray(faces.astype(np.int64).ravel(), deep=True),
    )
    surface = vtk.vtkPolyData()
    surface.SetPoints(vtk_points)
    surface.SetPolys(cells)
    return surface


def point_normals(surface: vtk.vtkPolyData) -> np.ndarray:
    normals = vtk.vtkPolyDataNormals()
    normals.SetInputData(surface)
    normals.ConsistencyOn()
    normals.AutoOrientNormalsOn()
    normals.ComputePointNormalsOn()
    normals.SplittingOff()
    normals.Update()
    return vtk_to_numpy(normals.GetOutput().GetPointData().GetNormals()).astype(np.float64)


def closest_vertex(points: np.ndarray, target: np.ndarray) -> int:
    return int(np.argmin(np.einsum("ij,ij->i", points - target, points - target)))


def contact_pair(left: np.ndarray, right: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    locator = vtk.vtkStaticPointLocator()
    point_set = vtk.vtkPolyData()
    vtk_points = vtk.vtkPoints()
    vtk_points.SetData(numpy_to_vtk(left.astype(np.float32), deep=True))
    point_set.SetPoints(vtk_points)
    locator.SetDataSet(point_set)
    locator.BuildLocator()
    best_distance = float("inf")
    best_pair = (left[0], right[0])
    for point in right:
        index = locator.FindClosestPoint(point.tolist())
        distance = float(np.linalg.norm(left[index] - point))
        if distance < best_distance:
            best_distance = distance
            best_pair = (left[index], point)
    return best_pair[0].copy(), best_pair[1].copy()


def geodesic(surface: vtk.vtkPolyData, points: np.ndarray, start: np.ndarray, end: np.ndarray) -> np.ndarray:
    start_id = closest_vertex(points, start)
    end_id = closest_vertex(points, end)
    algorithm = vtk.vtkDijkstraGraphGeodesicPath()
    algorithm.SetInputData(surface)
    algorithm.SetStartVertex(start_id)
    algorithm.SetEndVertex(end_id)
    algorithm.Update()
    output = algorithm.GetOutput()
    if output.GetNumberOfPoints() < 2:
        raise RuntimeError(f"No connected triangle path between vertices {start_id} and {end_id}")
    path = vtk_to_numpy(output.GetPoints().GetData()).astype(np.float64)
    if np.linalg.norm(path[0] - points[start_id]) > np.linalg.norm(path[-1] - points[start_id]):
        path = path[::-1].copy()
    return path


def outward_surface_path(path: np.ndarray, mesh_points: np.ndarray, normals: np.ndarray) -> list[list[float]]:
    center = mesh_points.mean(axis=0)
    output = []
    for point in path:
        index = closest_vertex(mesh_points, point)
        normal = normals[index]
        if np.dot(normal, point - center) < 0:
            normal = -normal
        # The small outward offset prevents the line from being hidden by the
        # source surface. It remains registered to that exact mesh path.
        output.append(np.round(point + normal * 0.00035, 7).tolist())
    return output


def bridge_and_merge(segments: list[dict]) -> np.ndarray:
    merged: list[np.ndarray] = []
    for segment in segments:
        points = [np.asarray(point, dtype=np.float64) for point in segment["points"]]
        if merged:
            gap = float(np.linalg.norm(merged[-1] - points[0]))
            if gap > 1e-7:
                # These are the measured closest source-mesh contact points;
                # preserve the short connector rather than inventing a route.
                count = max(2, int(np.ceil(gap / 0.00025)))
                merged.extend(np.linspace(merged[-1], points[0], count + 1)[1:-1])
        merged.extend(points if not merged else points[1:])
    return np.asarray(merged)


def resample(points: np.ndarray, count: int = 360) -> list[list[float]]:
    distances = np.linalg.norm(np.diff(points, axis=0), axis=1)
    cumulative = np.concatenate([[0.0], np.cumsum(distances)])
    if cumulative[-1] <= 0:
        raise ValueError("Route has zero length")
    targets = np.linspace(0.0, cumulative[-1], count)
    sampled = np.column_stack([np.interp(targets, cumulative, points[:, axis]) for axis in range(3)])
    return np.round(sampled, 7).tolist()


def main() -> None:
    document, binary = read_glb(MODEL)
    meshes = load_named_meshes(document, binary)
    missing = [name for name in REQUIRED_MESHES if name not in meshes]
    if missing:
        raise RuntimeError(f"Required HRA vessel meshes are missing: {missing}")

    surfaces = {name: polydata(*meshes[name]) for name in (AORTA, LEFT_MAIN, LAD)}
    normals = {name: point_normals(surface) for name, surface in surfaces.items()}
    aorta_points = meshes[AORTA][0]
    lca_points = meshes[LEFT_MAIN][0]
    lad_points = meshes[LAD][0]
    valve_center = meshes[AORTIC_VALVE][0].mean(axis=0)

    inlet = aorta_points[closest_vertex(aorta_points, valve_center)]
    aorta_contact, lca_contact = contact_pair(aorta_points, lca_points)
    lca_branch_contact, lad_contact = contact_pair(lca_points, lad_points)
    lad_outlet = lad_points[np.argmax(np.linalg.norm(lad_points - lad_contact, axis=1))]

    raw_segments = [
        (AORTA, geodesic(surfaces[AORTA], aorta_points, inlet, aorta_contact)),
        (LEFT_MAIN, geodesic(surfaces[LEFT_MAIN], lca_points, lca_contact, lca_branch_contact)),
        (LAD, geodesic(surfaces[LAD], lad_points, lad_contact, lad_outlet)),
    ]
    segments = []
    for mesh_name, path in raw_segments:
        segments.append(
            {
                "meshName": mesh_name,
                "points": outward_surface_path(path, meshes[mesh_name][0], normals[mesh_name]),
            }
        )

    full_path = bridge_and_merge(segments)
    route = {
        "routeId": "ascending_aorta_to_lad",
        "label": "升主动脉 → 左冠状动脉 → 左前降支",
        "sourceLabel": "入口 · 升主动脉",
        "destinationLabel": "终点 · 左前降支",
        "intermediateLabels": ["左冠状动脉"],
        "waypoints": [
            {
                "label": "经过 · 左冠状动脉",
                "point": segments[1]["points"][len(segments[1]["points"]) // 2],
            }
        ],
        "meshNames": [AORTA, LEFT_MAIN, LAD],
        "segments": [{"meshName": segment["meshName"]} for segment in segments],
        "points": resample(full_path),
        "pathLengthModelUnits": round(float(np.linalg.norm(np.diff(full_path, axis=0), axis=1).sum()), 7),
    }

    source_hash = sha256_bytes(MODEL.read_bytes())
    route_document = {
        "schemaVersion": "1.0.0",
        "sourceAssetId": "asset.heart.reference",
        "sourceAssetSha256": source_hash,
        "method": "shortest paths on the named HRA triangle surfaces joined at measured closest mesh contacts",
        "flowModel": "animated anatomical path only; no lumen CFD, measured velocity field, or patient-specific flow",
        "animationDurationSeconds": 5,
        "routeCount": 1,
        "routes": [route],
    }
    encoded = (json.dumps(route_document, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_bytes(encoded)
    manifest = {
        "schemaVersion": "1.0.0",
        "sourceAsset": {
            "assetId": "asset.heart.reference",
            "file": "/assets/heart.glb",
            "sha256": source_hash,
        },
        "routes": {
            "file": "/assets/hra-coronary-flow-routes.json",
            "sha256": sha256_bytes(encoded),
            "byteLength": len(encoded),
            "count": 1,
            "animationDurationSeconds": route_document["animationDurationSeconds"],
            "routeId": route["routeId"],
            "label": route["label"],
            "sourceLabel": route["sourceLabel"],
            "intermediateLabels": route["intermediateLabels"],
            "destinationLabel": route["destinationLabel"],
            "routeMeshNames": route["meshNames"],
            "meshNames": REQUIRED_MESHES,
            "flowModel": route_document["flowModel"],
            "method": route_document["method"],
        },
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "result": "PASS",
                "sourceAssetSha256": source_hash,
                "route": route["label"],
                "segments": [
                    {"meshName": segment["meshName"], "pathPoints": len(segment["points"])}
                    for segment in segments
                ],
                "resampledPathPoints": len(route["points"]),
                "pathLengthModelUnits": route["pathLengthModelUnits"],
                "routeAssetSha256": manifest["routes"]["sha256"],
                "routeAssetBytes": len(encoded),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
