from __future__ import annotations

import os
import hashlib
import json
import sqlite3
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


class ChatStoreError(RuntimeError):
    pass


class ChatSessionNotFound(ChatStoreError):
    pass


class ChatSessionConflict(ChatStoreError):
    pass


class ChatVersionConflict(ChatStoreError):
    pass


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: datetime) -> str:
    return value.isoformat(timespec="seconds").replace("+00:00", "Z")


def _ttl_seconds() -> int:
    try:
        return min(max(int(os.getenv("CHAT_SESSION_TTL_SECONDS", "3600")), 60), 86_400)
    except ValueError:
        return 3600


@dataclass
class _ActiveTurn:
    request_id: str
    client_message_id: str
    cancel_requested: threading.Event = field(default_factory=threading.Event)
    finished: threading.Event = field(default_factory=threading.Event)


@dataclass
class _ChatSession:
    id: str
    client_id: str
    title: str
    created_at: datetime
    updated_at: datetime
    version: int = 0
    messages: list[dict[str, Any]] = field(default_factory=list)
    active_turn: _ActiveTurn | None = None
    idempotency: dict[str, dict[str, Any]] = field(default_factory=dict)


class ChatSessionStore:
    """Short-lived in-memory sessions; no user content is written to disk."""

    def __init__(self, ttl_seconds: int | None = None) -> None:
        self.ttl_seconds = ttl_seconds or _ttl_seconds()
        self._sessions: dict[str, _ChatSession] = {}
        self._lock = threading.RLock()

    def _prune(self) -> None:
        cutoff = _now() - timedelta(seconds=self.ttl_seconds)
        expired = [session_id for session_id, session in self._sessions.items() if session.updated_at < cutoff]
        for session_id in expired:
            session = self._sessions.pop(session_id)
            if session.active_turn:
                session.active_turn.cancel_requested.set()
                session.active_turn.finished.set()

    @staticmethod
    def _summary(session: _ChatSession) -> dict[str, Any]:
        return {
            "id": session.id,
            "title": session.title,
            "createdAt": _iso(session.created_at),
            "updatedAt": _iso(session.updated_at),
            "version": session.version,
            "persist": False,
        }

    @classmethod
    def _data(cls, session: _ChatSession) -> dict[str, Any]:
        return {**cls._summary(session), "messages": list(session.messages)}

    def create(self, client_id: str, title: str | None = None) -> dict[str, Any]:
        now = _now()
        with self._lock:
            self._prune()
            owned = [item for item in self._sessions.values() if item.client_id == client_id]
            if len(owned) >= 500:
                raise ChatSessionConflict("session limit reached")
            session = _ChatSession(
                id=str(uuid.uuid4()),
                client_id=client_id,
                title=(title or "新对话").strip()[:120] or "新对话",
                created_at=now,
                updated_at=now,
            )
            self._sessions[session.id] = session
            return self._data(session)

    def list(self, client_id: str) -> list[dict[str, Any]]:
        with self._lock:
            self._prune()
            sessions = [item for item in self._sessions.values() if item.client_id == client_id]
            sessions.sort(key=lambda item: item.updated_at, reverse=True)
            return [self._summary(item) for item in sessions]

    def get(self, client_id: str, session_id: str) -> dict[str, Any]:
        with self._lock:
            self._prune()
            session = self._owned(client_id, session_id)
            return self._data(session)

    def rename(self, client_id: str, session_id: str, title: str) -> dict[str, Any]:
        with self._lock:
            self._prune()
            session = self._owned(client_id, session_id)
            session.title = title.strip()[:120]
            session.updated_at = _now()
            return self._data(session)

    def delete(self, client_id: str, session_id: str) -> None:
        with self._lock:
            self._prune()
            session = self._owned(client_id, session_id)
            if session.active_turn:
                session.active_turn.cancel_requested.set()
                session.active_turn.finished.set()
            del self._sessions[session_id]

    def begin_turn(
        self,
        client_id: str,
        session_id: str,
        client_message_id: str,
        expected_version: int,
        content: str,
    ) -> dict[str, Any]:
        with self._lock:
            self._prune()
            session = self._owned(client_id, session_id)
            existing = session.idempotency.get(client_message_id)
            if existing is not None:
                content_hash = hashlib.sha256(content.strip().encode("utf-8")).hexdigest()
                if existing["contentHash"] != content_hash:
                    raise ChatSessionConflict("client message id was reused with different content")
                active = session.active_turn
                previous_assistant = existing.get("assistantMessage")
                if active is None and previous_assistant and previous_assistant.get("status") in {"failed", "cancelled"}:
                    if expected_version != session.version:
                        raise ChatVersionConflict("session version changed")
                    request_id = str(uuid.uuid4())
                    previous_assistant.update(
                        {
                            "content": "",
                            "status": "pending",
                            "intent": "pending",
                            "snapshot": None,
                            "createdAt": _iso(_now()),
                            "revision": previous_assistant.get("revision", 1) + 1,
                        }
                    )
                    for message in session.messages:
                        if message["id"] == existing["userMessageId"]:
                            message["status"] = "pending"
                            break
                    active = _ActiveTurn(request_id=request_id, client_message_id=client_message_id)
                    session.active_turn = active
                    session.version += 1
                    session.updated_at = _now()
                    existing.update(
                        {
                            "requestId": request_id,
                            "assistantMessage": previous_assistant,
                        }
                    )
                    return {
                        "duplicate": False,
                        "session": self._data(session),
                        "requestId": request_id,
                        "userMessageId": existing["userMessageId"],
                        "assistantMessageId": previous_assistant["id"],
                        "activeTurn": active,
                    }
                return {
                    "duplicate": True,
                    "session": self._data(session),
                    "requestId": existing["requestId"],
                    "userMessageId": existing["userMessageId"],
                    "assistantMessageId": previous_assistant["id"] if previous_assistant else str(uuid.uuid4()),
                    "assistantMessage": existing.get("assistantMessage"),
                    "activeTurn": active if active and active.request_id == existing["requestId"] else None,
                }
            if session.active_turn is not None:
                raise ChatSessionConflict("another turn is still running")
            if expected_version != session.version:
                raise ChatVersionConflict("session version changed")
            if len(session.messages) >= 78:
                raise ChatSessionConflict("session message limit reached")
            now = _now()
            request_id = str(uuid.uuid4())
            user_message_id = client_message_id
            user_message = {
                "id": user_message_id,
                "role": "user",
                "content": content.strip(),
                "status": "pending",
                "intent": "pending",
                "createdAt": _iso(now),
                "revision": 1,
                "snapshot": None,
            }
            assistant_message_id = str(uuid.uuid4())
            assistant_message = {
                "id": assistant_message_id,
                "role": "assistant",
                "content": "",
                "status": "pending",
                "intent": "pending",
                "createdAt": _iso(now),
                "revision": 1,
                "snapshot": None,
            }
            is_first_message = not session.messages
            session.messages.append(user_message)
            session.messages.append(assistant_message)
            if is_first_message:
                session.title = content.strip().replace("\n", " ")[:36] or "新对话"
            session.version += 1
            session.updated_at = now
            active_turn = _ActiveTurn(request_id=request_id, client_message_id=client_message_id)
            session.active_turn = active_turn
            session.idempotency[client_message_id] = {
                "requestId": request_id,
                "userMessageId": user_message_id,
                "assistantMessageId": assistant_message_id,
                "assistantMessage": assistant_message,
                "contentHash": hashlib.sha256(content.strip().encode("utf-8")).hexdigest(),
            }
            return {
                "duplicate": False,
                "session": self._data(session),
                "requestId": request_id,
                "userMessageId": user_message_id,
                "assistantMessageId": assistant_message_id,
                "activeTurn": active_turn,
            }

    def complete_turn(
        self,
        client_id: str,
        session_id: str,
        request_id: str,
        content: str,
        intent: str,
        snapshot: dict[str, Any],
        status: str = "completed",
    ) -> dict[str, Any] | None:
        with self._lock:
            session = self._sessions.get(session_id)
            if session is None or session.client_id != client_id:
                return None
            active = session.active_turn
            if active is None or active.request_id != request_id:
                return None
            now = _now()
            entry = session.idempotency[active.client_message_id]
            assistant_message = entry["assistantMessage"]
            assistant_message.update(
                {
                    "content": content,
                    "status": status,
                    "intent": intent,
                    "createdAt": _iso(now),
                    "snapshot": snapshot,
                }
            )
            for message in session.messages:
                if message["id"] == active.client_message_id:
                    message["status"] = "completed"
                    break
            session.version += 1
            session.updated_at = now
            session.active_turn = None
            active.finished.set()
            return {"session": self._data(session), "message": assistant_message}

    def update_user_intent(self, client_id: str, session_id: str, message_id: str, intent: str) -> None:
        with self._lock:
            session = self._sessions.get(session_id)
            if session is None or session.client_id != client_id:
                return
            for message in session.messages:
                if message["id"] == message_id:
                    message["intent"] = intent
                    return

    def cancel(self, client_id: str, session_id: str, request_id: str) -> bool:
        with self._lock:
            self._prune()
            session = self._owned(client_id, session_id)
            active = session.active_turn
            if active is None or active.request_id != request_id:
                return False
            active.cancel_requested.set()
            return True

    def _owned(self, client_id: str, session_id: str) -> _ChatSession:
        session = self._sessions.get(session_id)
        if session is None or session.client_id != client_id:
            raise ChatSessionNotFound("session not found")
        return session


