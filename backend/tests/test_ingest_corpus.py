from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from datetime import date
from pathlib import Path

from app.contracts import ReviewStatus, StatementRecord
from app.curated import chunk_id_for, load_curated_documents
from app.graph import PROJECT_ROOT
from scripts.ingest_corpus import _split_statements, apply_plan, build_plan


def _statement(identifier: str, text: str) -> StatementRecord:
    return StatementRecord(
        id=identifier,
        textZh=text,
        sourceIds=["source.nhlbi_chd_symptoms"],
        checkedAt=date(2026, 11, 30),
        reviewStatus=ReviewStatus.DRAFT,
        revision="0.1",
        reviewer=None,
    )


class IngestCorpusTests(unittest.TestCase):
    def test_split_respects_char_budget(self) -> None:
        groups = _split_statements([
            _statement("statement.test_a", "甲" * 500),
            _statement("statement.test_b", "乙" * 500),
        ])
        self.assertEqual(len(groups), 2)
        self.assertEqual([statement.id for statement in groups[0]], ["statement.test_a"])

    def test_split_rejects_oversized_statement(self) -> None:
        with self.assertRaises(ValueError):
            _split_statements([_statement("statement.test_big", "甲" * 801)])

    def test_pilot_plan_is_deterministic(self) -> None:
        plan = build_plan(PROJECT_ROOT)
        self.assertTrue(plan.ok, plan.errors)
        self.assertEqual(plan.conflicts, [])
        planned_ids = {record["chunkId"] for record in plan.new_records}
        expected_ids = {
            chunk_id_for(document, section)
            for document in load_curated_documents(PROJECT_ROOT)
            for section in document.sections
        }
        self.assertEqual(planned_ids | set(plan.unchanged), expected_ids)
        self.assertIn("chunk.nhlbi_chd_symptoms.symptom_spectrum", planned_ids | set(plan.unchanged))
        self.assertTrue(all(record["reviewStatus"] == "draft" for record in plan.new_records))

    def test_apply_is_idempotent_on_a_copied_project(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = root / "data"
            for name in ("seeds", "corpus", "registries", "demo"):
                shutil.copytree(PROJECT_ROOT / "data" / name, data / name)
            (data / "knowledge_chunks.jsonl").parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(PROJECT_ROOT / "data" / "knowledge_chunks.jsonl", data / "knowledge_chunks.jsonl")
            generated_ids = {
                chunk_id_for(document, section)
                for document in load_curated_documents(PROJECT_ROOT)
                for section in document.sections
            }
            chunk_lines = [
                line
                for line in (data / "knowledge_chunks.jsonl").read_text(encoding="utf-8").splitlines()
                if line.strip() and json.loads(line)["chunkId"] not in generated_ids
            ]
            (data / "knowledge_chunks.jsonl").write_text("\n".join(chunk_lines) + "\n", encoding="utf-8")

            first = build_plan(root)
            self.assertTrue(first.ok, first.errors)
            self.assertEqual({record["chunkId"] for record in first.new_records}, generated_ids)
            applied = apply_plan(root, first)
            self.assertEqual(len(applied["writtenChunkIds"]), len(generated_ids))

            second = build_plan(root)
            self.assertTrue(second.ok, second.errors)
            self.assertEqual(second.new_records, [])
            self.assertEqual(set(second.unchanged), generated_ids)

            registry = json.loads((data / "registries" / "canonical_ids.json").read_text(encoding="utf-8"))
            manifest = json.loads((data / "demo" / "course_content_manifest.json").read_text(encoding="utf-8"))
            for chunk_id in applied["writtenChunkIds"]:
                self.assertIn(chunk_id, registry["chunkIds"])
                self.assertIn(chunk_id, manifest["chunkIds"])
            self.assertEqual(len((data / "knowledge_chunks.jsonl").read_text(encoding="utf-8").splitlines()), 23 + len(generated_ids))


if __name__ == "__main__":
    unittest.main()
