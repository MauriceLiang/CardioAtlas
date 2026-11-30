from __future__ import annotations

import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app


PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODEL_MANIFEST = PROJECT_ROOT / "data" / "assets" / "model_asset_manifest.json"


class MeshEducationTests(unittest.TestCase):
    def test_course_preview_has_source_backed_copy_for_every_model_mesh(self) -> None:
        model = json.loads(MODEL_MANIFEST.read_text(encoding="utf-8"))
        mesh_concepts = [mesh["sourceConceptId"] for mesh in model["asset"]["meshes"]]
        with patch.dict(os.environ, {"CARDIOATLAS_DEMO_MODE": "true", "LLM_ENABLED": "false"}):
            with TestClient(app) as client:
                for mesh in model["asset"]["meshes"]:
                    response = client.get(
                        "/api/v1/visual/mesh-education",
                        params={"source_concept_id": mesh["sourceConceptId"]},
                    )
                    self.assertEqual(response.status_code, 200, (mesh["name"], response.text))
                    body = response.json()
                    self.assertTrue(body["meta"]["request_id"])
                    self.assertEqual(body["data"]["sourceConceptId"], mesh["sourceConceptId"])
                    self.assertTrue(body["data"]["textZh"])
                    self.assertTrue(body["data"]["sources"])

        self.assertEqual(len(mesh_concepts), 51)
        self.assertEqual(len(set(mesh_concepts)), 45)

    def test_formal_mode_does_not_publish_draft_mesh_education(self) -> None:
        with patch.dict(os.environ, {"CARDIOATLAS_DEMO_MODE": "false", "LLM_ENABLED": "false"}):
            with TestClient(app) as client:
                response = client.get(
                    "/api/v1/visual/mesh-education",
                    params={"source_concept_id": "UBERON:0002134"},
                )
        self.assertEqual(response.status_code, 404)

    def test_source_concept_parameter_is_validated(self) -> None:
        with patch.dict(os.environ, {"CARDIOATLAS_DEMO_MODE": "true", "LLM_ENABLED": "false"}):
            with TestClient(app) as client:
                response = client.get(
                    "/api/v1/visual/mesh-education",
                    params={"source_concept_id": "not-an-ontology-id"},
                )
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
