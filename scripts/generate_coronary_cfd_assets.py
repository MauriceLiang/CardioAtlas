#!/usr/bin/env python3
"""Derive a browser-sized 3D CFD exhibit from the VMR 0140_H_CORO_KD VTU.

The original VMR result is a time-resolved unstructured volume mesh. This
script exports its boundary as a GLB and integrates inlet-seeded particle
pathlines through the supplied velocity snapshots. It does not synthesize a
stenosis, recalculate the CFD solution, or alter the source geometry.

Requires Python 3, numpy, and VTK with XML, FiltersFlowPaths and CommonDataModel
modules enabled. See docs/delivery/course-demo/CORONARY_CFD_SOURCE.md.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import sys
from pathlib import Path

import numpy as np
import vtk
from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray, vtk_to_numpy


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = Path("/private/tmp/KDR13_FSI.vtu")
DEFAULT_SURFACE = ROOT / "frontend/public/assets/coronary-cfd-domain.glb"
DEFAULT_FLOW = ROOT / "frontend/public/assets/coronary-cfd-pathlines.json"
DEFAULT_MANIFEST = ROOT / "data/assets/coronary_cfd_asset_manifest.json"
SOURCE_CASE = "0140_H_CORO_KD"
SOURCE_RESULT = "0140_H_CORO_KD_3D_FSI_VTU.zip / KDR13_FSI.vtu"
SOURCE_URL = "https://www.vascularmodel.com/vmr-pdfs/0140_H_CORO_KD.pdf"
SOURCE_RESULTS_URL = "https://www.vascularmodel.com/dataset.html"
SOURCE_LICENSE_URL = "https://www.vascularmodel.com/FAQs.html"
SOLVER_TIME_STEP_SECONDS = 0.00060302
OUTPUTS_PER_SNAPSHOT = 50
SNAPSHOT_IDS = list(range(5000, 6000, 50))
PATH_STEP_DIVISIONS = 10
INLET_NORMAL_VELOCITY_THRESHOLD = -5.0
BOUNDARY_INSET = 0.003


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def build_boundary_surface(grid: vtk.vtkUnstructuredGrid) -> tuple[vtk.vtkPolyData, np.ndarray, np.ndarray, np.ndarray]:
    exterior = vtk.vtkDataSetSurfaceFilter()
    exterior.SetInputData(grid)
    triangles = vtk.vtkTriangleFilter()
    triangles.SetInputConnection(exterior.GetOutputPort())
    normals = vtk.vtkPolyDataNormals()
    normals.SetInputConnection(triangles.GetOutputPort())
    normals.ConsistencyOn()
    normals.AutoOrientNormalsOn()
    normals.ComputeCellNormalsOn()
    normals.ComputePointNormalsOn()
    normals.SplittingOff()
    normals.Update()
    surface = normals.GetOutput()

    point_array = vtk_to_numpy(surface.GetPoints().GetData()).astype(np.float32, copy=True)
    faces = vtk_to_numpy(surface.GetPolys().GetConnectivityArray()).reshape(-1, 3).astype(np.uint32, copy=True)
    point_normals = vtk_to_numpy(surface.GetPointData().GetNormals()).astype(np.float32, copy=True)
    cell_normals = vtk_to_numpy(surface.GetCellData().GetNormals()).astype(np.float32, copy=True)
    return surface, point_array, faces, (point_normals, cell_normals)


def sample_boundary_velocity(
    grid: vtk.vtkUnstructuredGrid,
    points: np.ndarray,
    faces: np.ndarray,
    cell_normals: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    centers = points[faces].mean(axis=1)
    vtk_points = vtk.vtkPoints()
    vtk_points.SetData(numpy_to_vtk(centers.astype(np.float64), deep=True))
    vertices = vtk.vtkCellArray()
    offsets = numpy_to_vtkIdTypeArray(np.arange(len(centers) + 1, dtype=np.int64), deep=True)
    connectivity = numpy_to_vtkIdTypeArray(np.arange(len(centers), dtype=np.int64), deep=True)
    vertices.SetData(offsets, connectivity)
    probes = vtk.vtkPolyData()
    probes.SetPoints(vtk_points)
    probes.SetVerts(vertices)

    probe = vtk.vtkProbeFilter()
    probe.SetInputData(probes)
    probe.SetSourceData(grid)
    probe.Update()
    result = probe.GetOutput()
    velocity = vtk_to_numpy(result.GetPointData().GetArray("velocity_05250"))
    valid = vtk_to_numpy(result.GetPointData().GetArray("vtkValidPointMask")).astype(bool)
    normal_velocity = np.einsum("ij,ij->i", velocity, cell_normals)
    return valid, normal_velocity


def find_inlet_faces(
    grid: vtk.vtkUnstructuredGrid,
    points: np.ndarray,
    faces: np.ndarray,
    cell_normals: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, float]:
    valid, normal_velocity = sample_boundary_velocity(grid, points, faces, cell_normals)
    candidates = np.flatnonzero(valid & (normal_velocity < INLET_NORMAL_VELOCITY_THRESHOLD))
    if not len(candidates):
        raise RuntimeError("No inlet boundary found from the sign of velocity_05250 · outward normal")

    # Negative normal velocity is flow entering the computational volume.
    # Restrict to the largest connected patch to exclude isolated backflow.
    candidate_faces = faces[candidates]
    faces_by_point: dict[int, list[int]] = {}
    for face_index, triangle in enumerate(candidate_faces):
        for point_id in triangle:
            faces_by_point.setdefault(int(point_id), []).append(face_index)
    adjacency = [set() for _ in range(len(candidate_faces))]
    for attached_faces in faces_by_point.values():
        for face_index in attached_faces:
            adjacency[face_index].update(attached_faces)

    seen: set[int] = set()
    largest: list[int] = []
    for start in range(len(adjacency)):
        if start in seen:
            continue
        stack = [start]
        seen.add(start)
        component: list[int] = []
        while stack:
            current = stack.pop()
            component.append(current)
            for neighbor in adjacency[current]:
                if neighbor not in seen:
                    seen.add(neighbor)
                    stack.append(neighbor)
        if len(component) > len(largest):
            largest = component

    selected = candidates[np.asarray(largest, dtype=np.int64)]
    inlet_faces = faces[selected]
    vertices = points[inlet_faces]
    areas = np.linalg.norm(np.cross(vertices[:, 1] - vertices[:, 0], vertices[:, 2] - vertices[:, 0]), axis=1) / 2
    return inlet_faces, areas, float(areas.sum())


def make_seeds(
    points: np.ndarray,
    faces: np.ndarray,
    areas: np.ndarray,
    count: int,
    seed: int,
) -> tuple[np.ndarray, dict[str, object]]:
    rng = np.random.default_rng(seed)
    chosen = rng.choice(len(faces), size=count, replace=True, p=areas / areas.sum())
    triangles = points[faces[chosen]]
    u = np.sqrt(rng.random(count))
    v = rng.random(count)
    seeds = (1 - u)[:, None] * triangles[:, 0] + (u * (1 - v))[:, None] * triangles[:, 1] + (u * v)[:, None] * triangles[:, 2]
    normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    norms = np.linalg.norm(normals, axis=1, keepdims=True)
    normals /= np.maximum(norms, 1e-12)
    # The surface normals point outward, so seed a small distance into the
    # fluid volume instead of exactly on the boundary face.
    seeds -= normals * BOUNDARY_INSET
    return seeds, {"seed": seed, "seedCount": count}


def build_pathlines(
    grid: vtk.vtkUnstructuredGrid,
    seeds: np.ndarray,
    period_seconds: float,
    timestep_seconds: float,
) -> tuple[list[dict[str, object]], float]:
    snapshots: list[np.ndarray] = []
    for output_id in SNAPSHOT_IDS:
        array = grid.GetPointData().GetArray(f"velocity_{output_id:05d}")
        if array is None or array.GetNumberOfComponents() != 3:
            raise RuntimeError(f"Missing three-component velocity_{output_id:05d} field")
        snapshots.append(vtk_to_numpy(array).astype(np.float32, copy=False))
    velocities = np.stack(snapshots, axis=0)
    snapshot_spacing = timestep_seconds * OUTPUTS_PER_SNAPSHOT
    integration_step = snapshot_spacing / PATH_STEP_DIVISIONS

    locator = vtk.vtkStaticCellLocator()
    locator.SetDataSet(grid)
    locator.BuildLocator()
    generic_cell = vtk.vtkGenericCell()
    sub_id = vtk.reference(0)
    pcoords = [0.0, 0.0, 0.0]
    weights = [0.0] * 4

    def velocity_at(position: np.ndarray, time_seconds: float) -> np.ndarray | None:
        cell_id = locator.FindCell(position.tolist(), 0.0, generic_cell, sub_id, pcoords, weights)
        if cell_id < 0:
            return None
        point_ids = generic_cell.GetPointIds()
        ids = [point_ids.GetId(index) for index in range(point_ids.GetNumberOfIds())]
        if len(ids) != 4:
            raise RuntimeError("The CFD solution is expected to use linear tetrahedra")
        phase = (time_seconds % period_seconds) / snapshot_spacing
        first = int(phase) % len(velocities)
        alpha = phase - math.floor(phase)
        second = (first + 1) % len(velocities)
        local_weights = np.asarray(weights[:4], dtype=np.float64)
        first_velocity = local_weights @ velocities[first, ids]
        second_velocity = local_weights @ velocities[second, ids]
        return (1 - alpha) * first_velocity + alpha * second_velocity

    trajectories: list[dict[str, object]] = []
    max_steps = int(math.ceil(period_seconds / integration_step))
    for seed_index, seed_point in enumerate(seeds):
        emission_phase = seed_index * period_seconds / len(seeds)
        position = seed_point.astype(np.float64, copy=True)
        points_out = [position.copy()]
        elapsed = 0.0
        for _ in range(max_steps):
            k1 = velocity_at(position, emission_phase + elapsed)
            if k1 is None:
                break
            k2 = velocity_at(position + 0.5 * integration_step * k1, emission_phase + elapsed + 0.5 * integration_step)
            if k2 is None:
                break
            next_position = position + integration_step * k2
            if velocity_at(next_position, emission_phase + elapsed + integration_step) is None:
                break
            position = next_position
            elapsed += integration_step
            points_out.append(position.copy())

        if elapsed < integration_step * 5:
            continue
        trajectories.append({
            "emissionPhaseSeconds": round(emission_phase, 6),
            "durationSeconds": round(elapsed, 6),
            "points": np.round(np.asarray(points_out, dtype=np.float32), 6).tolist(),
        })

    if len(trajectories) < max(10, int(len(seeds) * 0.4)):
        raise RuntimeError(f"Only {len(trajectories)} of {len(seeds)} inlet seeds formed pathlines")
    return trajectories, integration_step


def pack_glb(points: np.ndarray, normals: np.ndarray, faces: np.ndarray, output: Path) -> None:
    binary = bytearray()
    buffer_views: list[dict[str, object]] = []
    accessors: list[dict[str, object]] = []

    def append_blob(data: bytes, target: int) -> tuple[int, int]:
        while len(binary) % 4:
            binary.append(0)
        offset = len(binary)
        binary.extend(data)
        view_index = len(buffer_views)
        buffer_views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(data), "target": target})
        return view_index, offset

    positions = points.astype("<f4", copy=False)
    vertex_normals = normals.astype("<f4", copy=False)
    indices = faces.astype("<u4", copy=False).ravel()
    position_view, _ = append_blob(positions.tobytes(), 34962)
    accessors.append({
        "bufferView": position_view,
        "componentType": 5126,
        "count": int(len(positions)),
        "type": "VEC3",
        "min": np.min(positions, axis=0).astype(float).tolist(),
        "max": np.max(positions, axis=0).astype(float).tolist(),
    })
    normal_view, _ = append_blob(vertex_normals.tobytes(), 34962)
    accessors.append({"bufferView": normal_view, "componentType": 5126, "count": int(len(vertex_normals)), "type": "VEC3"})
    index_view, _ = append_blob(indices.tobytes(), 34963)
    accessors.append({"bufferView": index_view, "componentType": 5125, "count": int(len(indices)), "type": "SCALAR", "min": [int(indices.min())], "max": [int(indices.max())]})

    document = {
        "asset": {"version": "2.0", "generator": "CardioAtlas VMR CFD asset generator"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"name": "VMR-0140-H-CORO-KD-CFD-Domain", "mesh": 0}],
        "meshes": [{"name": "CFD fluid-domain boundary", "primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1}, "indices": 2, "material": 0, "mode": 4}]}],
        "materials": [{"name": "CFD domain boundary", "pbrMetallicRoughness": {"baseColorFactor": [0.58, 0.73, 0.83, 0.22], "metallicFactor": 0.0, "roughnessFactor": 0.32}, "alphaMode": "BLEND", "doubleSided": True}],
        "buffers": [{"byteLength": len(binary)}],
        "bufferViews": buffer_views,
        "accessors": accessors,
    }
    json_chunk = json.dumps(document, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    while len(json_chunk) % 4:
        json_chunk += b" "
    while len(binary) % 4:
        binary.append(0)
    total_length = 12 + 8 + len(json_chunk) + 8 + len(binary)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("wb") as stream:
        stream.write(struct.pack("<4sII", b"glTF", 2, total_length))
        stream.write(struct.pack("<I4s", len(json_chunk), b"JSON"))
        stream.write(json_chunk)
        stream.write(struct.pack("<I4s", len(binary), b"BIN\x00"))
        stream.write(binary)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="Extracted KDR13_FSI.vtu")
    parser.add_argument("--surface", type=Path, default=DEFAULT_SURFACE)
    parser.add_argument("--flow", type=Path, default=DEFAULT_FLOW)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--seeds", type=int, default=72, help="Deterministic inlet seed count")
    args = parser.parse_args()
    if args.seeds < 20:
        parser.error("--seeds must be at least 20")
    if not args.input.is_file():
        parser.error(f"Input VTU not found: {args.input}")

    reader = vtk.vtkXMLUnstructuredGridReader()
    reader.SetFileName(str(args.input))
    reader.Update()
    grid = reader.GetOutput()
    if grid.GetNumberOfPoints() != 106315 or grid.GetNumberOfCells() != 583400:
        raise RuntimeError(f"Unexpected source grid size: {grid.GetNumberOfPoints()} points, {grid.GetNumberOfCells()} cells")

    surface, points, faces, (point_normals, cell_normals) = build_boundary_surface(grid)
    inlet_faces, inlet_areas, inlet_area = find_inlet_faces(grid, points, faces, cell_normals)
    seeds, seed_metadata = make_seeds(points, inlet_faces, inlet_areas, args.seeds, seed=140)
    period_seconds = SOLVER_TIME_STEP_SECONDS * OUTPUTS_PER_SNAPSHOT * len(SNAPSHOT_IDS)
    trajectories, integration_step = build_pathlines(grid, seeds, period_seconds, SOLVER_TIME_STEP_SECONDS)

    pack_glb(points, point_normals, faces, args.surface)
    flow_document = {
        "schemaVersion": "1.0.0",
        "sourceCase": SOURCE_CASE,
        "sourceResult": SOURCE_RESULT,
        "sourceDataSha256": sha256_file(args.input),
        "coordinates": "source model coordinates",
        "solverTimeStepSeconds": SOLVER_TIME_STEP_SECONDS,
        "snapshotStrideSolverSteps": OUTPUTS_PER_SNAPSHOT,
        "snapshotSpacingSeconds": SOLVER_TIME_STEP_SECONDS * OUTPUTS_PER_SNAPSHOT,
        "cycleDurationSeconds": period_seconds,
        "integration": "unsteady velocity interpolation with midpoint Runge-Kutta (RK2)",
        "integrationStepSeconds": integration_step,
        "velocityArrays": [f"velocity_{output_id:05d}" for output_id in SNAPSHOT_IDS],
        "trajectoryCount": len(trajectories),
        "seedPatchTriangleCount": len(inlet_faces),
        "seedPatchAreaSourceUnitsSquared": inlet_area,
        "seedMetadata": seed_metadata,
        "trajectories": trajectories,
    }
    args.flow.parent.mkdir(parents=True, exist_ok=True)
    args.flow.write_text(json.dumps(flow_document, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")

    manifest = {
        "schemaVersion": "1.0.0",
        "caseId": SOURCE_CASE,
        "modelScope": "aortic root and coronary artery fluid domain; not a complete heart model",
        "displayGeometry": "source VTU reference coordinates held fixed; FSI wall displacement is not animated",
        "solver": "time-resolved fluid-structure interaction (FSI)",
        "source": {
            "repository": "Vascular Model Repository (VMR)",
            "caseUrl": SOURCE_URL,
            "simulationResultsUrl": SOURCE_RESULTS_URL,
            "licenseUrl": SOURCE_LICENSE_URL,
            "license": "VMR research and development permission with required copyright and README-COPYRIGHT notice",
            "copyright": "Copyright (c) Stanford University, the Regents of the University of California, Open Source Medical Software Corporation, and other parties.",
            "acknowledgement": "Data used herein was provided in whole or in part with Federal funds from the National Library of Medicine under Grant No. R01LM013120, and the National Heart, Lung, and Blood Institute, National Institutes of Health, Department of Health and Human Services, under Contract No. HHSN268201100035C; and/or Wilson et al., J. Med. Devices 7(4), 040923 (2013), doi:10.1115/1.4025983.",
            "sourceDataFile": SOURCE_RESULT,
            "sourceDataSha256": flow_document["sourceDataSha256"],
            "sourcePoints": grid.GetNumberOfPoints(),
            "sourceTetrahedra": grid.GetNumberOfCells(),
        },
        "simulation": {
            "solver": "PHASTA 1.5",
            "kind": "time-resolved FSI volume result",
            "playbackWindowAssumption": "20 snapshots are replayed cyclically; velocity is linearly interpolated from the final snapshot to the first",
            "velocityArrayPattern": "velocity_XXXXX",
            "velocitySnapshots": len(SNAPSHOT_IDS),
            "firstOutputStep": SNAPSHOT_IDS[0],
            "lastOutputStep": SNAPSHOT_IDS[-1],
            "solverTimeStepSeconds": SOLVER_TIME_STEP_SECONDS,
            "outputStrideSolverSteps": OUTPUTS_PER_SNAPSHOT,
            "snapshotSpacingSeconds": period_seconds / len(SNAPSHOT_IDS),
            "cycleDurationSeconds": period_seconds,
        },
        "boundarySurface": {
            "file": "/assets/coronary-cfd-domain.glb",
            "sha256": sha256_file(args.surface),
            "byteLength": args.surface.stat().st_size,
            "vertices": int(len(points)),
            "triangles": int(len(faces)),
            "bounds": np.column_stack((np.min(points, axis=0), np.max(points, axis=0))).astype(float).tolist(),
        },
        "pathlines": {
            "file": "/assets/coronary-cfd-pathlines.json",
            "sha256": sha256_file(args.flow),
            "byteLength": args.flow.stat().st_size,
            "integrator": flow_document["integration"],
            "integrationStepSeconds": integration_step,
            "trajectoryCount": len(trajectories),
            "seedPatchTriangleCount": len(inlet_faces),
            "seedPatchAreaSourceUnitsSquared": inlet_area,
        },
    }
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    args.manifest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({
        "sourceSha256": flow_document["sourceDataSha256"],
        "surface": str(args.surface),
        "surfaceBytes": args.surface.stat().st_size,
        "surfaceTriangles": len(faces),
        "inletArea": inlet_area,
        "pathlines": len(trajectories),
        "flowBytes": args.flow.stat().st_size,
        "cycleDurationSeconds": period_seconds,
        "integrationStepSeconds": integration_step,
        "manifest": str(args.manifest),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
