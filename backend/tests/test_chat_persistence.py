from __future__ import annotations

import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.chat.store import ChatSessionNotFound, PersistentChatSessionStore
from app.main import app


CLIENT = "persistent-client-identity-0000001"
OTHER = "persistent-client-identity-0000002"


class ChatPersistenceTests(unittest.TestCase):
    def test_restarts_owner_isolation_and_delete(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "chat.sqlite3"
            with patch.dict(os.environ, {"CHAT_DATABASE_PATH": str(path)}):
                with TestClient(app) as client:
                    headers = {"X-Chat-Client": CLIENT}
                    session = client.post("/api/v1/chat/sessions", headers=headers, json={}).json()["data"]["session"]
                    self.assertTrue(session["persist"])
                    response = client.post(
                        f"/api/v1/chat/sessions/{session['id']}/messages", headers=headers,
                        json={"clientMessageId": "persistent-message-0001", "content": "你好", "expectedVersion": 0, "webMode": False},
                    )
                    self.assertEqual(response.status_code, 200)
                with TestClient(app) as client:
                    restored = client.get(f"/api/v1/chat/sessions/{session['id']}", headers=headers)
                    self.assertEqual(restored.status_code, 200)
                    self.assertEqual(restored.json()["data"]["session"]["messages"][0]["content"], "你好")
                    self.assertEqual(client.get(f"/api/v1/chat/sessions/{session['id']}", headers={"X-Chat-Client": OTHER}).status_code, 404)
                    self.assertEqual(client.delete(f"/api/v1/chat/sessions/{session['id']}", headers=headers).status_code, 200)
                with TestClient(app) as client:
                    self.assertEqual(client.get(f"/api/v1/chat/sessions/{session['id']}", headers=headers).status_code, 404)
                    self.assertEqual(client.get("/api/v1/chat/sessions", headers=headers).json()["data"]["sessions"], [])
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_personal_input_is_saved_deidentified_but_not_accepted_as_title(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "chat.sqlite3"
            with patch.dict(os.environ, {"CHAT_DATABASE_PATH": str(path)}), TestClient(app) as client:
                headers = {"X-Chat-Client": CLIENT}
                session = client.post("/api/v1/chat/sessions", headers=headers, json={}).json()["data"]["session"]
                personal = "我最近偶尔心悸，想了解检查有哪些"
                response = client.post(
                    f"/api/v1/chat/sessions/{session['id']}/messages", headers=headers,
                    json={"clientMessageId": "personal-message-0001", "content": personal, "expectedVersion": 0, "webMode": False},
                )
                self.assertEqual(response.status_code, 200, response.text)
                self.assertIn('"status":"completed"', response.text)
                self.assertEqual(client.patch(f"/api/v1/chat/sessions/{session['id']}", headers=headers, json={"title": personal}).status_code, 422)
                stored = client.get(f"/api/v1/chat/sessions/{session['id']}", headers=headers).json()["data"]["session"]
                self.assertEqual(stored["messages"][0]["content"], personal)
                self.assertIn(personal.encode(), path.read_bytes())

                identifier = "心电图报告发到 13800138000，怎么看？"
                version = client.get(f"/api/v1/chat/sessions/{session['id']}", headers=headers).json()["data"]["session"]["version"]
                client.post(
                    f"/api/v1/chat/sessions/{session['id']}/messages", headers=headers,
                    json={"clientMessageId": "ident-message-0001", "content": identifier, "expectedVersion": version, "webMode": False},
                )
                stored = client.get(f"/api/v1/chat/sessions/{session['id']}", headers=headers).json()["data"]["session"]
                self.assertIn("[已移除]", stored["messages"][2]["content"])
                self.assertNotIn(b"13800138000", path.read_bytes())

    def test_restart_cancels_pending_and_delete_active_turn(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "chat.sqlite3"
            store = PersistentChatSessionStore(path)
            session = store.create(CLIENT)
            turn = store.begin_turn(CLIENT, session["id"], "message-pending-0001", 0, "心脏结构")
            store.close()
            store = PersistentChatSessionStore(path)
            self.assertEqual(store.get(CLIENT, session["id"])["messages"][-1]["status"], "cancelled")
            retry = store.begin_turn(CLIENT, session["id"], "message-pending-0001", 1, "心脏结构")
            store.delete(CLIENT, session["id"])
            self.assertTrue(retry["activeTurn"].cancel_requested.is_set())
            self.assertIsNone(store.complete_turn(CLIENT, session["id"], retry["requestId"], "答案", "medical_education", {}))
            store.close()
            store = PersistentChatSessionStore(path)
            with self.assertRaises(ChatSessionNotFound):
                store.get(CLIENT, session["id"])
            store.close()


if __name__ == "__main__":
    unittest.main()
