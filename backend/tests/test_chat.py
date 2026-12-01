from __future__ import annotations

import asyncio
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.chat.intents import ChatClassification, ChatIntent, classify_chat_turn
from app.main import app, _stream_chat_turn
from app.provider import GeneratedAnswer, GeneratedAnswerPart
from app.retrieval import RetrievalService
from app.chat.orchestrator import _personal_summary, answer_clarification, answer_early, retrieve_evidence
from app.chat.store import ChatSessionStore
from app.contracts import ChatTurnRequest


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
        self.invalid_final = False

    def generate(self, question, evidence, allowed_visual_actions):
        self.calls.append(question)
        return GeneratedAnswer.model_validate({
            "answer": "仅按当前测试证据整理的一般知识说明。实时输出会随上游模型分段到达。",
            "citations": [{
                "chunkId": "chunk.fixture",
                "sourceId": "source.fixture",
                "statementIds": ["statement.fixture"],
            }],
            "relatedEntityIds": ["anatomy.heart"],
            "visualActions": [],
        })

    async def generate_stream_async(self, question, evidence, allowed_visual_actions, on_answer_part):
        generated = self.generate(question, evidence, allowed_visual_actions)
        citation = generated.citations[0]
        await on_answer_part(GeneratedAnswerPart(
            text="仅按当前测试证据整理的一般知识说明。",
            citations=[citation],
        ))
        await asyncio.sleep(0.02)
        await on_answer_part(GeneratedAnswerPart(
            text="实时输出会随上游模型分段到达。",
            citations=[citation],
        ))
        if self.invalid_final:
            return generated.model_copy(update={
                "citations": [citation.model_copy(update={"sourceId": "source.unapproved"})],
            })
        return generated


class FakeClarificationProvider(FakeProvider):
    def __init__(self, questions: list[str], ack: str = "心脏不舒服") -> None:
        super().__init__()
        self.questions = questions
        self.ack = ack
        self.clarify_calls: list[str] = []

    async def clarify_async(self, description, answered_fields):
        self.clarify_calls.append(description)
        return SimpleNamespace(questions=self.questions, ack=self.ack)


