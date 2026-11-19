from __future__ import annotations

import json
import unittest
from pathlib import Path

from app.course_manifest import ID_FIELDS, load_course_manifest


class CourseManifestTests(unittest.TestCase):
    def test_manifest_is_explicit_and_does_not_mutate_review_status(self) -> None:
        project_root = Path(__file__).resolve().parents[2]
        manifest = load_course_manifest(project_root)
        self.assertFalse(manifest["reviewStatusMutationAllowed"])
        self.assertEqual(manifest["mode"], "course_demo")
        for field in ID_FIELDS:
            self.assertTrue(manifest[field])
            self.assertEqual(len(manifest[field]), len(set(manifest[field])))

    def test_course_records_remain_draft(self) -> None:
        project_root = Path(__file__).resolve().parents[2]
        manifest = load_course_manifest(project_root)
        data_root = project_root / "data"
        pairs = [
            ("sourceIds", data_root / "seeds" / "sources.jsonl", "id"),
            ("statementIds", data_root / "seeds" / "statements.jsonl", "id"),
            ("entityIds", data_root / "seeds" / "entities.jsonl", "id"),
            ("relationIds", data_root / "seeds" / "relations.jsonl", "id"),
            ("chunkIds", data_root / "knowledge_chunks.jsonl", "chunkId"),
        ]
        for field, path, id_field in pairs:
            records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
            included = [record for record in records if record[id_field] in set(manifest[field])]
            self.assertEqual(len(included), len(manifest[field]))
            self.assertTrue(all(record["reviewStatus"] == "draft" for record in included), field)

        for field, directory, id_field in (("sceneIds", "scenes", "sceneId"), ("topicIds", "teaching", "id")):
            records = [json.loads(path.read_text(encoding="utf-8")) for path in sorted((data_root / directory).glob("*.json"))]
            included = [record for record in records if record[id_field] in set(manifest[field])]
            self.assertEqual(len(included), len(manifest[field]))
            self.assertTrue(all(record["reviewStatus"] == "draft" for record in included), field)
