from __future__ import annotations

import hashlib
import json
import math
import os
import socket
import sqlite3
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Protocol

class EmbeddingUnavailable(RuntimeError):
    pass


class EmbeddingClient(Protocol):
    model: str
    status: str

    def embed(self, texts: list[str]) -> list[list[float]]: ...


@dataclass(frozen=True)
class EmbeddingSettings:
    enabled: bool
    api_key: str
    base_url: str
    model: str
    timeout_seconds: float = 12.0
    max_retries: int = 1

    @property
    def status(self) -> str:
        if not self.enabled:
            return "not_configured"
        if not self.api_key or not self.base_url or not self.model:
            return "misconfigured"
        if not self.base_url.startswith(("https://", "http://")):
            return "misconfigured"
        return "ready"


def embedding_settings_from_env() -> EmbeddingSettings:
    enabled = os.getenv("VECTOR_SEARCH_ENABLED", "false").strip().casefold() in {"1", "true", "yes", "on"}
    try:
        timeout = min(max(float(os.getenv("EMBEDDING_TIMEOUT_SECONDS", "12")), 1.0), 30.0)
    except ValueError:
        timeout = 12.0
    try:
        retries = min(max(int(os.getenv("EMBEDDING_MAX_RETRIES", "1")), 0), 2)
    except ValueError:
        retries = 1
    return EmbeddingSettings(
        enabled=enabled,
        api_key=os.getenv("EMBEDDING_API_KEY", "").strip(),
        base_url=os.getenv("EMBEDDING_BASE_URL", "https://api.openai.com/v1").strip().rstrip("/"),
        model=os.getenv("EMBEDDING_MODEL", "").strip(),
        timeout_seconds=timeout,
        max_retries=retries,
    )


