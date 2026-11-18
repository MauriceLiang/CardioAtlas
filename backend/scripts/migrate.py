from __future__ import annotations

import json
import sys

from app.graph import GraphRepository
from app.migrations import apply_schema_migrations


def main() -> int:
    repository = GraphRepository.from_env()
    if repository is None:
        print("migrate: FAIL: 缺少 NEO4J_URI、NEO4J_USERNAME 或 NEO4J_PASSWORD", file=sys.stderr)
        return 1
    try:
        server = repository.verify()
        result = apply_schema_migrations(repository)
        result["neo4jVersion"] = server["version"]
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:
        print(f"migrate: FAIL: {exc}", file=sys.stderr)
        return 1
    finally:
        repository.close()


if __name__ == "__main__":
    raise SystemExit(main())
