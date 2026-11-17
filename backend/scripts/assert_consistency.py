from __future__ import annotations

import json
import sys

from app.graph import GraphRepository


def main() -> int:
    repository = GraphRepository.from_env()
    if repository is None:
        print("assert_consistency: FAIL: 缺少 Neo4j 本地连接配置", file=sys.stderr)
        return 1
    try:
        server = repository.verify()
        result = repository.assert_consistency()
        result.update({"result": "PASS", "neo4jVersion": server["version"]})
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:
        print(f"assert_consistency: FAIL: {exc}", file=sys.stderr)
        return 1
    finally:
        repository.close()


if __name__ == "__main__":
    raise SystemExit(main())
