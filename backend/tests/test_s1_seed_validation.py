from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from shutil import copytree

from app.graph import SEED_DIR, SeedValidationError, load_seed_data
from app.course_manifest import load_course_manifest


class SprintOneSeedValidationTests(unittest.TestCase):
    def _copy_seed(self, directory: Path) -> Path:
        target = directory / "seeds"
        copytree(SEED_DIR, target)
        return target

    def test_current_seed_has_closed_references_and_draft_review_state(self):
        data = load_seed_data()
        project_root = Path(__file__).resolve().parents[2]
        manifest = load_course_manifest(project_root)
        self.assertEqual(
            (len(data["sources"]), len(data["statements"]), len(data["entities"]), len(data["relations"])),
            (len(manifest["sourceIds"]), 198, 81, 105),
        )
        statuses = {
            item.reviewStatus.value
            for key in ("sources", "statements", "entities", "relations")
            for item in data[key]
        }
        self.assertEqual(statuses, {"draft"})

    def test_missing_source_reference_blocks_seed(self):
        with tempfile.TemporaryDirectory() as temporary:
            seed_dir = self._copy_seed(Path(temporary))
            lines = (seed_dir / "entities.jsonl").read_text(encoding="utf-8").splitlines()
            record = json.loads(lines[0])
            record["sourceIds"] = ["source.missing"]
            lines[0] = json.dumps(record, ensure_ascii=False)
            (seed_dir / "entities.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(SeedValidationError, "不存在的来源"):
                load_seed_data(seed_dir)

    def test_reverse_diagnostic_direction_blocks_seed(self):
        with tempfile.TemporaryDirectory() as temporary:
            seed_dir = self._copy_seed(Path(temporary))
            lines = (seed_dir / "relations.jsonl").read_text(encoding="utf-8").splitlines()
            record = json.loads(lines[0])
            record["fromId"] = "symptom.chest_discomfort"
            record["toId"] = "condition.coronary_heart_disease"
            lines[0] = json.dumps(record, ensure_ascii=False)
            (seed_dir / "relations.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(SeedValidationError, "禁止症状指向疾病"):
                load_seed_data(seed_dir)


if __name__ == "__main__":
    unittest.main()
