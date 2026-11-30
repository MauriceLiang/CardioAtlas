from __future__ import annotations

import json
import os
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient
from app.content import ContentCatalog
from app.course_manifest import load_course_manifest
from app.graph import load_seed_data
from app.main import app


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class EncyclopediaArticleTests(unittest.TestCase):
    def test_course_preview_has_source_backed_articles_for_every_allowed_entity(self) -> None:
        manifest = load_course_manifest(PROJECT_ROOT)
        with patch.dict(os.environ, {"CARDIOATLAS_DEMO_MODE": "true"}):
            catalog = ContentCatalog(PROJECT_ROOT)
            articles = [catalog.encyclopedia_article(entity_id) for entity_id in manifest["entityIds"]]

        self.assertEqual(len(articles), len(manifest["entityIds"]))
        self.assertTrue(all(article is not None for article in articles))
        for article in articles:
            assert article is not None
            self.assertGreaterEqual(len(article["sections"]), 2)
            self.assertTrue(article["sourceIds"])
            self.assertTrue(set(article["sourceIds"]).issubset(set(manifest["sourceIds"])))

        records = [
            json.loads(line)
            for line in (PROJECT_ROOT / "data" / "demo" / "encyclopedia_articles.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
            if line.strip()
        ]
        self.assertTrue(all(record["reviewStatus"] == "draft" for record in records))

    def test_formal_mode_does_not_publish_course_draft_articles(self) -> None:
        with patch.dict(os.environ, {"CARDIOATLAS_DEMO_MODE": "false"}):
            catalog = ContentCatalog(PROJECT_ROOT)
        self.assertIsNone(catalog.encyclopedia_article("anatomy.aorta"))

    def test_course_mode_rejects_entity_outside_the_manifest(self) -> None:
        with patch.dict(os.environ, {"CARDIOATLAS_DEMO_MODE": "true"}):
            catalog = ContentCatalog(PROJECT_ROOT)
        self.assertIsNone(catalog.encyclopedia_article("anatomy.not_allowlisted"))

    def test_entity_detail_api_includes_course_article_and_request_id(self) -> None:
        entity = next(item for item in load_seed_data()["entities"] if item.id == "anatomy.aorta")
        repository = Mock()
        repository.get_entity.return_value = {
            "entity": entity.model_dump(mode="json", exclude_none=True),
            "sourceIds": entity.sourceIds,
            "visual": {"sceneId": entity.visualSceneId, "renderMode": entity.renderMode.value},
        }

        with (
            patch.dict(os.environ, {"CARDIOATLAS_DEMO_MODE": "true", "LLM_ENABLED": "false"}),
            patch("app.main.GraphRepository.from_env", return_value=repository),
        ):
            with TestClient(app) as client:
                response = client.get("/api/v1/catalog/entities/anatomy.aorta")

        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        self.assertTrue(payload["meta"]["request_id"])
        article = payload["data"]["courseEducation"]
        self.assertEqual(len(article["sections"]), 5)
        self.assertIn("source.ncbi_aorta", article["sourceIds"])
        repository.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
