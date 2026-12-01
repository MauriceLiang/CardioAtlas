from __future__ import annotations

import json
import sys
from pathlib import Path

from app.retrieval import RetrievalService
from app.vector import EmbeddingUnavailable


if __name__ == "__main__":
    service = RetrievalService.from_project_root(Path(__file__).resolve().parents[2])
    try:
        report = service.build_vector_index()
    except EmbeddingUnavailable as exc:
        print(json.dumps({"result": "BLOCKED", "reason": str(exc)}, ensure_ascii=False))
        sys.exit(2)
    print(json.dumps({"result": "PASS", "vectorBackend": service.vector_backend, **report}, ensure_ascii=False, indent=2))
