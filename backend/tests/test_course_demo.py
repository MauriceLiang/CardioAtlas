from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.graph import GraphRepository, load_seed_data
from app.main import app


@unittest.skipUnless(
    all(os.getenv(key) for key in ("NEO4J_URI", "NEO4J_USERNAME", "NEO4J_PASSWORD")),
    "需要可用的 Neo4j 服务运行课程演示集成测试",
)
class CoursePreviewIntegrationTests(unittest.TestCase):
    def test_explicit_preview_exposes_candidate_content_without_publishing_it(self) -> None:
        repository = GraphRepository.from_env()
        self.assertIsNotNone(repository)
        try:
            repository.verify()
            repository.seed(load_seed_data())
        finally:
            repository.close()

        with patch.dict(os.environ, {"CARDIOATLAS_DEMO_MODE": "true", "LLM_ENABLED": "false"}):
            with TestClient(app) as client:
                health = client.get("/api/v1/health")
                entities = client.get("/api/v1/catalog/entities")
                sources = client.get("/api/v1/catalog/sources")
                symptoms = client.get("/api/v1/symptoms")
                graph = client.get("/api/v1/graph/stats")
                association = client.get("/api/v1/symptoms/symptom.chest_discomfort/associations")
                mechanisms = client.get("/api/v1/mechanisms")
                mechanism = client.get("/api/v1/mechanisms/mechanism.coronary_stenosis")
                topic_list = client.get("/api/v1/present/topics")
                handout = client.get("/api/v1/present/topics/topic.coronary_stenosis/handout")
                manifest = client.get("/api/v1/visual/manifest")
                retrieval = client.post("/api/v1/retrieval/search", json={"query": "冠状动脉为心肌供血"})
                explain = client.post("/api/v1/assistant/explain", json={"question": "冠状动脉为心肌供血吗"})
                urgent = client.post("/api/v1/assistant/explain", json={"question": "我现在胸痛呼吸困难怎么办"})

        for name, response in (
            ("health", health), ("entities", entities), ("sources", sources),
            ("symptoms", symptoms), ("graph", graph), ("association", association),
            ("mechanisms", mechanisms), ("mechanism", mechanism), ("topics", topic_list),
            ("handout", handout), ("manifest", manifest),
            ("retrieval", retrieval), ("explain", explain), ("urgent", urgent),
        ):
            self.assertEqual(response.status_code, 200, (name, response.text))

        self.assertEqual(health.json()["data"]["services"]["content"], "course_demo")
        self.assertGreaterEqual(len(entities.json()["data"]["items"]), 1)
        self.assertTrue(all(x["reviewStatus"] == "draft" for x in entities.json()["data"]["items"]))
        self.assertGreaterEqual(len(sources.json()["data"]["items"]), 1)
        self.assertGreaterEqual(len(symptoms.json()["data"]["items"]), 1)
        self.assertGreaterEqual(graph.json()["data"]["entityCount"], 1)
        self.assertGreaterEqual(len(association.json()["data"]["graph"]["edges"]), 1)
        self.assertGreaterEqual(len(mechanisms.json()["data"]["items"]), 1)
        self.assertEqual(mechanism.json()["data"]["scene"]["sceneId"], "scene.coronary_stenosis")
        self.assertEqual(len(topic_list.json()["data"]["items"]), 10)
        self.assertGreaterEqual(len(handout.json()["data"]["sections"]), 1)
        self.assertEqual(len(manifest.json()["data"]["meshMappings"]), 2)
        self.assertGreaterEqual(len(retrieval.json()["data"]["items"]), 1)
        self.assertEqual(explain.json()["data"]["answerMode"], "excerpt")
        self.assertTrue(explain.json()["data"]["citations"])
        self.assertEqual(urgent.json()["data"]["answerMode"], "blocked")

        # Turning the flag off MUST keep official approval gates unchanged.
        with patch.dict(os.environ, {"CARDIOATLAS_DEMO_MODE": "false", "LLM_ENABLED": "false"}):
            with TestClient(app) as client:
                official_entities = client.get("/api/v1/catalog/entities")
                official_manifest = client.get("/api/v1/visual/manifest")
                official_health = client.get("/api/v1/health")
                official_retrieval = client.post("/api/v1/retrieval/search", json={"query": "冠状动脉为心肌供血"})

        self.assertEqual(official_entities.json()["data"]["items"], [])
        self.assertEqual(official_manifest.json()["data"]["meshMappings"], [])
        self.assertEqual(official_health.json()["data"]["services"]["content"], "awaiting_review")
        self.assertEqual(official_retrieval.json()["data"]["items"], [])
