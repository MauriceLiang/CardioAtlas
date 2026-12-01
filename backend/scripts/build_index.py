from __future__ import annotations

import json
from pathlib import Path

from app.retrieval import RetrievalService

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    service = RetrievalService.from_project_root(PROJECT_ROOT)
    print(
        json.dumps(
            {
                "result": "PASS",
                "indexVersion": service.index_version,
                "approvedChunkCount": service.approved_chunk_count,
                "queryMode": "lexical_only",
                "vectorIndex": service.vector_search_status,
                "vectorBackend": service.vector_backend,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
