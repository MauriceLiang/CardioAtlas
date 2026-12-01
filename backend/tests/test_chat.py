from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.chat.intents import ChatIntent, classify_chat_turn
from app.main import app
from app.provider import GeneratedAnswer
from app.retrieval import RetrievalService
from app.chat.orchestrator import retrieve_evidence


CLIENT_A = "client-test-identity-00000001"
CLIENT_B = "client-test-identity-00000002"
EVIDENCE = [{
    "chunkId": "chunk.fixture",
    "sourceId": "source.fixture",
    "statementIds": ["statement.fixture"],
    "entityIds": ["anatomy.heart"],
    "title": "冠状动脉与心肌供血",
    "url": "https://example.test/coronary",
    "passage": "自动化夹具：仅供 API 流程测试，不包含医学结论。",
    "score": 1.0,
    "matchedModes": ["lexical"],
}]


class FakeRetrievalService:
    def __init__(self) -> None:
        self.calls: list[tuple[list[str], list[str] | None]] = []

    def search_many(self, queries: list[str], entity_ids: list[str] | None, top_k: int) -> dict[str, object]:
        self.calls.append((queries, entity_ids))
        return {"items": EVIDENCE, "queryMode": "lexical_only", "indexVersion": "fixture-index"}


class FakeProvider:
    enabled = True
    status = "ready"

    def __init__(self) -> None:
        self.calls: list[str] = []

    def generate(self, question, evidence, allowed_visual_actions):
        self.calls.append(question)
        return GeneratedAnswer.model_validate({
            "answer": "仅按当前测试证据整理的一般知识说明。",
            "citations": [{
                "chunkId": "chunk.fixture",
                "sourceId": "source.fixture",
                "statementIds": ["statement.fixture"],
            }],
            "relatedEntityIds": ["anatomy.heart"],
            "visualActions": [],
        })


class FakeGraphRepository:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def neighborhood_with_evidence(self, entity_id, depth, limit, graph_version):
        self.calls.append(entity_id)
        return {
            "graph": {
                "nodes": [
                    {"id": "anatomy.heart", "kind": "anatomy", "label": "心脏", "renderMode": "mesh"},
                    {"id": "condition.coronary_disease", "kind": "condition", "label": "冠心病", "renderMode": "none"},
                ],
                "edges": [{
                    "id": "relation.heart_may_present",
                    "fromId": "anatomy.heart",
                    "toId": "condition.coronary_disease",
                    "type": "MAY_PRESENT_WITH",
                    "statementId": "statement.graph",
                    "sourceIds": ["source.fixture"],
                }],
                "sources": [{
                    "id": "source.fixture",
                    "title": "测试来源",
                    "url": "https://example.test/source",
                    "licenseNote": "仅测试",
                    "checkedAt": "2026-11-30",
                }],
                "graphVersion": graph_version,
            },
            "statements": [{
                "id": "statement.graph",
                "textZh": "测试关系陈述",
                "sourceIds": ["source.fixture"],
                "revision": "fixture",
            }],
        }


def _send(client: TestClient, session_id: str, content: str, version: int, message_id: str, web_mode: bool = False):
    return client.post(
        f"/api/v1/chat/sessions/{session_id}/messages",
        headers={"X-Chat-Client": CLIENT_A},
        json={
            "clientMessageId": message_id,
            "content": content,
            "expectedVersion": version,
            "webMode": web_mode,
        },
    )


class ChatApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)
        self.client.__enter__()
        self.retrieval = FakeRetrievalService()
        self.provider = FakeProvider()
        self.previous_retrieval = app.state.retrieval_service
        self.previous_provider = app.state.llm_provider
        self.previous_graph = app.state.graph_repository
        app.state.retrieval_service = self.retrieval
        app.state.llm_provider = self.provider
        app.state.graph_repository = None

    def tearDown(self) -> None:
        app.state.retrieval_service = self.previous_retrieval
        app.state.llm_provider = self.previous_provider
        app.state.graph_repository = self.previous_graph
        self.client.__exit__(None, None, None)

    def create_session(self, client_id: str = CLIENT_A) -> dict:
        response = self.client.post(
            "/api/v1/chat/sessions",
            headers={"X-Chat-Client": client_id},
            json={},
        )
        self.assertEqual(response.status_code, 201, response.text)
        self.assertTrue(response.json()["meta"]["request_id"])
        return response.json()["data"]["session"]

    def test_greeting_is_direct_and_does_not_call_retrieval_or_provider(self) -> None:
        session = self.create_session()
        response = _send(self.client, session["id"], "你好", 0, "message-greeting-001")

        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn("event: accepted", response.text)
        self.assertIn("event: done", response.text)
        self.assertIn("你好！", response.text)
        self.assertEqual(self.retrieval.calls, [])
        self.assertEqual(self.provider.calls, [])

    def test_requested_web_mode_reports_disabled_provider(self) -> None:
        session = self.create_session()
        response = _send(self.client, session["id"], "冠状动脉是什么？", 0, "message-web-001", web_mode=True)

        self.assertEqual(response.status_code, 200, response.text)
        stored = self.client.get(
            f"/api/v1/chat/sessions/{session['id']}",
            headers={"X-Chat-Client": CLIENT_A},
        ).json()["data"]["session"]
        self.assertIn("在线检索当前不可用", stored["messages"][-1]["snapshot"]["safetyNotice"])
        self.assertEqual(len(self.retrieval.calls), 1)

    def test_first_message_sets_server_side_session_title(self) -> None:
        session = self.create_session()
        _send(self.client, session["id"], "心脏有几个腔室？", 0, "message-title-001")

        listed = self.client.get(
            "/api/v1/chat/sessions",
            headers={"X-Chat-Client": CLIENT_A},
        ).json()["data"]["sessions"]
        self.assertEqual(listed[0]["title"], "心脏有几个腔室？")

    def test_multi_turn_follow_up_rewrites_using_prior_evidence(self) -> None:
        session = self.create_session()
        first = _send(self.client, session["id"], "冠状动脉是什么？", 0, "message-first-001")
        self.assertEqual(first.status_code, 200, first.text)
        second = _send(
            self.client,
            session["id"],
            "那它为什么会导致胸痛？",
            2,
            "message-second-001",
        )

        self.assertEqual(second.status_code, 200, second.text)
        self.assertEqual(self.retrieval.calls[0][0], ["冠状动脉是什么？"])
        self.assertEqual(len(self.retrieval.calls[1][0]), 2)
        self.assertIn("冠状动脉与心肌供血", self.retrieval.calls[1][0][1])
        self.assertIsNone(self.retrieval.calls[1][1])
        self.assertIn("已核验的前文主题", self.provider.calls[-1])
        stored = self.client.get(
            f"/api/v1/chat/sessions/{session['id']}",
            headers={"X-Chat-Client": CLIENT_A},
        ).json()["data"]["session"]
        self.assertEqual(len(stored["messages"]), 4)
        self.assertEqual(stored["version"], 4)

    def test_real_course_follow_up_retrieves_evidence_outside_prior_entity_set(self) -> None:
        root = Path(__file__).resolve().parents[2]
        with patch.dict("os.environ", {"CARDIOATLAS_DEMO_MODE": "true", "VECTOR_SEARCH_ENABLED": "false"}):
            with TemporaryDirectory(prefix="cardioatlas-chat-followup-") as temp:
                service = RetrievalService(
                    root / "data" / "knowledge_chunks.jsonl",
                    root / "data" / "seeds" / "sources.jsonl",
                    Path(temp) / "index.sqlite3",
                )
                first = "心脏有哪四个腔？"
                first_classification = classify_chat_turn(first)
                first_snapshot, _, _ = retrieve_evidence(first, first_classification, [], service)
                history = [
                    {"role": "user", "content": first},
                    {"role": "assistant", "content": first_snapshot["answer"], "snapshot": first_snapshot},
                    {"role": "user", "content": "那血液怎么流动？"},
                ]
                followup = "那血液怎么流动？"
                classification = classify_chat_turn(followup, history)
                snapshot, _, personal = retrieve_evidence(followup, classification, history, service)

        self.assertFalse(personal)
        self.assertEqual(snapshot["status"], "degraded")
        self.assertTrue(snapshot["evidence"])
        self.assertTrue(any("blood" in item["title"].casefold() or "供血" in item["title"] or "血流" in item["title"] for item in snapshot["evidence"]))

    def test_urgent_turn_precedes_retrieval_and_provider(self) -> None:
        session = self.create_session()
        response = _send(self.client, session["id"], "妈妈刚晕倒，叫不醒", 0, "message-urgent-001")

        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn("急救服务", response.text)
        self.assertEqual(self.retrieval.calls, [])
        self.assertEqual(self.provider.calls, [])
        self.assertEqual(classify_chat_turn("胸口像压了东西，还在出冷汗").intent, ChatIntent.URGENT)

    def test_intents_distinguish_greetings_negation_history_and_simulated_cases(self) -> None:
        self.assertEqual(classify_chat_turn("你好").intent, ChatIntent.GREETING)
        self.assertEqual(classify_chat_turn("它是什么？").intent, ChatIntent.UNCLEAR)
        self.assertEqual(classify_chat_turn("我没有胸痛，想学习冠心病").intent, ChatIntent.MEDICAL_EDUCATION)
        self.assertEqual(classify_chat_turn("什么是胸痛？").intent, ChatIntent.MEDICAL_EDUCATION)
        self.assertEqual(
            classify_chat_turn("刚才胸痛，现在缓解了").intent,
            ChatIntent.SYMPTOM_INFORMATION,
        )
        self.assertEqual(
            classify_chat_turn("过去偶尔心悸，想了解检查有哪些").intent,
            ChatIntent.SYMPTOM_INFORMATION,
        )
        self.assertEqual(
            classify_chat_turn("虚拟教学病例：活动相关胸部不适").intent,
            ChatIntent.SIMULATED_CASE,
        )
        self.assertEqual(
            classify_chat_turn("虚拟教学病例：患者现在胸痛，呼吸困难").intent,
            ChatIntent.URGENT,
        )

    def test_personal_symptom_turn_uses_local_excerpt_without_external_provider(self) -> None:
        session = self.create_session()
        response = _send(
            self.client,
            session["id"],
            "我最近偶尔心悸，想了解检查有哪些",
            0,
            "message-symptom-001",
        )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn("一般资料摘录", response.text)
        self.assertEqual(self.retrieval.calls[0][0], ["偶尔心悸，想了解检查有哪些"])
        self.assertEqual(self.provider.calls, [])

    def test_graph_relation_is_returned_only_with_chunk_backed_evidence(self) -> None:
        session = self.create_session()
        graph = FakeGraphRepository()
        app.state.graph_repository = graph
        self.retrieval.approved_chunks = [SimpleNamespace(
            chunkId="chunk.graph",
            sourceId="source.fixture",
            title="图谱关系的来源摘录",
            url="https://example.test/source",
            textZh="仅供自动化测试的来源摘录。",
            statementIds=["statement.graph"],
            entityIds=["anatomy.heart", "condition.coronary_disease"],
        )]
        self.provider.enabled = False

        response = _send(self.client, session["id"], "冠状动脉是什么？", 0, "message-graph-001")

        self.assertEqual(response.status_code, 200, response.text)
        stored = self.client.get(
            f"/api/v1/chat/sessions/{session['id']}",
            headers={"X-Chat-Client": CLIENT_A},
        ).json()["data"]["session"]
        assistant = stored["messages"][-1]
        self.assertEqual(assistant["snapshot"]["subgraph"]["edges"][0]["statementId"], "statement.graph")
        self.assertIn("graph", assistant["snapshot"]["evidence"][-1]["matchedModes"])
        self.assertIn("chunk.graph", {item["chunkId"] for item in assistant["snapshot"]["citations"]})
        self.assertTrue(graph.calls)

    def test_personal_symptom_turn_skips_graph_retrieval(self) -> None:
        session = self.create_session()
        graph = FakeGraphRepository()
        app.state.graph_repository = graph

        response = _send(self.client, session["id"], "我最近偶尔心悸，想了解检查有哪些", 0, "message-personal-graph-001")

        self.assertEqual(response.status_code, 200, response.text)
        stored = self.client.get(
            f"/api/v1/chat/sessions/{session['id']}",
            headers={"X-Chat-Client": CLIENT_A},
        ).json()["data"]["session"]
        self.assertIsNone(stored["messages"][-1]["snapshot"]["subgraph"])
        self.assertEqual(graph.calls, [])

    def test_session_credentials_and_versions_are_enforced(self) -> None:
        session = self.create_session()
        other_client = self.client.get(
            f"/api/v1/chat/sessions/{session['id']}",
            headers={"X-Chat-Client": CLIENT_B},
        )
        self.assertEqual(other_client.status_code, 404)

        response = _send(self.client, session["id"], "你好", 3, "message-stale-001")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "CONFLICT")

    def test_client_message_id_is_idempotent_and_content_bound(self) -> None:
        session = self.create_session()
        first = _send(self.client, session["id"], "冠状动脉是什么？", 0, "message-idempotent-001")
        replay = _send(self.client, session["id"], "冠状动脉是什么？", 0, "message-idempotent-001")
        changed = _send(self.client, session["id"], "心脏有几个腔？", 0, "message-idempotent-001")

        self.assertEqual(first.status_code, 200)
        self.assertEqual(replay.status_code, 200)
        self.assertEqual(changed.status_code, 409)
        self.assertEqual(len(self.retrieval.calls), 1)
        stored = self.client.get(
            f"/api/v1/chat/sessions/{session['id']}",
            headers={"X-Chat-Client": CLIENT_A},
        ).json()["data"]["session"]
        self.assertEqual(len(stored["messages"]), 2)

    def test_delete_clears_ephemeral_session(self) -> None:
        session = self.create_session()
        response = self.client.delete(
            f"/api/v1/chat/sessions/{session['id']}",
            headers={"X-Chat-Client": CLIENT_A},
        )
        read_after_delete = self.client.get(
            f"/api/v1/chat/sessions/{session['id']}",
            headers={"X-Chat-Client": CLIENT_A},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["data"]["deleted"], True)
        self.assertEqual(read_after_delete.status_code, 404)

    def test_failed_turn_can_be_retried_without_duplicating_user_message(self) -> None:
        class BrokenRetrieval:
            def search_many(self, *_: object, **__: object) -> dict[str, object]:
                raise RuntimeError("fixture failure")

        session = self.create_session()
        app.state.retrieval_service = BrokenRetrieval()
        failed = _send(self.client, session["id"], "冠状动脉是什么？", 0, "message-retry-001")
        self.assertIn("event: error", failed.text)

        after_failure = self.client.get(
            f"/api/v1/chat/sessions/{session['id']}",
            headers={"X-Chat-Client": CLIENT_A},
        ).json()["data"]["session"]
        assistant_before = after_failure["messages"][1]
        self.assertEqual(assistant_before["status"], "failed")
        app.state.retrieval_service = self.retrieval

        retried = _send(
            self.client,
            session["id"],
            "冠状动脉是什么？",
            after_failure["version"],
            "message-retry-001",
        )
        latest = self.client.get(
            f"/api/v1/chat/sessions/{session['id']}",
            headers={"X-Chat-Client": CLIENT_A},
        ).json()["data"]["session"]

        self.assertEqual(retried.status_code, 200, retried.text)
        self.assertIn("event: done", retried.text)
        self.assertEqual(len(latest["messages"]), 2)
        self.assertEqual(latest["messages"][1]["id"], assistant_before["id"])
        self.assertEqual(latest["messages"][1]["revision"], 2)
        self.assertEqual(latest["messages"][1]["status"], "completed")

    def test_cancel_endpoint_sets_the_active_turn_signal(self) -> None:
        session = self.create_session()
        turn = app.state.chat_session_store.begin_turn(
            CLIENT_A,
            session["id"],
            "message-cancel-001",
            0,
            "冠状动脉是什么？",
        )
        response = self.client.post(
            f"/api/v1/chat/sessions/{session['id']}/cancel",
            headers={"X-Chat-Client": CLIENT_A},
            json={"requestId": turn["requestId"]},
        )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(response.json()["data"]["cancelled"])
        self.assertTrue(turn["activeTurn"].cancel_requested.is_set())


if __name__ == "__main__":
    unittest.main()
