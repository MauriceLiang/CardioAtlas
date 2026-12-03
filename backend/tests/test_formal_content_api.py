from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.graph import GraphRepository, load_seed_data
from app.main import app


@unittest.skipUnless(
    all(os.getenv(key) for key in ("NEO4J_URI", "NEO4J_USERNAME", "NEO4J_PASSWORD")),
    "需要可用的 Neo4j 服务运行正式内容集成测试",
)
class FormalContentIntegrationTests(unittest.TestCase):
    def test_formal_content_is_available_through_the_api(self) -> None:
        repository = GraphRepository.from_env()
        self.assertIsNotNone(repository)
        try:
            repository.verify()
            repository.seed(load_seed_data())
        finally:
            repository.close()

        with patch.dict(os.environ, {"LLM_ENABLED": "false"}):
            with TestClient(app) as client:
                health = client.get("/api/v1/health")
                entities = client.get("/api/v1/catalog/entities?size=100")
                sources = client.get("/api/v1/catalog/sources")
                symptoms = client.get("/api/v1/catalog/entities?kind=symptom")
                graph = client.get("/api/v1/graph/stats")
                overview = client.get("/api/v1/graph/overview")
                mechanisms = client.get("/api/v1/mechanisms")
                mechanism = client.get("/api/v1/mechanisms/mechanism.coronary_stenosis")
                manifest = client.get("/api/v1/visual/manifest")
                retrieval = client.post("/api/v1/retrieval/search", json={"query": "冠状动脉为心肌供血"})
                explain = client.post("/api/v1/assistant/explain", json={"question": "冠状动脉为心肌供血吗"})
                urgent = client.post("/api/v1/assistant/explain", json={"question": "我现在胸痛呼吸困难怎么办"})
                entity_details = [
                    client.get(f"/api/v1/catalog/entities/{entity['id']}")
                    for entity in entities.json()["data"]["items"]
                ]

        for name, response in (
            ("health", health), ("entities", entities), ("sources", sources),
            ("symptoms", symptoms), ("graph", graph), ("overview", overview),
            ("mechanisms", mechanisms), ("mechanism", mechanism),
            ("manifest", manifest),
            ("retrieval", retrieval), ("explain", explain), ("urgent", urgent),
        ):
            self.assertEqual(response.status_code, 200, (name, response.text))

        self.assertEqual(health.json()["data"]["services"]["content"], "loaded")
        self.assertGreaterEqual(len(entities.json()["data"]["items"]), 1)
        self.assertEqual(entities.json()["data"]["total"], 81)
        self.assertTrue(all(x["reviewStatus"] == "approved" for x in entities.json()["data"]["items"]))
        self.assertGreaterEqual(len(sources.json()["data"]["items"]), 1)
        self.assertEqual(len(sources.json()["data"]["items"]), 24)
        self.assertGreaterEqual(len(symptoms.json()["data"]["items"]), 1)
        self.assertGreaterEqual(graph.json()["data"]["entityCount"], 1)
        self.assertEqual(graph.json()["data"]["entityCount"], 81)
        self.assertEqual(graph.json()["data"]["relationCount"], 105)
        self.assertEqual(graph.json()["data"]["sourceCount"], 24)
        self.assertGreaterEqual(len(overview.json()["data"]["nodes"]), 1)
        self.assertGreaterEqual(len(overview.json()["data"]["edges"]), 1)
        self.assertGreaterEqual(len(mechanisms.json()["data"]["items"]), 1)
        self.assertEqual(mechanism.json()["data"]["scene"]["sceneId"], "scene.coronary_stenosis")
        self.assertEqual(len(manifest.json()["data"]["meshMappings"]), 2)
        self.assertGreaterEqual(len(retrieval.json()["data"]["items"]), 1)
        self.assertEqual(explain.json()["data"]["answerMode"], "excerpt")
        self.assertTrue(explain.json()["data"]["citations"])
        self.assertEqual(urgent.json()["data"]["answerMode"], "blocked")
        self.assertEqual(len(entity_details), 81)
        self.assertTrue(all(response.status_code == 200 for response in entity_details))
        self.assertTrue(all(response.json()["data"]["encyclopediaArticle"] for response in entity_details))
