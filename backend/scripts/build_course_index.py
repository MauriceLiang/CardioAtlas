from __future__ import annotations

import json
import os

from app.course_manifest import load_course_manifest
from app.graph import PROJECT_ROOT
from app.retrieval import RetrievalService


def main() -> int:
    if os.getenv("CARDIOATLAS_DEMO_MODE", "false").lower() != "true":
        raise SystemExit("课程 FTS5 索引只允许在 CARDIOATLAS_DEMO_MODE=true 下构建")
    manifest = load_course_manifest(PROJECT_ROOT)
    service = RetrievalService.from_project_root(PROJECT_ROOT)
    vector_report = None
    if os.getenv("VECTOR_SEARCH_ENABLED", "false").strip().casefold() in {"1", "true", "yes", "on"}:
        vector_report = service.build_vector_index()
    report = {
        "result": "PASS" if service.approved_chunk_count == len(manifest["chunkIds"]) else "FAIL",
        "indexPath": str(service.database_path.relative_to(PROJECT_ROOT / "data")),
        "indexVersion": service.index_version,
        "chunkCount": service.approved_chunk_count,
        "manifestChunkCount": len(manifest["chunkIds"]),
        "reviewStatusMutationAllowed": False,
        "localVectorIndex": vector_report or {"result": "DISABLED"},
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["result"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