class PersistentChatSessionStore(ChatSessionStore):
    """SQLite-backed educational conversations; caller must filter sensitive input first."""

    def __init__(self, path: str | Path) -> None:
        super().__init__()
        database = str(path)
        if database != ":memory:":
            database_path = Path(database)
            database_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            database_path.touch(mode=0o600, exist_ok=True)
            os.chmod(database, 0o600)
        self._db = sqlite3.connect(database, check_same_thread=False)
        self._db.execute("PRAGMA secure_delete=ON")
        self._db.execute("CREATE TABLE IF NOT EXISTS chat_sessions (id TEXT PRIMARY KEY, client_id TEXT NOT NULL, payload TEXT NOT NULL)")
        self._db.commit()
        for session_id, client_id, raw in self._db.execute("SELECT id, client_id, payload FROM chat_sessions"):
            data = json.loads(raw)
            messages = data["messages"]
            for message in messages:
                if message["status"] == "pending":
                    message["status"] = "cancelled"
                    if message["role"] == "assistant":
                        message["content"] = "服务重启，回答已停止。"
            by_id = {item["id"]: item for item in messages}
            idempotency = data.get("idempotency", {})
            for item in idempotency.values():
                assistant = item.get("assistantMessage")
                if assistant:
                    item["assistantMessage"] = by_id.get(assistant["id"], assistant)
            session = _ChatSession(
                id=session_id, client_id=client_id, title=data["title"],
                created_at=datetime.fromisoformat(data["createdAt"].replace("Z", "+00:00")),
                updated_at=datetime.fromisoformat(data["updatedAt"].replace("Z", "+00:00")),
                version=data["version"], messages=messages, idempotency=idempotency,
            )
            self._sessions[session_id] = session
            self._save(session)

    def close(self) -> None:
        with self._lock:
            self._db.close()

    def _prune(self) -> None:
        # Persistent conversations remain until explicitly deleted.
        pass

    @staticmethod
    def _summary(session: _ChatSession) -> dict[str, Any]:
        return {**ChatSessionStore._summary(session), "persist": True}

    def _save(self, session: _ChatSession) -> None:
        payload = {**self._data(session), "idempotency": session.idempotency}
        with self._db:
            self._db.execute(
                "INSERT INTO chat_sessions(id, client_id, payload) VALUES (?, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET client_id=excluded.client_id, payload=excluded.payload",
                (session.id, session.client_id, json.dumps(payload, ensure_ascii=False)),
            )

    def create(self, client_id: str, title: str | None = None) -> dict[str, Any]:
        with self._lock:
            result = super().create(client_id, title)
            self._save(self._owned(client_id, result["id"]))
            return result

    def rename(self, client_id: str, session_id: str, title: str) -> dict[str, Any]:
        with self._lock:
            result = super().rename(client_id, session_id, title)
            self._save(self._owned(client_id, session_id))
            return result

    def delete(self, client_id: str, session_id: str) -> None:
        with self._lock:
            self._owned(client_id, session_id)
            with self._db:
                self._db.execute("DELETE FROM chat_sessions WHERE id = ? AND client_id = ?", (session_id, client_id))
            super().delete(client_id, session_id)

    def begin_turn(self, client_id: str, session_id: str, client_message_id: str, expected_version: int, content: str) -> dict[str, Any]:
        with self._lock:
            result = super().begin_turn(client_id, session_id, client_message_id, expected_version, content)
            self._save(self._owned(client_id, session_id))
            return result

    def complete_turn(self, client_id: str, session_id: str, request_id: str, content: str, intent: str, snapshot: dict[str, Any], status: str = "completed") -> dict[str, Any] | None:
        with self._lock:
            result = super().complete_turn(client_id, session_id, request_id, content, intent, snapshot, status)
            if result is not None:
                self._save(self._owned(client_id, session_id))
            return result
