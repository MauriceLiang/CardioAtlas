from __future__ import annotations

import json
import os
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient
from app.content import ContentCatalog
from app.graph import load_seed_data
from app.main import app


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class EncyclopediaArticleTests(unittest.TestCase):
    def test_formal_articles_have_source_backed_content_for_every_entity(self) -> None:
        entities = load_seed_data()["entities"]
        catalog = ContentCatalog(PROJECT_ROOT)
        articles = [catalog.encyclopedia_article(entity.id) for entity in entities]

        self.assertEqual(len(articles), len(entities))
        self.assertTrue(all(article is not None for article in articles))
        source_ids = {source.id for source in load_seed_data()["sources"]}
        for article in articles:
            assert article is not None
            self.assertGreaterEqual(len(article["sections"]), 2)
            self.assertTrue(article["sourceIds"])
            self.assertTrue(set(article["sourceIds"]).issubset(source_ids))

        records = [
            json.loads(line)
            for line in (PROJECT_ROOT / "data" / "encyclopedia_articles.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
            if line.strip()
        ]
        self.assertTrue(all(record["reviewStatus"] == "approved" for record in records))

    def test_unknown_entity_has_no_article(self) -> None:
        catalog = ContentCatalog(PROJECT_ROOT)
        self.assertIsNone(catalog.encyclopedia_article("anatomy.not_registered"))

    def test_entity_detail_api_includes_course_article_and_request_id(self) -> None:
        entity = next(item for item in load_seed_data()["entities"] if item.id == "anatomy.aorta")
        repository = Mock()
        repository.get_entity.return_value = {
            "entity": entity.model_dump(mode="json", exclude_none=True),
            "sourceIds": entity.sourceIds,
            "visual": {"sceneId": entity.visualSceneId, "renderMode": entity.renderMode.value},
        }

        with (
            patch.dict(os.environ, {"LLM_ENABLED": "false"}),
            patch("app.main.GraphRepository.from_env", return_value=repository),
        ):
            with TestClient(app) as client:
                response = client.get("/api/v1/catalog/entities/anatomy.aorta")

        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        self.assertTrue(payload["meta"]["request_id"])
        article = payload["data"]["encyclopediaArticle"]
        self.assertEqual(len(article["sections"]), 5)
        self.assertIn("source.ncbi_aorta", article["sourceIds"])
        repository.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