class OpenAICompatibleEmbeddingClient:
    def __init__(self, settings: EmbeddingSettings) -> None:
        self.settings = settings
        self.model = settings.model

    @property
    def status(self) -> str:
        return self.settings.status

    def embed(self, texts: list[str]) -> list[list[float]]:
        if self.settings.status != "ready":
            raise EmbeddingUnavailable("embedding service is not configured")
        if not texts:
            return []
        request = urllib.request.Request(
            f"{self.settings.base_url}/embeddings",
            data=json.dumps({"model": self.model, "input": texts, "encoding_format": "float"}, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.settings.api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )
        response_body: bytes | None = None
        for attempt in range(self.settings.max_retries + 1):
            try:
                with urllib.request.urlopen(request, timeout=self.settings.timeout_seconds) as response:
                    response_body = response.read(4_000_000)
                break
            except urllib.error.HTTPError as exc:
                if exc.code in {408, 429, 500, 502, 503, 504} and attempt < self.settings.max_retries:
                    time.sleep(min(0.2 * (2**attempt), 0.8))
                    continue
                raise EmbeddingUnavailable(f"embedding service returned HTTP {exc.code}") from None
            except (urllib.error.URLError, TimeoutError, socket.timeout, OSError):
                if attempt < self.settings.max_retries:
                    time.sleep(min(0.2 * (2**attempt), 0.8))
                    continue
                raise EmbeddingUnavailable("embedding request failed") from None
        if response_body is None:
            raise EmbeddingUnavailable("embedding service returned no response")
        try:
            payload = json.loads(response_body)
            vectors = [row["embedding"] for row in sorted(payload["data"], key=lambda item: item["index"])]
            if len(vectors) != len(texts):
                raise ValueError("embedding count mismatch")
            normalized: list[list[float]] = []
            for vector in vectors:
                values = [float(value) for value in vector]
                if not values or len(values) > 8192 or not all(math.isfinite(value) for value in values):
                    raise ValueError("invalid embedding vector")
                normalized.append(values)
            if len({len(vector) for vector in normalized}) > 1:
                raise ValueError("embedding dimensions do not match")
            return normalized
        except (KeyError, IndexError, TypeError, ValueError, json.JSONDecodeError):
            raise EmbeddingUnavailable("embedding service returned invalid vectors") from None


def cosine_similarity(left: list[float], right: list[float]) -> float:
    if len(left) != len(right) or not left:
        return 0.0
    dot = sum(a * b for a, b in zip(left, right, strict=True))
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return dot / (left_norm * right_norm)


def reciprocal_rank_fusion(
    lexical: list[dict[str, Any]],
    vector: list[dict[str, Any]],
    rank_constant: int = 60,
) -> list[dict[str, Any]]:
    fused: dict[str, dict[str, Any]] = {}
    for mode, rows in (("lexical", lexical), ("vector", vector)):
        for rank, row in enumerate(rows, 1):
            chunk_id = row["chunkId"]
            if chunk_id not in fused:
                fused[chunk_id] = {**row, "matchedModes": [], "_rrf": 0.0}
            fused[chunk_id]["_rrf"] += 1 / (rank_constant + rank)
            if mode not in fused[chunk_id]["matchedModes"]:
                fused[chunk_id]["matchedModes"].append(mode)
    result = sorted(fused.values(), key=lambda row: (-row["_rrf"], row["chunkId"]))
    for row in result:
        row["score"] = round(row.pop("_rrf"), 6)
    return result


class SQLiteVectorIndex:
    """Exact cosine search for the small approved teaching corpus; no draft data is indexed."""

    def __init__(self, database_path: Any, lexical_version: str, client: EmbeddingClient) -> None:
        self.database_path = database_path
        self.lexical_version = lexical_version
        self.client = client

    @property
    def status(self) -> str:
        if self.client.status != "ready":
            return self.client.status
        try:
            with sqlite3.connect(self.database_path) as connection:
                model = connection.execute("SELECT value FROM index_metadata WHERE key='vector_model'").fetchone()
                version = connection.execute("SELECT value FROM index_metadata WHERE key='vector_index_version'").fetchone()
                count = connection.execute("SELECT COUNT(*) FROM evidence_vectors").fetchone()
            if not model or model[0] != self.client.model or not version or not count or count[0] == 0:
                return "not_indexed"
            if version[0] != self.lexical_version:
                return "stale"
            return "ready"
        except sqlite3.Error:
            return "not_indexed"

    def rebuild(self, chunks: list[Any]) -> dict[str, Any]:
        if self.client.status != "ready":
            raise EmbeddingUnavailable("set VECTOR_SEARCH_ENABLED, EMBEDDING_API_KEY and EMBEDDING_MODEL first")
        texts = [f"{chunk.title}\n{chunk.textZh}" for chunk in chunks]
        vectors = self.client.embed(texts)
        if len(vectors) != len(chunks):
            raise EmbeddingUnavailable("embedding count does not match approved chunk count")
        digest = hashlib.sha256()
        digest.update(self.lexical_version.encode("utf-8"))
        digest.update(self.client.model.encode("utf-8"))
        with sqlite3.connect(self.database_path) as connection:
            connection.execute("CREATE TABLE IF NOT EXISTS evidence_vectors (chunk_id TEXT PRIMARY KEY, vector_json TEXT NOT NULL)")
            connection.execute("CREATE TABLE IF NOT EXISTS index_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("DELETE FROM evidence_vectors")
            for chunk, vector in zip(chunks, vectors, strict=True):
                digest.update(chunk.chunkId.encode("utf-8"))
                connection.execute(
                    "INSERT INTO evidence_vectors(chunk_id, vector_json) VALUES (?, ?)",
                    (chunk.chunkId, json.dumps(vector, separators=(",", ":"))),
                )
            version = "sqlite-vector-" + digest.hexdigest()[:16]
            connection.executemany(
                "INSERT INTO index_metadata(key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                [("vector_index_version", self.lexical_version), ("vector_model", self.client.model), ("vector_build_id", version)],
            )
        return {"vectorVersion": version, "model": self.client.model, "approvedChunkCount": len(chunks)}

    def search(
        self,
        query: str,
        top_k: int,
        entity_ids: list[str] | None = None,
        minimum_score: float = 0.25,
    ) -> list[dict[str, Any]]:
        if self.status != "ready":
            return []
        query_vector = self.client.embed([query])[0]
        with sqlite3.connect(self.database_path) as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                "SELECT evidence_vectors.chunk_id, evidence_vectors.vector_json, "
                "evidence_fts.source_id, evidence_fts.title, evidence_fts.url, evidence_fts.passage, "
                "evidence_fts.entity_ids, evidence_metadata.statement_ids "
                "FROM evidence_vectors JOIN evidence_fts ON evidence_fts.chunk_id=evidence_vectors.chunk_id "
                "JOIN evidence_metadata ON evidence_metadata.chunk_id=evidence_vectors.chunk_id"
            ).fetchall()
        selected: list[dict[str, Any]] = []
        wanted_entities = set(entity_ids or [])
        for row in rows:
            entity_list = [value for value in row["entity_ids"].strip("|").split("|") if value]
            if wanted_entities and not wanted_entities.issubset(set(entity_list)):
                continue
            vector = [float(value) for value in json.loads(row["vector_json"])]
            score = cosine_similarity(query_vector, vector)
            if score < minimum_score:
                continue
            selected.append({
                "chunkId": row["chunk_id"],
                "sourceId": row["source_id"],
                "title": row["title"],
                "url": row["url"],
                "passage": row["passage"],
                "entityIds": entity_list,
                "statementIds": [value for value in row["statement_ids"].strip("|").split("|") if value],
                "score": round(score, 6),
                "matchedModes": ["vector"],
            })
        return sorted(selected, key=lambda row: (-row["score"], row["chunkId"]))[:top_k]
