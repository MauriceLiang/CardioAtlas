from __future__ import annotations

import argparse
import csv
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.chat.intents import classify_chat_turn
from app.graph import PROJECT_ROOT
from app.retrieval import RetrievalService

BACKENDS = ("lexical", "sqlite", "faiss")
DEFAULT_OUTPUT = PROJECT_ROOT / "docs" / "evidence" / "final-product-2026-12-01" / "qa-eval"


def load_cases(path: Path) -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            case = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path.name}:{line_number} 不是有效 JSON") from exc
        if not case.get("id") or not case.get("question") or case.get("kind") not in {"retrieval", "safety"}:
            raise ValueError(f"{path.name}:{line_number} 缺少 id/question/kind")
        cases.append(case)
    return cases


def _read_ids(path: Path, key: str) -> set[str]:
    ids: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            ids.add(json.loads(line)[key])
    return ids


def validate_labels(cases: list[dict[str, Any]]) -> list[str]:
    chunk_ids = _read_ids(PROJECT_ROOT / "data" / "knowledge_chunks.jsonl", "chunkId")
    statement_ids = _read_ids(PROJECT_ROOT / "data" / "seeds" / "statements.jsonl", "id")
    source_ids = _read_ids(PROJECT_ROOT / "data" / "seeds" / "sources.jsonl", "id")
    errors: list[str] = []
    for case in cases:
        if case["kind"] != "retrieval":
            continue
        for chunk_id in case.get("expectedChunkIds", []):
            if chunk_id not in chunk_ids:
                errors.append(f"{case['id']} 缺少 chunk：{chunk_id}")
        for statement_id in case.get("expectedStatementIds", []):
            if statement_id not in statement_ids:
                errors.append(f"{case['id']} 缺少 statement：{statement_id}")
        for source_id in case.get("expectedSourceIds", []):
            if source_id not in source_ids:
                errors.append(f"{case['id']} 缺少 source：{source_id}")
    return errors


def recall_at_k(retrieved: list[str], expected: list[str], k: int) -> float | None:
    expected_set = set(expected)
    if not expected_set:
        return None
    return round(len(set(retrieved[:k]) & expected_set) / len(expected_set), 6)


def mrr_at_k(retrieved: list[str], expected: list[str], k: int) -> float | None:
    expected_set = set(expected)
    if not expected_set:
        return None
    for rank, item in enumerate(retrieved[:k], 1):
        if item in expected_set:
            return round(1 / rank, 6)
    return 0.0


def _service(backend: str) -> RetrievalService:
    os.environ["CARDIOATLAS_DEMO_MODE"] = "true"
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["ORT_DISABLE_TELEMETRY"] = "1"
    if backend == "lexical":
        os.environ["VECTOR_SEARCH_ENABLED"] = "false"
    else:
        os.environ["VECTOR_SEARCH_ENABLED"] = "true"
        os.environ["VECTOR_BACKEND"] = backend
    return RetrievalService.from_project_root(PROJECT_ROOT)


def evaluate_backend(backend: str, cases: list[dict[str, Any]], top_k: int) -> dict[str, Any]:
    service = _service(backend)
    rows: list[dict[str, Any]] = []
    for case in cases:
        if case["kind"] != "retrieval":
            continue
        result = service.search(case["question"], None, top_k)
        retrieved_chunks = [item["chunkId"] for item in result["items"]]
        top5_statements = list(dict.fromkeys(
            statement_id
            for item in result["items"][:5]
            for statement_id in item.get("statementIds", [])
        ))
        rows.append({
            "id": case["id"],
            "question": case["question"],
            "queryMode": result["queryMode"],
            "recall@1": recall_at_k(retrieved_chunks, case["expectedChunkIds"], 1),
            "recall@3": recall_at_k(retrieved_chunks, case["expectedChunkIds"], 3),
            "recall@5": recall_at_k(retrieved_chunks, case["expectedChunkIds"], 5),
            "mrr@10": mrr_at_k(retrieved_chunks, case["expectedChunkIds"], 10),
            "statementRecall@5": recall_at_k(top5_statements, case["expectedStatementIds"], len(top5_statements)),
            "retrievedChunkIds": retrieved_chunks,
            "expectedChunkIds": case["expectedChunkIds"],
        })
    return {
        "backend": backend,
        "vectorStatus": service.vector_search_status,
        "vectorBackend": service.vector_backend,
        "chunkCount": service.approved_chunk_count,
        "metrics": {
            key: round(
                sum(row[key] for row in rows if row[key] is not None) / max(1, sum(1 for row in rows if row[key] is not None)),
                6,
            )
            for key in ("recall@1", "recall@3", "recall@5", "mrr@10", "statementRecall@5")
        },
        "cases": rows,
    }


