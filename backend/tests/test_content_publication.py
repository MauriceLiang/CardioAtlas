from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.content import ContentCatalog


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


class ContentPublicationTests(unittest.TestCase):
    def test_visual_actions_require_approved_entity_scene_and_mesh_mapping(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = {
                "id": "source.fixture", "title": "Fixture source", "url": "https://example.test/source",
                "licenseNote": "test only", "checkedAt": "2026-11-17", "reviewStatus": "approved", "revision": "1",
            }
            sources_path = root / "data" / "seeds" / "sources.jsonl"
            sources_path.parent.mkdir(parents=True)
            sources_path.write_text(json.dumps(source), encoding="utf-8")
            entities = [
                {
                    "id": "anatomy.fixture", "kind": "anatomy", "zhName": "Fixture anatomy",
                    "sourceIds": ["source.fixture"], "renderMode": "mesh", "visualSceneId": "scene.fixture",
                    "reviewStatus": "approved", "revision": "1",
                },
                {
                    "id": "anatomy.pending", "kind": "anatomy", "zhName": "Deprecated anatomy",
                    "sourceIds": ["source.fixture"], "renderMode": "mesh",
                    "reviewStatus": "deprecated", "revision": "0.1",
                },
            ]
            (root / "data" / "seeds" / "entities.jsonl").write_text(
                "\n".join(json.dumps(entity) for entity in entities), encoding="utf-8"
            )
            scene = {
                "sceneId": "scene.fixture", "kind": "illustration", "revision": "1",
                "reviewStatus": "approved", "disclaimer": "fixture only", "sourceIds": ["source.fixture"],
                "steps": [{
                    "stepId": "step.fixture", "label": "Fixture stage",
                    "visualAction": {"type": "none", "targetId": "anatomy.fixture"},
                    "sourceIds": ["source.fixture"],
                }],
            }
            write_json(root / "data" / "scenes" / "fixture.json", scene)
            mesh_map = root / "data" / "mesh-map.json"
            write_json(mesh_map, {"mappings": [
                {
                    "entityId": "anatomy.fixture", "meshNames": ["VH_M_fixture"],
                    "renderMode": "mesh", "reviewStatus": "deprecated",
                },
                {
                    "entityId": "anatomy.pending", "meshNames": ["VH_M_pending"],
                    "renderMode": "mesh", "reviewStatus": "approved",
                },
            ]})

            with patch.object(ContentCatalog, "_approved_mesh_names", return_value={"VH_M_fixture", "VH_M_pending"}), patch(
                "app.content.MESH_MAP_PATH", mesh_map
            ):
                catalog = ContentCatalog(root)
                actions = catalog.allowed_visual_actions(["anatomy.fixture", "anatomy.pending"])

        self.assertEqual(actions, [{
            "type": "show_diagram", "targetId": "anatomy.fixture", "sceneId": "scene.fixture", "reviewed": True,
        }])


if __name__ == "__main__":
    unittest.main()