class FakeStreamingClarificationProvider(FakeClarificationProvider):
    async def clarify_stream_async(self, description, answered_fields, on_question):
        for line in self.questions:
            await on_question(line)
        return list(self.questions)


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
        self.chat_env = patch.dict("os.environ", {"CHAT_DATABASE_PATH": ":memory:"})
        self.chat_env.start()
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
        self.chat_env.stop()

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
        self.assertEqual(response.text.count("event: delta"), 1, "fixed emergency guidance should be emitted immediately")
        self.assertEqual(self.retrieval.calls, [])
        self.assertEqual(self.provider.calls, [])
        self.assertEqual(classify_chat_turn("胸口像压了东西，还在出冷汗").intent, ChatIntent.URGENT)

    def test_validated_answer_streams_as_model_parts_arrive(self) -> None:
        session = self.create_session()
        response = _send(self.client, session["id"], "心脏有哪些结构？", 0, "message-stream-001")

        self.assertEqual(response.status_code, 200, response.text)
        blocks = [block for block in response.text.split("\n\n") if block.strip()]
        events = []
        for block in blocks:
            event_name = next((line.removeprefix("event: ") for line in block.splitlines() if line.startswith("event: ")), "")
            data_line = next((line.removeprefix("data: ") for line in block.splitlines() if line.startswith("data: ")), "{}")
            events.append((event_name, json.loads(data_line)))

        names = [name for name, _ in events]
        delta_text = "".join(data.get("text", "") for name, data in events if name == "delta")
        stored = self.client.get(
            f"/api/v1/chat/sessions/{session['id']}",
            headers={"X-Chat-Client": CLIENT_A},
        ).json()["data"]["session"]["messages"][-1]
        deltas = [data["text"] for name, data in events if name == "delta"]
        self.assertEqual(deltas, ["仅按当前测试证据整理的一般知识说明。", "实时输出会随上游模型分段到达。"])
        self.assertLess(names.index("delta"), names.index("evidence"))
        self.assertLess(names.index("delta"), names.index("done"))
        self.assertEqual(delta_text, stored["content"])
        self.assertEqual(names[-1], "done")

    def test_first_sse_delta_arrives_before_provider_finishes(self) -> None:
        async def run() -> None:
            waiting = asyncio.Event()
            release = asyncio.Event()
            provider = self.provider
            generated = provider.generate("问题", EVIDENCE, [])

            async def gated_stream(question, evidence, actions, on_part):
                await on_part(GeneratedAnswerPart(text="仅按当前测试证据整理的一般知识说明。", citations=generated.citations))
                waiting.set()
                await release.wait()
                await on_part(GeneratedAnswerPart(text="实时输出会随上游模型分段到达。", citations=generated.citations))
                return generated

            provider.generate_stream_async = gated_stream
            store = ChatSessionStore()
            session = store.create(CLIENT_A)
            payload = ChatTurnRequest(clientMessageId="message-live-timing", content="心脏有哪些结构？", expectedVersion=0, webMode=False)
            turn = store.begin_turn(CLIENT_A, session["id"], payload.clientMessageId, 0, payload.content)

            class Request:
                app = SimpleNamespace(state=SimpleNamespace(retrieval_service=FakeRetrievalService(), graph_repository=None, llm_provider=provider))

                async def is_disconnected(self):
                    return False

            stream = _stream_chat_turn(Request(), store, CLIENT_A, session["id"], payload, turn)
            first_delta = None
            try:
                async for item in stream:
                    if item.startswith("event: delta"):
                        first_delta = item
                        break
                self.assertTrue(waiting.is_set())
                self.assertFalse(release.is_set())
                self.assertIn("仅按当前测试证据", first_delta or "")
                release.set()
                remaining = [item async for item in stream]
                self.assertTrue(any(item.startswith("event: done") for item in remaining))
            finally:
                release.set()
                await stream.aclose()

        asyncio.run(run())

    def test_partial_stream_is_replaced_when_final_validation_fails(self) -> None:
        session = self.create_session()
        self.provider.invalid_final = True
        response = _send(self.client, session["id"], "心脏有哪些结构？", 0, "message-invalid-stream-001")

        self.assertEqual(response.status_code, 200, response.text)
        blocks = [block for block in response.text.split("\n\n") if block.strip()]
        events = []
        for block in blocks:
            name = next((line.removeprefix("event: ") for line in block.splitlines() if line.startswith("event: ")), "")
            data = next((line.removeprefix("data: ") for line in block.splitlines() if line.startswith("data: ")), "{}")
            events.append((name, json.loads(data)))
        names = [name for name, _ in events]
        self.assertIn("reset", names)
        self.assertLess(names.index("delta"), names.index("reset"))
        self.assertGreater(names.index("delta", names.index("reset")), names.index("reset"))
        stored = self.client.get(
            f"/api/v1/chat/sessions/{session['id']}",
            headers={"X-Chat-Client": CLIENT_A},
        ).json()["data"]["session"]["messages"][-1]
        self.assertEqual(
            stored["content"],
            "本轮未获得通过校验的模型回答；以下仅列出本次检索命中的教学资料摘录，系统没有扩展医学结论。",
        )
        self.assertEqual(stored["snapshot"]["answerMode"], "excerpt")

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

    def test_personal_symptom_turn_is_saved_deidentified_and_uses_local_retrieval(self) -> None:
        session = self.create_session()
        response = _send(
            self.client,
            session["id"],
            "我最近偶尔心悸，想了解检查有哪些",
            0,
            "message-symptom-001",
        )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn("不是对你个人病情的判断", response.text)
        self.assertNotEqual(self.retrieval.calls, [])
        self.assertEqual(self.provider.calls, [])
        session_data = self.client.get(f"/api/v1/chat/sessions/{session['id']}", headers={"X-Chat-Client": CLIENT_A}).json()["data"]["session"]
        self.assertEqual(session_data["messages"][0]["content"], "我最近偶尔心悸，想了解检查有哪些")

    def test_vague_personal_symptom_gets_clarification_and_is_saved(self) -> None:
        session = self.create_session()
        response = _send(self.client, session["id"], "我心脏疼", 0, "message-clarify-001")

        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn("我还需要确认几个细节", response.text)
        self.assertIn('"answerMode":"clarification"', response.text)
        self.assertEqual(self.retrieval.calls, [])
        self.assertEqual(self.provider.calls, [])
        session_data = self.client.get(f"/api/v1/chat/sessions/{session['id']}", headers={"X-Chat-Client": CLIENT_A}).json()["data"]["session"]
        self.assertEqual(session_data["messages"][0]["content"], "我心脏疼")

    def test_direct_identifiers_are_redacted_before_storage(self) -> None:
        session = self.create_session()
        response = _send(self.client, session["id"], "心电图报告发到 13800138000，怎么看？", 0, "message-ident-001")

        self.assertEqual(response.status_code, 200, response.text)
        session_data = self.client.get(f"/api/v1/chat/sessions/{session['id']}", headers={"X-Chat-Client": CLIENT_A}).json()["data"]["session"]
        stored = session_data["messages"][0]["content"]
        self.assertNotIn("13800138000", stored)
        self.assertIn("[已移除]", stored)

    def test_vague_symptom_classification_and_clarification_snapshot(self) -> None:
        classification = classify_chat_turn("我心脏疼")
        self.assertEqual(classification.intent, ChatIntent.SYMPTOM_INFORMATION)
        self.assertTrue(classification.needs_clarification)
        self.assertIsNone(answer_early(classification))
        snapshot = asyncio.run(answer_clarification(classification, "我心脏疼"))
        self.assertEqual(snapshot["answerMode"], "clarification")
        self.assertEqual(snapshot["evidence"], [])
        self.assertEqual(snapshot["visualActions"], [])
        self.assertEqual(snapshot["relatedEntityIds"], [])
        self.assertIn("现在正在发生", snapshot["answer"])
        self.assertIn("所在地急救服务", snapshot["answer"])

    def test_vague_heart_discomfort_gets_model_written_questions(self) -> None:
        classification = classify_chat_turn("我心脏难受")
        self.assertEqual(classification.intent, ChatIntent.SYMPTOM_INFORMATION)
        self.assertTrue(classification.needs_clarification)
        provider = FakeClarificationProvider(["是持续性的还是阵发性的？", "有没有放射到左臂或下颌？"])

        snapshot = asyncio.run(answer_clarification(classification, "我心脏难受", provider))

        self.assertEqual(snapshot["answerMode"], "clarification")
        self.assertIn("是持续性的还是阵发性的？", snapshot["answer"])
        self.assertIn("心脏不舒服", snapshot["answer"])
        self.assertEqual(provider.clarify_calls, ["我心脏难受"])

    def test_invalid_model_questions_fall_back_to_local_bank(self) -> None:
        classification = classify_chat_turn("我心脏难受")
        provider = FakeClarificationProvider(["你可能得了冠心病？"])

        snapshot = asyncio.run(answer_clarification(classification, "我心脏难受", provider))

        self.assertNotIn("冠心病", snapshot["answer"])
        self.assertIn("现在正在发生", snapshot["answer"])

    def test_clarification_streams_each_validated_question(self) -> None:
        classification = classify_chat_turn("我心脏难受")
        provider = FakeStreamingClarificationProvider([
            "1. 这种难受持续多久了？",
            "2. 活动时会加重吗？",
            "你可能得了冠心病？",
        ])
        chunks: list[str] = []

        async def collect(text: str) -> None:
            chunks.append(text)

        snapshot = asyncio.run(answer_clarification(classification, "我心脏难受", provider, collect))

        self.assertGreaterEqual(len(chunks), 4)
        self.assertEqual("".join(chunks), snapshot["answer"])
        self.assertIn("1. 这种难受持续多久了？", snapshot["answer"])
        self.assertIn("2. 活动时会加重吗？", snapshot["answer"])
        self.assertNotIn("冠心病", snapshot["answer"])
        self.assertIn("所在地急救服务", snapshot["answer"])

    def test_red_flag_followup_keeps_narrowing_instead_of_blocking(self) -> None:
        history = [
            {"role": "user", "content": "我心脏难受"},
            {"role": "assistant", "content": "追问", "snapshot": {"answerMode": "clarification"}},
        ]
        classification = classify_chat_turn("1.压迫 2.持续了3天了 3.伴随呼吸困难", history)

        self.assertEqual(classification.intent, ChatIntent.SYMPTOM_INFORMATION)
        self.assertTrue(classification.red_flag)
        self.assertTrue(classification.needs_clarification)

    def test_red_flag_followup_with_explicit_now_is_urgent(self) -> None:
        history = [
            {"role": "user", "content": "我心脏难受"},
            {"role": "assistant", "content": "追问", "snapshot": {"answerMode": "clarification"}},
        ]
        classification = classify_chat_turn("现在呼吸困难", history)

        self.assertEqual(classification.intent, ChatIntent.URGENT)

    def test_red_flag_summary_ends_with_warm_reminder(self) -> None:
        classification = ChatClassification(
            ChatIntent.SYMPTOM_INFORMATION,
            symptom_description="心脏难受；持续3天；伴随呼吸困难",
            red_flag=True,
        )
        text = _personal_summary(classification, EVIDENCE)

        self.assertIn("不是对你个人病情的判断", text)
        self.assertTrue(text.rstrip().endswith("请立即联系所在地急救服务。"))
        self.assertIn("温馨提示", text)

    def test_messy_clarification_answers_do_not_loop(self) -> None:
        history = [
            {"role": "user", "content": "我心脏难受"},
            {"role": "assistant", "content": "追问", "snapshot": {"answerMode": "clarification"}},
        ]
        for answer in ["不知道", "没有", "严重吗"]:
            classification = classify_chat_turn(answer, history)
            self.assertEqual(classification.intent, ChatIntent.SYMPTOM_INFORMATION)
            self.assertFalse(classification.needs_clarification, answer)

    def test_already_asked_fields_are_not_repeated(self) -> None:
        history = [
            {"role": "user", "content": "我心脏难受"},
            {
                "role": "assistant",
                "content": "1. 什么时候开始的？\n2. 位置在哪里？会不会放射？\n3. 活动还是休息时加重？\n4. 有没有伴随冷汗或呼吸困难？",
                "snapshot": {"answerMode": "clarification"},
            },
        ]
        classification = classify_chat_turn("就是不舒服", history)

        self.assertEqual(classification.intent, ChatIntent.SYMPTOM_INFORMATION)
        self.assertFalse(classification.needs_clarification)

    def test_summary_ignores_negated_symptoms(self) -> None:
        classification = ChatClassification(
            ChatIntent.SYMPTOM_INFORMATION,
            symptom_description="胸口压迫，没有冷汗，没有晕厥",
        )
        text = _personal_summary(classification, EVIDENCE)

        self.assertIn("压迫感", text)
        self.assertNotIn("伴出汗", text)
        self.assertNotIn("伴头晕", text)

    def test_clarification_stops_after_three_rounds(self) -> None:
        history = [
            {"role": "user", "content": "我心脏难受"},
            {"role": "assistant", "content": "追问一", "snapshot": {"answerMode": "clarification"}},
            {"role": "user", "content": "就是闷闷的"},
            {"role": "assistant", "content": "追问二", "snapshot": {"answerMode": "clarification"}},
            {"role": "user", "content": "有时候还气短"},
            {"role": "assistant", "content": "追问三", "snapshot": {"answerMode": "clarification"}},
        ]
        classification = classify_chat_turn("走快了会加重", history)

        self.assertEqual(classification.intent, ChatIntent.SYMPTOM_INFORMATION)
        self.assertFalse(classification.needs_clarification)
        self.assertIn("我心脏难受", classification.symptom_description)
        self.assertEqual(classification.clarification_rounds, 3)

    def test_clarification_followup_becomes_local_symptom_information(self) -> None:
        history = [
            {"role": "user", "content": "我心脏疼"},
            {"role": "assistant", "content": "需要补充信息", "snapshot": {"answerMode": "clarification"}},
        ]
        classification = classify_chat_turn("昨天开始的，活动时加重，没有冷汗", history)
        self.assertEqual(classification.intent, ChatIntent.SYMPTOM_INFORMATION)
        self.assertFalse(classification.needs_clarification)

    def test_current_heart_pain_remains_urgent(self) -> None:
        classification = classify_chat_turn("我现在心脏疼还出冷汗")
        self.assertEqual(classification.intent, ChatIntent.URGENT)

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
