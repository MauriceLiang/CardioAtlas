#!/usr/bin/env python3
"""Derive whole-heart and coronary flow paths from the bundled HRA GLB.

Named vessel segments follow their source triangle meshes. Chamber and valve
transitions use a short interior chord through the source geometry centroid.
Lung, body, and myocardial microcirculation are deliberately documented as
off-model transitions; this is an educational path animation, not CFD.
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
OUTPUT = ROOT / "frontend/public/assets/hra-heart-flow-routes.json"
MANIFEST = ROOT / "data/assets/hra_heart_flow_manifest.json"

AORTA = "VH_M_ascending_aorta"
AORTIC_VALVE = "VH_M_aortic_valve"
LEFT_MAIN = "VH_M_left_coronary_artery"
LAD = "VH_M_left_anterior_descending_artery"
SVC = "VH_M_superior_vena_cava"
IVC_A = "VH_M_inferior_vena_cava_a"
IVC_B = "VH_M_inferior_vena_cava_b"
RA = "VH_M_right_cardiac_atrium"
TV = "VH_M_tricuspid_valve"
RV = "VH_M_heart_right_ventricle"
PULMONARY_VALVE = "VH_M_pulmonary_valve"
PULMONARY_TRUNK = "VH_M_pulmonary_trunk"
PA_L = "VH_M_pulmonary_artery_L"
PA_R = "VH_M_pulmonary_artery_R"
LA = "VH_M_left_cardiac_atrium"
MITRAL = "VH_M_mitral_valve"
LV = "VH_M_heart_left_ventricle"
ARCH = "VH_M_aortic_arch"
DA_A = "VH_M_descending_aorta_a"
DA_B = "VH_M_descending_aorta_b"
PV_LS = "VH_M_pulmonary_vein_L_sup"
PV_LI = "VH_M_pulmonary_vein_L_inf"
PV_RS = "VH_M_pulmonary_vein_R_sup"
PV_RI = "VH_M_pulmonary_vein_R_inf"
LAD_DIAGONAL_A = "VH_M_diagonal_branch_of_left_anterior_descending_artery"
LAD_DIAGONAL_B = "VH_M_diagonal_branch_of_anterior_descending_branch_of_left_coronary_artery"
RCA = "VH_M_right_coronary_artery"
RCA_MARGINAL = "VH_M_right_marginal_artery"
RCA_PDA = "VH_M_right_posterior_descending_artery"
BRA_A = "VH_M_brachiocephalic_artery_a"
BRA_B = "VH_M_brachiocephalic_artery_b"
LCCA_A = "VH_M_left_common_carotid_artery_a"
LCCA_B = "VH_M_left_common_carotid_artery_b"
LSA_A = "VH_M_left_subclavian_artery_a"
LSA_B = "VH_M_left_subclavian_artery_b"
GCV = "VH_M_great_cardiac_vein"
MCV = "VH_M_middle_cardiac_vein"
SCV = "VH_M_small_cardiac_vein"
POSTERIOR_LV_VEIN = "VH_M_posterior_vein_of_left_ventricle"
OBLIQUE_VEIN = "VH_M_oblique_vein_of_left_atrium"
CORONARY_SINUS = "VH_M_coronary_sinus"
ANTERIOR_CARDIAC_VEIN = "VH_M_anterior_cardiac_vein"

REQUIRED_MESHES = [
    AORTA, AORTIC_VALVE, LEFT_MAIN, LAD, SVC, IVC_A, IVC_B, RA, TV, RV,
    PULMONARY_VALVE, PULMONARY_TRUNK, PA_L, PA_R, LA, MITRAL, LV, ARCH,
    DA_A, DA_B, PV_LS, PV_LI, PV_RS, PV_RI, LAD_DIAGONAL_A, LAD_DIAGONAL_B,
    RCA, RCA_MARGINAL, RCA_PDA, BRA_A, BRA_B, LCCA_A, LCCA_B, LSA_A, LSA_B,
    GCV, MCV, SCV, POSTERIOR_LV_VEIN, OBLIQUE_VEIN, CORONARY_SINUS,
    ANTERIOR_CARDIAC_VEIN,
]

CHAMBER_AND_VALVE_MESHES = {
    RA, TV, RV, PULMONARY_VALVE, LA, MITRAL, LV, AORTIC_VALVE,
}

SOURCE_REFERENCES = [
    {
        "title": "NHLBI: How Blood Flows through the Heart",
        "url": "https://www.nhlbi.nih.gov/health/heart/blood-flow",
    },
    {
        "title": "NHLBI: What the Heart Looks Like",
        "url": "https://www.nhlbi.nih.gov/health/heart/anatomy",
    },
    {
        "title": "NCBI Bookshelf: Physiology, Coronary Circulation",
        "url": "https://www.ncbi.nlm.nih.gov/books/NBK482413/",
    },
    {
        "title": "NCBI Bookshelf: Anatomy, Thorax, Heart Veins",
        "url": "https://www.ncbi.nlm.nih.gov/books/NBK549786/",
    },
    {
        "title": "NCBI Bookshelf: Anatomy, Thorax, Coronary Sinus",
        "url": "https://www.ncbi.nlm.nih.gov/books/NBK557566/",
    },
    {
        "title": "NCBI Bookshelf: Anatomy, Thorax, Lung Veins",
        "url": "https://www.ncbi.nlm.nih.gov/books/NBK545205/",
    },
    {
        "title": "NHLBI: Coronary Heart Disease Causes and Prevention",
        "url": "https://www.nhlbi.nih.gov/health/coronary-heart-disease/causes",
    },
]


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


MESH_LABELS = {
    SVC: "上腔静脉", IVC_A: "下腔静脉（心脏段）", IVC_B: "下腔静脉（下段）",
    RA: "右心房", TV: "三尖瓣", RV: "右心室", PULMONARY_VALVE: "肺动脉瓣",
    PULMONARY_TRUNK: "肺动脉干", PA_L: "左肺动脉", PA_R: "右肺动脉",
    LA: "左心房", MITRAL: "二尖瓣", LV: "左心室", AORTIC_VALVE: "主动脉瓣",
    AORTA: "升主动脉", ARCH: "主动脉弓", DA_A: "降主动脉（上段）",
    DA_B: "降主动脉（下段）", PV_LS: "左上肺静脉", PV_LI: "左下肺静脉",
    PV_RS: "右上肺静脉", PV_RI: "右下肺静脉", LEFT_MAIN: "左冠状动脉",
    LAD: "左前降支", LAD_DIAGONAL_A: "前降支对角支（A）",
    LAD_DIAGONAL_B: "前降支对角支（B）", RCA: "右冠状动脉",
    RCA_MARGINAL: "右冠状动脉边缘支", RCA_PDA: "右冠状动脉后室间支",
    BRA_A: "头臂动脉（近端）", BRA_B: "头臂动脉（远端）",
    LCCA_A: "左颈总动脉（近端）", LCCA_B: "左颈总动脉（远端）",
    LSA_A: "左锁骨下动脉（近端）", LSA_B: "左锁骨下动脉（远端）",
    GCV: "心大静脉", MCV: "心中静脉", SCV: "心小静脉",
    POSTERIOR_LV_VEIN: "左心室后静脉", OBLIQUE_VEIN: "左心房斜静脉",
    CORONARY_SINUS: "冠状静脉窦", ANTERIOR_CARDIAC_VEIN: "心前静脉",
}


def connected_components(surface: vtk.vtkPolyData, points: np.ndarray) -> dict[int, np.ndarray]:
    connectivity = vtk.vtkPolyDataConnectivityFilter()
    connectivity.SetInputData(surface)
    connectivity.SetExtractionModeToAllRegions()
    connectivity.ColorRegionsOn()
    connectivity.Update()
    region_array = connectivity.GetOutput().GetPointData().GetArray("RegionId")
    if region_array is None or region_array.GetNumberOfTuples() != len(points):
        raise RuntimeError("Could not map HRA surface connected components to source vertices")
    region_ids = vtk_to_numpy(region_array)
    return {int(region): points[region_ids == region] for region in np.unique(region_ids)}


def make_path_builder(meshes: dict[str, tuple[np.ndarray, np.ndarray]]):
    surfaces = {name: polydata(*meshes[name]) for name in REQUIRED_MESHES}
    components = {
        name: connected_components(surfaces[name], meshes[name][0])
        for name in REQUIRED_MESHES
    }
    normals = {
        name: point_normals(surfaces[name])
        for name in REQUIRED_MESHES
        if name not in CHAMBER_AND_VALVE_MESHES
    }
    contact_cache: dict[tuple[str, int, str, int], tuple[np.ndarray, np.ndarray, float]] = {}

    def component_contact(left_name: str, left_id: int, right_name: str, right_id: int):
        key = (left_name, left_id, right_name, right_id)
        if key not in contact_cache:
            left = components[left_name][left_id]
            right = components[right_name][right_id]
            p, q = contact_pair(left, right)
            contact_cache[key] = (p, q, float(np.linalg.norm(p - q)))
        return contact_cache[key]

    def build(chain: list[str], start_mode: str = "far", end_mode: str = "far") -> tuple[np.ndarray, float, float]:
        region_options = [list(components[name]) for name in chain]
        costs = [0.0] * len(region_options[0])
        parent_steps: list[list[int]] = []
        for index in range(len(chain) - 1):
            left_name, right_name = chain[index], chain[index + 1]
            next_costs = [float("inf")] * len(region_options[index + 1])
            parents = [-1] * len(region_options[index + 1])
            for right_index, right_region in enumerate(region_options[index + 1]):
                for left_index, left_region in enumerate(region_options[index]):
                    _, _, gap = component_contact(left_name, left_region, right_name, right_region)
                    candidate = costs[left_index] + gap
                    if candidate < next_costs[right_index]:
                        next_costs[right_index] = candidate
                        parents[right_index] = left_index
            costs = next_costs
            parent_steps.append(parents)

        selected = [0] * len(chain)
        selected[-1] = int(np.argmin(costs))
        for index in range(len(chain) - 2, -1, -1):
            selected[index] = parent_steps[index][selected[index + 1]]
        region_ids = [region_options[index][selected[index]] for index in range(len(chain))]
        edge_contacts = [
            component_contact(chain[index], region_ids[index], chain[index + 1], region_ids[index + 1])
            for index in range(len(chain) - 1)
        ]
        max_edge_gap = max((contact[2] for contact in edge_contacts), default=0.0)
        if max_edge_gap > 0.0035:
            raise RuntimeError(
                f"The source meshes for {chain[0]} → {chain[-1]} are not continuously connected "
                f"(largest adjacent gap {max_edge_gap * 1000:.2f} mm)"
            )
        chunks: list[dict] = []
        for index, name in enumerate(chain):
            mesh_points = meshes[name][0]
            region_points = components[name][region_ids[index]]
            entry = edge_contacts[index - 1][1] if index > 0 else None
            exit = edge_contacts[index][0] if index < len(chain) - 1 else None
            if index == 0 and start_mode == "far" and exit is not None:
                origin = region_points[np.argmax(np.linalg.norm(region_points - exit, axis=1))]
            elif index == len(chain) - 1 and end_mode == "far" and entry is not None:
                origin = region_points[np.argmax(np.linalg.norm(region_points - entry, axis=1))]
            elif entry is None:
                origin = exit if exit is not None else region_points.mean(axis=0)
            elif exit is None:
                origin = entry
            else:
                origin = None

            if name in CHAMBER_AND_VALVE_MESHES:
                center = region_points.mean(axis=0)
                anchors = [point for point in (entry, center, exit) if point is not None]
                path = np.asarray(anchors, dtype=np.float64)
                if len(path) == 1:
                    path = np.vstack([path, path])
            else:
                start_point = origin if index == 0 and start_mode == "far" else (exit if index == 0 else entry)
                end_point = origin if index == len(chain) - 1 and end_mode == "far" else (entry if index == len(chain) - 1 else exit)
                if start_point is None:
                    start_point = end_point
                if end_point is None:
                    end_point = start_point
                if start_point is None or end_point is None:
                    raise RuntimeError(f"Could not place route endpoints on {name}")
                if np.linalg.norm(np.asarray(start_point) - np.asarray(end_point)) < 1e-10:
                    raw_path = np.vstack([start_point, end_point])
                else:
                    try:
                        raw_path = geodesic(surfaces[name], mesh_points, start_point, end_point)
                    except RuntimeError as error:
                        raise RuntimeError(f"Route segment {name}: {error}") from error
                path = np.asarray(outward_surface_path(raw_path, mesh_points, normals[name]), dtype=np.float64)
            chunks.append({"meshName": name, "points": path})

        full_path = bridge_and_merge(chunks)
        total_gap = sum(contact[2] for contact in edge_contacts)
        return full_path, total_gap, max_edge_gap

    return build


PHASE_DEFINITIONS = [
    {
        "phaseId": "systemic-venous-return",
        "mode": "whole",
        "step": 1,
        "title": "体静脉回流 · 上下腔静脉入右心房",
        "summary": "来自全身的低氧血分别经上腔静脉和下腔静脉回到右心房；下腔静脉在参考网格中分为两个连续命名段。",
        "oxygenation": "低氧血 · 蓝色示意",
        "color": "#4b9dff",
        "boundary": "这一步只画两条体静脉进入右心房的路线。上、下腔静脉血液进入右心后混合，不与后续左右肺动脉建立固定配对。",
        "routes": [
            {"routeId": "ivc-to-right-atrium", "label": "下腔静脉 → 右心房", "meshes": [IVC_B, IVC_A, RA], "startMode": "far", "endMode": "near"},
            {"routeId": "svc-to-right-atrium", "label": "上腔静脉 → 右心房", "meshes": [SVC, RA], "startMode": "far", "endMode": "near"},
        ],
    },
    {
        "phaseId": "right-heart-pulmonary-outflow",
        "mode": "whole",
        "step": 2,
        "title": "右心流出 · 肺动脉分流",
        "summary": "右心房内的血液经三尖瓣进入右心室；右心室收缩时，血液通过肺动脉瓣进入肺动脉干，再分向左右肺动脉。",
        "oxygenation": "低氧血 · 蓝色示意",
        "color": "#4b9dff",
        "boundary": "左右两条路线均从右心侧开始，并在肺动脉干处分向左右肺动脉；不表示任何一条腔静脉与某一侧肺动脉存在固定对应。",
        "routes": [
            {"routeId": "right-ventricle-to-left-pulmonary-artery", "label": "右心房 → 三尖瓣 → 右心室 → 肺动脉瓣 → 肺动脉干 → 左肺动脉", "meshes": [RA, TV, RV, PULMONARY_VALVE, PULMONARY_TRUNK, PA_L], "startMode": "near", "endMode": "far"},
            {"routeId": "right-ventricle-to-right-pulmonary-artery", "label": "右心房 → 三尖瓣 → 右心室 → 肺动脉瓣 → 肺动脉干 → 右肺动脉", "meshes": [RA, TV, RV, PULMONARY_VALVE, PULMONARY_TRUNK, PA_R], "startMode": "near", "endMode": "far"},
        ],
    },
    {
        "phaseId": "pulmonary-gas-exchange",
        "mode": "whole",
        "step": 3,
        "title": "肺循环 · 气体交换",
        "summary": "肺动脉把低氧血带到肺部毛细血管；血液在肺泡周围摄取氧、释放二氧化碳，随后由肺静脉回到左心房。",
        "oxygenation": "模型外环节",
        "color": "#8e9fff",
        "boundary": "肺组织与肺毛细血管不在当前心脏 GLB 中，因此只作文字说明，不以直线把肺动脉和肺静脉相连。",
        "routes": [],
    },
    {
        "phaseId": "pulmonary-venous-return",
        "mode": "whole",
        "step": 4,
        "title": "肺静脉回流 · 四支进入左心房",
        "summary": "肺部氧合后的血液经肺静脉回到左心房。参考 HRA 网格显示常见的四支肺静脉，分别展示其进入左心房的路线。",
        "oxygenation": "氧合血 · 红色示意",
        "color": "#ff716b",
        "boundary": "四支是常见参考形态，个体的肺静脉数目、共干和开口形式可有变异。四条入口都汇入左心房，不与左心室流出路线一对一配对。",
        "routes": [
            {"routeId": "left-superior-pv-to-la", "label": "左上肺静脉 → 左心房", "meshes": [PV_LS, LA], "startMode": "far", "endMode": "near"},
            {"routeId": "left-inferior-pv-to-la", "label": "左下肺静脉 → 左心房", "meshes": [PV_LI, LA], "startMode": "far", "endMode": "near"},
            {"routeId": "right-superior-pv-to-la", "label": "右上肺静脉 → 左心房", "meshes": [PV_RS, LA], "startMode": "far", "endMode": "near"},
            {"routeId": "right-inferior-pv-to-la", "label": "右下肺静脉 → 左心房", "meshes": [PV_RI, LA], "startMode": "far", "endMode": "near"},
        ],
    },
    {
        "phaseId": "left-heart-aortic-output",
        "mode": "whole",
        "step": 5,
        "title": "左心流出 · 主动脉瓣入主动脉",
        "summary": "左心房内的氧合血经二尖瓣进入左心室；左心室收缩时，血液通过主动脉瓣进入升主动脉。",
        "oxygenation": "氧合血 · 红色示意",
        "color": "#ff716b",
        "boundary": "该路线从左心房开始，表示汇入左心房后的共同左心流出方向，不指定某一支肺静脉所对应的血流束。",
        "routes": [
            {"routeId": "left-atrium-through-left-heart-to-aorta", "label": "左心房 → 二尖瓣 → 左心室 → 主动脉瓣 → 升主动脉", "meshes": [LA, MITRAL, LV, AORTIC_VALVE, AORTA], "startMode": "near", "endMode": "near"},
        ],
    },
    {
        "phaseId": "systemic-aortic-output",
        "mode": "whole",
        "step": 6,
        "title": "主动脉输出 · 体循环",
        "summary": "主动脉弓分出头臂动脉、左颈总动脉和左锁骨下动脉；降主动脉继续向躯干及下肢供血。",
        "oxygenation": "氧合血 · 红色示意",
        "color": "#ff716b",
        "boundary": "模型只覆盖主动脉及部分近端分支；全身组织毛细血管和外周静脉不在此模型内，之后血液经体静脉回到上、下腔静脉。",
        "routes": [
            {"routeId": "aorta-to-brachiocephalic", "label": "升主动脉 → 主动脉弓 → 头臂动脉", "meshes": [AORTA, ARCH, BRA_A, BRA_B], "startMode": "near", "endMode": "far"},
            {"routeId": "aorta-to-left-common-carotid", "label": "升主动脉 → 主动脉弓 → 左颈总动脉", "meshes": [AORTA, ARCH, LCCA_A, LCCA_B], "startMode": "near", "endMode": "far"},
            {"routeId": "aorta-to-left-subclavian", "label": "升主动脉 → 主动脉弓 → 左锁骨下动脉", "meshes": [AORTA, ARCH, LSA_A, LSA_B], "startMode": "near", "endMode": "far"},
            {"routeId": "aorta-to-descending-aorta", "label": "升主动脉 → 主动脉弓 → 降主动脉", "meshes": [AORTA, ARCH, DA_A, DA_B], "startMode": "near", "endMode": "far"},
        ],
    },
    {
        "phaseId": "systemic-microcirculation-return",
        "mode": "whole",
        "step": 7,
        "title": "体循环 · 组织交换与静脉回流",
        "summary": "主动脉分支将血液送往全身组织；血液在组织毛细血管交换氧和营养后，经外周静脉回到上、下腔静脉，再进入右心房，完成体循环。",
        "oxygenation": "模型外环节",
        "color": "#8e9fff",
        "boundary": "全身器官、组织毛细血管、外周静脉不在当前心脏 GLB 中，本阶段只说明循环关系，不绘制虚构的躯体血管路径。",
        "routes": [],
    },
    {
        "phaseId": "coronary-arterial-supply",
        "mode": "coronary",
        "step": 1,
        "title": "冠状动脉供血",
        "summary": "左右冠状动脉从主动脉根部起始；动画展示当前网格中可连续追踪的左冠主干、左前降支与对角支，以及右冠和右缘支。",
        "oxygenation": "冠脉动脉 · 红色示意",
        "color": "#ff716b",
        "boundary": "冠脉分支及优势型存在个体差异。左心室心肌在收缩期受压，冠脉灌注呈心动周期变化；右心灌注模式有所不同，本动画不表示这些相位差异。参考资料所述回旋支与后室间支未能在当前网格中组成可验证的连续路线：模型没有显式回旋支网格，左缘支网格距左冠主干约 28.3 毫米；右冠脉到后室间支约有 52.1 毫米网格断档，因此均不画成连续血流路径。",
        "routes": [
            {"routeId": "left-coronary-to-lad-diagonal-a", "label": "升主动脉 → 左冠状动脉 → 左前降支 → 对角支 A", "meshes": [AORTA, LEFT_MAIN, LAD, LAD_DIAGONAL_A], "startMode": "near", "endMode": "far"},
            {"routeId": "left-coronary-to-lad-diagonal-b", "label": "升主动脉 → 左冠状动脉 → 左前降支 → 对角支 B", "meshes": [AORTA, LEFT_MAIN, LAD, LAD_DIAGONAL_B], "startMode": "near", "endMode": "far"},
            {"routeId": "right-coronary-to-marginal", "label": "升主动脉 → 右冠状动脉 → 右缘支", "meshes": [AORTA, RCA, RCA_MARGINAL], "startMode": "near", "endMode": "far"},
        ],
    },
    {
        "phaseId": "myocardial-microcirculation",
        "mode": "coronary",
        "step": 2,
        "title": "心肌微循环 · 物质交换",
        "summary": "冠脉小动脉和毛细血管把氧与营养物质送入心肌，心肌细胞利用后，低氧血进入心脏静脉系统。",
        "oxygenation": "模型外环节",
        "color": "#a88cff",
        "boundary": "当前 GLB 不含冠脉毛细血管或组织灌注网格。这里不把冠状动脉与冠状静脉直接连接；真实交换经过心肌微循环。",
        "routes": [],
    },
    {
        "phaseId": "coronary-venous-return",
        "mode": "coronary",
        "step": 3,
        "title": "冠状静脉回流",
        "summary": "多数较大的心脏静脉汇入冠状静脉窦并开口于右心房；心前静脉可直接回流右心房。",
        "oxygenation": "低氧血 · 蓝色示意",
        "color": "#4b9dff",
        "boundary": "冠状静脉解剖存在变异；较小的心静脉也可直接开口于心腔，但当前 HRA 网格未显示这些微小静脉。图中只呈现当前网格所标出的静脉结构和连接。",
        "routes": [
            {"routeId": "great-cardiac-vein-to-ra", "label": "心大静脉 → 冠状静脉窦 → 右心房", "meshes": [GCV, CORONARY_SINUS, RA], "startMode": "far", "endMode": "near"},
            {"routeId": "middle-cardiac-vein-to-ra", "label": "心中静脉 → 冠状静脉窦 → 右心房", "meshes": [MCV, CORONARY_SINUS, RA], "startMode": "far", "endMode": "near"},
            {"routeId": "small-cardiac-vein-to-ra", "label": "心小静脉 → 冠状静脉窦 → 右心房", "meshes": [SCV, CORONARY_SINUS, RA], "startMode": "far", "endMode": "near"},
            {"routeId": "posterior-lv-vein-to-ra", "label": "左心室后静脉 → 冠状静脉窦 → 右心房", "meshes": [POSTERIOR_LV_VEIN, CORONARY_SINUS, RA], "startMode": "far", "endMode": "near"},
            {"routeId": "oblique-vein-to-ra", "label": "左心房斜静脉 → 冠状静脉窦 → 右心房", "meshes": [OBLIQUE_VEIN, CORONARY_SINUS, RA], "startMode": "far", "endMode": "near"},
            {"routeId": "anterior-cardiac-vein-to-ra", "label": "心前静脉 → 右心房", "meshes": [ANTERIOR_CARDIAC_VEIN, RA], "startMode": "far", "endMode": "near"},
        ],
    },
]


def main() -> None:
    document, binary = read_glb(MODEL)
    meshes = load_named_meshes(document, binary)
    missing = [name for name in REQUIRED_MESHES if name not in meshes]
    if missing:
        raise RuntimeError(f"Required HRA vessel meshes are missing: {missing}")

    build_path = make_path_builder(meshes)
    phases = []
    all_route_meshes: set[str] = set()
    max_gap = 0.0
    for phase in PHASE_DEFINITIONS:
        routes = []
        for definition in phase["routes"]:
            full_path, gap_sum, max_edge_gap = build_path(
                definition["meshes"],
                definition.get("startMode", "far"),
                definition.get("endMode", "far"),
            )
            route_meshes = definition["meshes"]
            all_route_meshes.update(route_meshes)
            max_gap = max(max_gap, gap_sum)
            routes.append(
                {
                    "routeId": definition["routeId"],
                    "label": definition["label"],
                    "meshNames": route_meshes,
                    "waypoints": [MESH_LABELS[name] for name in route_meshes[1:-1]],
                    "points": resample(full_path, 280),
                    "pathLengthModelUnits": round(float(np.linalg.norm(np.diff(full_path, axis=0), axis=1).sum()), 7),
                    "measuredMeshGapSumMm": round(gap_sum * 1000, 3),
                    "maxAdjacentMeshGapMm": round(max_edge_gap * 1000, 3),
                }
            )
        phases.append({**{key: value for key, value in phase.items() if key != "routes"}, "routes": routes})

    source_hash = sha256_bytes(MODEL.read_bytes())
    route_document = {
        "schemaVersion": "2.0.0",
        "sourceAssetId": "asset.heart.reference",
        "sourceAssetSha256": source_hash,
        "method": "named HRA vessel surface geodesics; chamber and valve passages use centroid chords; adjacent source meshes joined at measured nearest mesh contacts",
        "flowModel": "educational geometry-registered path animation; no lumen CFD, measured velocity field, cardiac phase, or patient-specific flow",
        "animationDurationSeconds": 5,
        "phaseCount": len(phases),
        "routeCount": sum(len(phase["routes"]) for phase in phases),
        "phases": phases,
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
            "file": "/assets/hra-heart-flow-routes.json",
            "sha256": sha256_bytes(encoded),
            "byteLength": len(encoded),
            "phaseCount": len(phases),
            "count": route_document["routeCount"],
            "animationDurationSeconds": route_document["animationDurationSeconds"],
            "phases": [
                {key: value for key, value in phase.items() if key != "routes"}
                | {"routes": [{key: route[key] for key in ("routeId", "label", "meshNames", "waypoints")} for route in phase["routes"]]}
                for phase in phases
            ],
            "meshNames": REQUIRED_MESHES,
            "flowModel": route_document["flowModel"],
            "method": route_document["method"],
            "references": SOURCE_REFERENCES,
        },
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "result": "PASS",
                "sourceAssetSha256": source_hash,
                "phaseCount": len(phases),
                "routeCount": route_document["routeCount"],
                "routes": [
                    {"phaseId": phase["phaseId"], "routeId": route["routeId"], "points": len(route["points"]), "meshNames": route["meshNames"], "measuredMeshGapSumMm": route["measuredMeshGapSumMm"], "maxAdjacentMeshGapMm": route["maxAdjacentMeshGapMm"]}
                    for phase in phases for route in phase["routes"]
                ],
                "maximumMeasuredMeshGapSumMm": round(max_gap * 1000, 3),
                "uniquePathMeshCount": len(all_route_meshes),
                "routeAssetSha256": manifest["routes"]["sha256"],
                "routeAssetBytes": len(encoded),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
