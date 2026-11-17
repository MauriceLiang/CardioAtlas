from __future__ import annotations

import argparse
import json
import sys

from app.graph import GraphRepository, load_seed_data, seed_report


def main() -> int:
    parser = argparse.ArgumentParser(description="校验并幂等导入 CardioAtlas 来源图谱")
    parser.add_argument("--dry-run", action="store_true", help="只校验种子与引用，不连接 Neo4j")
    args = parser.parse_args()

    try:
        data = load_seed_data()
        if args.dry_run:
            result = {**seed_report(data), "mode": "dry-run"}
        else:
            repository = GraphRepository.from_env()
            if repository is None:
                raise RuntimeError("缺少 NEO4J_URI、NEO4J_USERNAME 或 NEO4J_PASSWORD")
            try:
                server = repository.verify()
                result = {**repository.seed(data), "mode": "seed", "neo4jVersion": server["version"]}
            finally:
                repository.close()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:
        print(f"seed_graph: FAIL: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
