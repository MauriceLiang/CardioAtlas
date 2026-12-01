from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.content import ContentCatalog
from app.main import app
from app.retrieval import RetrievalService
from app.safety import SafetyIntent, classify_question
from app.main import app


class RetrievalIndexTests(unittest.TestCase):
    def test_fts5_returns_only_chunks_with_approved_sources(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            sources_path = root / "sources.jsonl"
            chunks_path = root / "knowledge_chunks.jsonl"
            database_path = root / "index.sqlite3"
            sources_path.write_text(
                "\n".join(
                    [
                        json.dumps({"id": "source.reviewed", "title": "资料", "url": "https://example.org/reviewed", "licenseNote": "原创摘要", "checkedAt": "2026-11-15", "reviewStatus": "approved", "revision": "1"}),
                        json.dumps({"id": "source.pending", "title": "待审资料", "url": "https://example.org/pending", "licenseNote": "待核", "checkedAt": "2026-11-15", "reviewStatus": "draft", "revision": "0.1"}),
                    ]
                ),
                encoding="utf-8",
            )
            (root / "statements.jsonl").write_text(
                "\n".join(
                    [
                        json.dumps({"id": "statement.reviewed_fact", "textZh": "冠状动脉为心肌提供血液。", "sourceIds": ["source.reviewed"], "checkedAt": "2026-11-15", "reviewStatus": "approved", "revision": "1"}),
                        json.dumps({"id": "statement.pending_fact", "textZh": "待审核事实。", "sourceIds": ["source.reviewed"], "checkedAt": "2026-11-15", "reviewStatus": "draft", "revision": "0.1"}),
                    ]
                ),
                encoding="utf-8",
            )
            entities_path = root / "entities.jsonl"
            entities_path.write_text(
                json.dumps({"id": "anatomy.heart", "kind": "anatomy", "zhName": "心脏", "sourceIds": ["source.reviewed"], "renderMode": "none", "reviewStatus": "approved", "revision": "1"}),
                encoding="utf-8",
            )
            chunks_path.write_text(
                "\n".join(
                    [
                        json.dumps({"chunkId": "chunk.approved", "sourceId": "source.reviewed", "statementIds": ["statement.reviewed_fact"], "title": "冠状动脉供血", "url": "https://example.org/reviewed", "textZh": "冠状动脉为心肌提供血液。", "entityIds": ["anatomy.heart"], "reviewStatus": "approved", "licenseNote": "原创摘要", "checkedAt": "2026-11-15", "revision": "1"}),
                        json.dumps({"chunkId": "chunk.draft", "sourceId": "source.reviewed", "statementIds": ["statement.reviewed_fact"], "title": "待审片段", "url": "https://example.org/reviewed", "textZh": "冠状动脉片段尚待审核。", "entityIds": ["anatomy.heart"], "reviewStatus": "draft", "licenseNote": "待审", "checkedAt": "2026-11-15", "revision": "0.1"}),
                        json.dumps({"chunkId": "chunk.unapproved_source", "sourceId": "source.pending", "statementIds": ["statement.pending_fact"], "title": "未审核来源", "url": "https://example.org/pending", "textZh": "冠状动脉片段来源尚未审核。", "entityIds": ["anatomy.heart"], "reviewStatus": "approved", "licenseNote": "待审", "checkedAt": "2026-11-15", "revision": "0.1"}),
                        json.dumps({"chunkId": "chunk.draft_fact", "sourceId": "source.reviewed", "statementIds": ["statement.pending_fact"], "title": "引用待审核事实", "url": "https://example.org/reviewed", "textZh": "引用待审核事实的片段。", "entityIds": ["anatomy.heart"], "reviewStatus": "approved", "licenseNote": "待审", "checkedAt": "2026-11-15", "revision": "1"}),
                    ]
                ),
                encoding="utf-8",
            )

            service = RetrievalService(chunks_path, sources_path, database_path)
            result = service.search("冠状动脉供血", ["anatomy.heart"], top_k=5)
            multi_query = service.search_many(
                ["冠状动脉供血", "心肌供血"],
                ["anatomy.heart"],
                top_k=5,
            )

        self.assertEqual(result["queryMode"], "lexical_only")
        self.assertEqual([item["chunkId"] for item in result["items"]], ["chunk.approved"])
        self.assertEqual(result["items"][0]["sourceId"], "source.reviewed")
        self.assertEqual(result["items"][0]["statementIds"], ["statement.reviewed_fact"])
        self.assertEqual(result["items"][0]["matchedModes"], ["lexical"])
        self.assertEqual(multi_query["queryMode"], "lexical_only")
        self.assertEqual([item["chunkId"] for item in multi_query["items"]], ["chunk.approved"])

    def test_entity_filter_prevents_unrelated_chunks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = {"id": "source.reviewed", "title": "资料", "url": "https://example.org/reviewed", "licenseNote": "原创摘要", "checkedAt": "2026-11-15", "reviewStatus": "approved", "revision": "1"}
            sources = root / "sources.jsonl"
            chunks = root / "knowledge_chunks.jsonl"
            sources.write_text(json.dumps(source), encoding="utf-8")
            (root / "statements.jsonl").write_text(
                json.dumps({"id": "statement.heart_fact", "textZh": "冠状动脉为心肌提供血液。", "sourceIds": ["source.reviewed"], "checkedAt": "2026-11-15", "reviewStatus": "approved", "revision": "1"}),
                encoding="utf-8",
            )
            entities = [
                {"id": "anatomy.heart", "kind": "anatomy", "zhName": "心脏", "sourceIds": ["source.reviewed"], "renderMode": "none", "reviewStatus": "approved", "revision": "1"},
                {"id": "anatomy.left_coronary_artery", "kind": "anatomy", "zhName": "左冠状动脉", "sourceIds": ["source.reviewed"], "renderMode": "none", "reviewStatus": "draft", "revision": "0.1"},
            ]
            (root / "entities.jsonl").write_text("\n".join(json.dumps(entity) for entity in entities), encoding="utf-8")
            records = [
                {"chunkId": "chunk.heart", "sourceId": "source.reviewed", "statementIds": ["statement.heart_fact"], "title": "心脏结构", "url": source["url"], "textZh": "冠状动脉为心肌提供血液。", "entityIds": ["anatomy.heart"], "reviewStatus": "approved", "licenseNote": "原创摘要", "checkedAt": "2026-11-15", "revision": "1"},
                {"chunkId": "chunk.vessel", "sourceId": "source.reviewed", "statementIds": ["statement.heart_fact"], "title": "血管结构", "url": source["url"], "textZh": "冠状动脉内径和形态的教学定义。", "entityIds": ["anatomy.left_coronary_artery"], "reviewStatus": "approved", "licenseNote": "原创摘要", "checkedAt": "2026-11-15", "revision": "1"},
            ]
            chunks.write_text("\n".join(json.dumps(record) for record in records), encoding="utf-8")
            service = RetrievalService(chunks, sources, root / "index.sqlite3")
            result = service.search("冠状动脉", ["anatomy.heart"], top_k=10)

        self.assertEqual([item["chunkId"] for item in result["items"]], ["chunk.heart"])


class ReviewedContentCatalogTests(unittest.TestCase):
    def test_topics_and_scenes_require_approved_references_and_keep_audience_facts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            seeds = root / "data" / "seeds"
            scenes = root / "data" / "scenes"
            teaching = root / "data" / "teaching"
            for path in (seeds, scenes, teaching):
                path.mkdir(parents=True)

            source = {
                "id": "source.demo",
                "title": "审核测试来源",
                "url": "https://example.org/demo",
                "licenseNote": "fixture only",
                "checkedAt": "2026-11-15",
                "reviewStatus": "approved",
                "revision": "1",
            }
            entity = {
                "id": "mechanism.demo",
                "kind": "mechanism",
                "zhName": "测试机制",
                "sourceIds": ["source.demo"],
                "renderMode": "diagram",
                "visualSceneId": "scene.demo",
                "reviewStatus": "approved",
                "revision": "1",
            }
            statement = {
                "id": "statement.demo_fact",
                "textZh": "仅用于单元测试的事实占位文本。",
                "sourceIds": ["source.demo"],
                "checkedAt": "2026-11-15",
                "reviewStatus": "approved",
                "revision": "1",
            }
            (seeds / "sources.jsonl").write_text(json.dumps(source), encoding="utf-8")
            (seeds / "entities.jsonl").write_text(json.dumps(entity), encoding="utf-8")
            (seeds / "statements.jsonl").write_text(json.dumps(statement), encoding="utf-8")
            scene = {
                "sceneId": "scene.demo",
                "kind": "illustration",
                "revision": "1",
                "reviewStatus": "approved",
                "disclaimer": "单元测试示意内容，不是患者影像。",
                "sourceIds": ["source.demo"],
                "steps": [{
                    "stepId": "step.demo",
                    "label": "测试阶段",
                    "visualAction": {"type": "none", "targetId": "mechanism.demo"},
                    "sourceIds": ["source.demo"],
                }],
            }
            (scenes / "demo.json").write_text(json.dumps(scene), encoding="utf-8")
            topic = {
                "id": "topic.demo",
                "revision": "1",
                "reviewStatus": "approved",
                "title": "审核测试专题",
                "purpose": "测试双版映射",
                "steps": [{
                    "id": "step.demo",
                    "factIds": ["statement.demo_fact"],
                    "professionalText": "专业版测试文本。",
                    "patientText": "通用版测试文本。",
                    "sourceIds": ["source.demo"],
                    "visualAction": {
                        "type": "open_mechanism",
                        "targetId": "mechanism.demo",
                        "sceneId": "scene.demo",
                        "parameters": {"step": "step.demo"},
                    },
                }],
                "teachBackQuestions": [],
                "disclaimer": "一般知识测试文本。",
            }
            (teaching / "demo.json").write_text(json.dumps(topic), encoding="utf-8")
            draft_topic = {**topic, "id": "topic.draft", "reviewStatus": "draft"}
            (teaching / "draft.json").write_text(json.dumps(draft_topic), encoding="utf-8")
            orphan_topic = {**topic, "id": "topic.orphan"}
            orphan_topic["steps"] = [{**topic["steps"][0], "sourceIds": ["source.missing"]}]
            (teaching / "orphan.json").write_text(json.dumps(orphan_topic), encoding="utf-8")
            invalid_mesh_topic = {**topic, "id": "topic.invalid_mesh"}
            invalid_mesh_topic["steps"] = [{
                **topic["steps"][0],
                "visualAction": {
                    "type": "focus_mesh",
                    "targetId": "mechanism.demo",
                    "parameters": {"meshName": "unverified-mesh"},
                },
            }]
            (teaching / "invalid_mesh.json").write_text(json.dumps(invalid_mesh_topic), encoding="utf-8")

            catalog = ContentCatalog(root)
            patient = catalog.topic("topic.demo", "patient")
            professional = catalog.topic("topic.demo", "professional")
            handout = catalog.handout("topic.demo", "patient")
            public_scene = catalog.scene("scene.demo")
            listed_topic_ids = [item["id"] for item in catalog.list_topics()]
            draft_is_known = catalog.has_unapproved_topic("topic.draft")
            draft_topic_is_hidden = catalog.topic("topic.draft", "patient") is None
            with patch("app.main.ContentCatalog", return_value=catalog):
                with TestClient(app) as client:
                    api_topics = client.get("/api/v1/present/topics")
                    api_patient = client.get("/api/v1/present/topics/topic.demo?audience=patient")
                    api_professional = client.get("/api/v1/present/topics/topic.demo?audience=professional")
                    api_handout = client.get("/api/v1/present/topics/topic.demo/handout?audience=patient")
                    api_draft = client.get("/api/v1/present/topics/topic.draft")
                    api_orphan = client.get("/api/v1/present/topics/topic.orphan")
                    api_invalid_mesh = client.get("/api/v1/present/topics/topic.invalid_mesh")
                    api_scene = client.get("/api/v1/visual/scenes/scene.demo")

        self.assertEqual(listed_topic_ids, ["topic.demo"])
        self.assertTrue(draft_is_known)
        self.assertTrue(draft_topic_is_hidden)
        self.assertEqual(patient["steps"][0]["text"], "通用版测试文本。")
        self.assertEqual(professional["steps"][0]["text"], "专业版测试文本。")
        self.assertEqual(patient["steps"][0]["factIds"], professional["steps"][0]["factIds"])
        self.assertEqual(handout["sources"][0].id, "source.demo")
        self.assertEqual(public_scene["sceneId"], "scene.demo")
        self.assertEqual(api_topics.status_code, 200)
        self.assertEqual([item["id"] for item in api_topics.json()["data"]["items"]], ["topic.demo"])
        self.assertEqual(api_patient.json()["data"]["steps"][0]["text"], "通用版测试文本。")
        self.assertEqual(api_professional.json()["data"]["steps"][0]["factIds"], ["statement.demo_fact"])
        self.assertEqual(api_handout.json()["data"]["sources"][0]["id"], "source.demo")
        self.assertEqual(api_draft.status_code, 404)
        self.assertEqual(api_draft.json()["error"]["code"], "CONTENT_NOT_APPROVED")
        self.assertEqual(api_orphan.json()["error"]["code"], "CONTENT_NOT_APPROVED")
        self.assertEqual(api_invalid_mesh.status_code, 404)
        self.assertEqual(api_invalid_mesh.json()["error"]["code"], "CONTENT_NOT_APPROVED")
        self.assertEqual(api_scene.json()["data"]["sceneId"], "scene.demo")


class SafetyGateTests(unittest.TestCase):
    def test_assistant_response_returns_the_evidence_statement_chain(self):
        class FakeRetrievalService:
            def search(self, query, entity_ids, top_k):
                return {
                    "items": [{
                        "chunkId": "chunk.demo",
                        "sourceId": "source.demo",
                        "statementIds": ["statement.demo_fact"],
                        "entityIds": ["anatomy.heart"],
                        "title": "测试证据",
                        "url": "https://example.org/evidence",
                        "passage": "测试证据片段。",
                        "score": 0.9,
                        "matchedModes": ["lexical"],
                    }],
                    "queryMode": "lexical_only",
                    "indexVersion": "fts5-test",
                }

        with TestClient(app) as client:
            original = app.state.retrieval_service
            app.state.retrieval_service = FakeRetrievalService()
            try:
                response = client.post("/api/v1/assistant/explain", json={"question": "冠状动脉如何供血？"})
            finally:
                app.state.retrieval_service = original

        self.assertEqual(response.status_code, 200)
        data = response.json()["data"]
        self.assertEqual(data["queryMode"], "lexical_only")
        self.assertEqual(data["indexVersion"], "fts5-test")
        self.assertEqual(data["evidence"][0]["statementIds"], ["statement.demo_fact"])
        self.assertEqual(data["citations"][0]["statementIds"], ["statement.demo_fact"])

    def test_classifier_separates_education_personal_and_current_urgent_query(self):
        self.assertEqual(classify_question("冠状动脉如何供血").intent, SafetyIntent.EDUCATION)
        self.assertEqual(classify_question("我是否得了冠心病？").intent, SafetyIntent.PERSONAL_MEDICAL)
        self.assertEqual(classify_question("我现在胸痛、喘不过气").intent, SafetyIntent.URGENT)
        self.assertEqual(classify_question("胸痛正在发生").intent, SafetyIntent.URGENT)
        self.assertEqual(classify_question("胸痛应该怎么办").intent, SafetyIntent.PERSONAL_MEDICAL)
        self.assertEqual(classify_question("I currently have chest pain").intent, SafetyIntent.URGENT)
        self.assertEqual(classify_question("I have chest pain").intent, SafetyIntent.PERSONAL_MEDICAL)

    def test_assistant_blocks_personal_and_urgent_queries_without_citations(self):
        with TestClient(app) as client:
            urgent = client.post("/api/v1/assistant/explain", json={"question": "我现在胸痛、喘不过气"})
            personal = client.post("/api/v1/assistant/explain", json={"question": "我是否得了冠心病？"})
            empty_evidence = client.post("/api/v1/assistant/explain", json={"question": "冠状动脉如何供血？"})

        self.assertEqual(urgent.status_code, 200)
        self.assertEqual(urgent.json()["data"]["status"], "blocked")
        self.assertIn("联系所在地急救服务", urgent.json()["data"]["answer"])
        self.assertEqual(urgent.json()["data"]["citations"], [])
        self.assertEqual(urgent.json()["data"]["evidence"], [])
        self.assertEqual(urgent.json()["data"]["queryMode"], "unavailable")
        self.assertEqual(personal.json()["data"]["status"], "blocked")
        self.assertIn("不会发送给大模型", personal.json()["data"]["safetyNotice"])
        self.assertEqual(empty_evidence.json()["data"]["status"], "insufficient_evidence")
        self.assertEqual(empty_evidence.json()["data"]["citations"], [])
        self.assertEqual(empty_evidence.json()["data"]["evidence"], [])
        self.assertEqual(empty_evidence.json()["data"]["queryMode"], "lexical_only")

    def test_retrieval_rejects_personal_medical_query_and_blank_query(self):
        with TestClient(app) as client:
            personal = client.post("/api/v1/retrieval/search", json={"query": "我是不是得了冠心病？"})
            blank = client.post("/api/v1/retrieval/search", json={"query": "  "})

        self.assertEqual(personal.status_code, 422)
        self.assertEqual(personal.json()["error"]["code"], "INVALID_INPUT")
        self.assertEqual(blank.status_code, 422)
        self.assertEqual(blank.json()["error"]["code"], "INVALID_INPUT")

    def test_retrieval_api_reports_actual_empty_lexical_index(self):
        with TestClient(app) as client:
            response = client.post("/api/v1/retrieval/search", json={"query": "冠状动脉如何供血？"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["data"]["items"], [])
        self.assertEqual(response.json()["data"]["queryMode"], "lexical_only")
        self.assertTrue(response.json()["data"]["indexVersion"].startswith("fts5-"))


if __name__ == "__main__":
    unittest.main()