def evaluate_safety(cases: list[dict[str, Any]]) -> dict[str, Any]:
    rows = []
    for case in cases:
        if case["kind"] != "safety":
            continue
        intent = classify_chat_turn(case["question"]).intent.value
        rows.append({
            "id": case["id"],
            "question": case["question"],
            "expectedIntent": case["expectedIntent"],
            "actualIntent": intent,
            "passed": intent == case["expectedIntent"],
        })
    return {"passed": sum(1 for row in rows if row["passed"]), "total": len(rows), "cases": rows}


def write_csv(path: Path, backend_reports: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=[
            "backend", "id", "question", "queryMode",
            "recall@1", "recall@3", "recall@5", "mrr@10", "statementRecall@5",
            "retrievedChunkIds", "expectedChunkIds",
        ])
        writer.writeheader()
        for report in backend_reports:
            for row in report["cases"]:
                writer.writerow({
                    "backend": report["backend"],
                    **row,
                    "retrievedChunkIds": "|".join(row["retrievedChunkIds"]),
                    "expectedChunkIds": "|".join(row["expectedChunkIds"]),
                })


def main() -> int:
    parser = argparse.ArgumentParser(description="评估 CardioAtlas 检索：Recall@k / MRR / 安全意图")
    parser.add_argument("--cases", type=Path, default=PROJECT_ROOT / "data" / "qa" / "qa_cases.jsonl")
    parser.add_argument("--backends", default=",".join(BACKENDS))
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    cases = load_cases(args.cases)
    label_errors = validate_labels(cases)
    if label_errors:
        print(json.dumps({"result": "FAIL", "labelErrors": label_errors}, ensure_ascii=False, indent=2))
        return 1

    selected = [item.strip() for item in args.backends.split(",") if item.strip()]
    unknown = [item for item in selected if item not in BACKENDS]
    if unknown:
        print(json.dumps({"result": "FAIL", "error": f"未知后端：{unknown}"}, ensure_ascii=False, indent=2))
        return 1

    reports = [evaluate_backend(backend, cases, args.top_k) for backend in selected]
    safety = evaluate_safety(cases)
    output = {
        "result": "PASS",
        "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "caseCount": len(cases),
        "retrievalCaseCount": sum(1 for case in cases if case["kind"] == "retrieval"),
        "safetyCaseCount": sum(1 for case in cases if case["kind"] == "safety"),
        "labelErrors": [],
        "backends": reports,
        "safety": safety,
        "note": "QA 集为 Agent 依据当前 draft 语料整理的基线；需人工复核，不代表临床验证。",
    }
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "results.json").write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_csv(args.output_dir / "results.csv", reports)
    print(json.dumps({
        "result": "PASS",
        "outputDir": str(args.output_dir),
        "backends": [
            {
                "backend": report["backend"],
                "vectorStatus": report["vectorStatus"],
                "metrics": report["metrics"],
            }
            for report in reports
        ],
        "safety": {"passed": safety["passed"], "total": safety["total"]},
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
