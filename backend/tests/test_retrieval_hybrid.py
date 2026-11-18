from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from dataclasses import dataclass
from pathlib import Path
from unittest.mock import patch

from app.vector import (
    EmbeddingSettings,
    OpenAICompatibleEmbeddingClient,
    SQLiteVectorIndex,
    cosine_similarity,
    reciprocal_rank_fusion,
)


@dataclass
class Chunk:
    chunkId: str
    title: str
    textZh: str


class FakeEmbeddingClient:
    model = "fake-embedding-v1"
    status = "ready"

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [[1.0, 0.0] if "match" in text or text == "query" else [0.0, 1.0] for text in texts]


class FakeResponse:
    def __init__(self, payload: object) -> None:
        self.body = json.dumps(payload).encode("utf-8")

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def read(self, _size: int) -> bytes:
        return self.body


class VectorRetrievalTests(unittest.TestCase):
    def test_cosine_similarity_and_reciprocal_rank_fusion(self) -> None:
        self.assertAlmostEqual(cosine_similarity([1, 0], [0.8, 0.6]), 0.8)
        lexical = [
            {"chunkId": "chunk.shared", "score": 0.9, "matchedModes": ["lexical"]},
            {"chunkId": "chunk.lexical", "score": 0.7, "matchedModes": ["lexical"]},
        ]
        vector = [
            {"chunkId": "chunk.shared", "score": 0.8, "matchedModes": ["vector"]},
            {"chunkId": "chunk.vector", "score": 0.7, "matchedModes": ["vector"]},
        ]
        fused = reciprocal_rank_fusion(lexical, vector)
        self.assertEqual(fused[0]["chunkId"], "chunk.shared")
        self.assertEqual(set(fused[0]["matchedModes"]), {"lexical", "vector"})

    def test_vector_search_joins_the_approved_lexical_catalog(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "index.sqlite3"
            lexical_version = "fts5-fixture-v1"
            with sqlite3.connect(database) as connection:
                connection.execute("CREATE VIRTUAL TABLE evidence_fts USING fts5(chunk_id UNINDEXED, source_id UNINDEXED, title, url UNINDEXED, passage, entity_ids UNINDEXED, tokens)")
                connection.execute("CREATE TABLE evidence_metadata (chunk_id TEXT PRIMARY KEY, statement_ids TEXT NOT NULL)")
                connection.execute("INSERT INTO evidence_fts VALUES (?, ?, ?, ?, ?, ?, ?)", (
                    "chunk.approved", "source.approved", "Coronary", "https://example.test/source",
                    "Approved passage", "|anatomy.heart|", "approved tokens",
                ))
                connection.execute("INSERT INTO evidence_metadata VALUES (?, ?)", ("chunk.approved", "|statement.approved|"))
            index = SQLiteVectorIndex(database, lexical_version, FakeEmbeddingClient())
            index.rebuild([
                Chunk("chunk.approved", "Coronary", "matching facts"),
                Chunk("chunk.draft", "Draft", "matching facts"),
            ])
            self.assertEqual(index.status, "ready")
            result = index.search("query", 5)
            self.assertEqual([item["chunkId"] for item in result], ["chunk.approved"])
            self.assertEqual(result[0]["matchedModes"], ["vector"])
            stale = SQLiteVectorIndex(database, "fts5-new-content", FakeEmbeddingClient())
            self.assertEqual(stale.status, "stale")

    def test_embedding_adapter_parses_ordered_vectors_without_network(self) -> None:
        settings = EmbeddingSettings(
            enabled=True,
            api_key="fixture-key",
            base_url="https://provider.invalid/v1",
            model="fixture-embedding",
            timeout_seconds=1,
            max_retries=0,
        )
        client = OpenAICompatibleEmbeddingClient(settings)
        with patch("urllib.request.urlopen", return_value=FakeResponse({"data": [
            {"index": 1, "embedding": [0.0, 1.0]},
            {"index": 0, "embedding": [1.0, 0.0]},
        ]})) as urlopen:
            vectors = client.embed(["first", "second"])
        self.assertEqual(vectors, [[1.0, 0.0], [0.0, 1.0]])
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "https://provider.invalid/v1/embeddings")
        self.assertEqual(request.get_header("Authorization"), "Bearer fixture-key")


if __name__ == "__main__":
    unittest.main()
