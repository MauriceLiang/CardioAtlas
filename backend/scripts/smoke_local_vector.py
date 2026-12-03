from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from app.graph import PROJECT_ROOT
from app.retrieval import RetrievalService


def main() -> int:
    if os.getenv("VECTOR_SEARCH_ENABLED", "false").strip().casefold() not in {"1", "true", "yes", "on"}:
        raise SystemExit("set VECTOR_SEARCH_ENABLED=true to run local vector retrieval")

    # Force local-only artifact lookup; the embedding adapter also sets local_files_only.
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["ORT_DISABLE_TELEMETRY"] = "1"
    with tempfile.TemporaryDirectory(prefix="cardioatlas-formal-vector-") as directory:
        service = RetrievalService(
            PROJECT_ROOT / "data" / "knowledge_chunks.jsonl",
            PROJECT_ROOT / "data" / "seeds" / "sources.jsonl",
            Path(directory) / "formal-index.sqlite3",
        )
        vector_report = service.build_vector_index()
        if vector_report["indexedChunkCount"] != service.approved_chunk_count:
            raise SystemExit("the local vector index does not match the formal content index")
        result = service.search("冠状动脉狭窄与心肌供血", top_k=5)
        if result["queryMode"] != "hybrid" or not result["items"]:
            raise SystemExit("expected non-empty FTS5 and local-vector hybrid results")

        print(json.dumps({
            "result": "PASS",
            "formalChunkCount": service.approved_chunk_count,
            "vectorReport": vector_report,
            "indexedChunkCount": vector_report["indexedChunkCount"],
            "vectorBackend": service.vector_backend,
            "queryMode": result["queryMode"],
            "resultCount": len(result["items"]),
            "matchedModes": sorted({mode for item in result["items"] for mode in item["matchedModes"]}),
            "topChunkIds": [item["chunkId"] for item in result["items"]],
            "onnxRuntimeTelemetry": "disabled",
            "embeddingApiRequests": 0,
            "database": "temporary SQLite",
        }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
