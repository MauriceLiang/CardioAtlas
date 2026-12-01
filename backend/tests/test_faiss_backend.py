from __future__ import annotations

import os
import sqlite3
import tempfile
import unittest
from dataclasses import dataclass
from pathlib import Path
from unittest.mock import PropertyMock, patch

from app.vector import (
    FaissVectorIndex,
    SQLiteVectorIndex,
    create_vector_index,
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
        return [
            [1.0, 0.0] if "match" in text or text == "query" or "检索相关文章" in text and "query" in text
            else [0.0, 1.0]
            for text in texts
        ]


def _database(path: Path) -> None:
    with sqlite3.connect(path) as connection:
        connection.execute(
            "CREATE VIRTUAL TABLE evidence_fts USING fts5("
            "chunk_id UNINDEXED, source_id UNINDEXED, title, url UNINDEXED, passage, entity_ids UNINDEXED, tokens)"
        )
        connection.execute(
            "CREATE TABLE evidence_metadata (chunk_id TEXT PRIMARY KEY, statement_ids TEXT NOT NULL)"
        )
        connection.execute(
            "INSERT INTO evidence_fts VALUES (?, ?, ?, ?, ?, ?, ?)",
            ("chunk.match", "source.test", "Match", "https://example.test/match", "matching facts", "|anatomy.heart|", "match"),
        )
        connection.execute(
            "INSERT INTO evidence_fts VALUES (?, ?, ?, ?, ?, ?, ?)",
            ("chunk.other", "source.test", "Other", "https://example.test/other", "other facts", "|anatomy.lung|", "other"),
        )
        connection.execute("INSERT INTO evidence_metadata VALUES (?, ?)", ("chunk.match", "|statement.match|"))
        connection.execute("INSERT INTO evidence_metadata VALUES (?, ?)", ("chunk.other", "|statement.other|"))


class FaissVectorIndexTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.directory = Path(self.temporary.name)
        self.database = self.directory / "index.sqlite3"
        _database(self.database)
        self.chunks = [
            Chunk("chunk.match", "Match", "matching facts"),
            Chunk("chunk.other", "Other", "other facts"),
        ]

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_faiss_returns_the_same_chunk_metadata_as_sqlite(self) -> None:
        client = FakeEmbeddingClient()
        faiss_index = FaissVectorIndex(self.database, "v1", client, self.directory / "faiss")
        faiss_index.rebuild(self.chunks)
        self.assertEqual(faiss_index.status, "ready")
        self.assertTrue(faiss_index.build_id.startswith("faiss-"))
        result = faiss_index.search("query", 5)
        self.assertEqual([item["chunkId"] for item in result], ["chunk.match"])
        self.assertEqual(result[0]["entityIds"], ["anatomy.heart"])
        self.assertEqual(result[0]["statementIds"], ["statement.match"])
        self.assertEqual(result[0]["matchedModes"], ["vector"])

        sqlite_index = SQLiteVectorIndex(self.database, "v1", client)
        sqlite_index.rebuild(self.chunks)
        self.assertTrue(sqlite_index.build_id.startswith("sqlite-vector-"))
        sqlite_result = sqlite_index.search("query", 5)
        self.assertEqual(
            [item["chunkId"] for item in sqlite_result],
            [item["chunkId"] for item in result],
        )

    def test_faiss_is_stale_when_the_lexical_index_changes(self) -> None:
        client = FakeEmbeddingClient()
        FaissVectorIndex(self.database, "v1", client, self.directory / "faiss").rebuild(self.chunks)
        stale = FaissVectorIndex(self.database, "v2", client, self.directory / "faiss")
        self.assertEqual(stale.status, "stale")
        self.assertEqual(stale.search("query", 5), [])

    def test_faiss_missing_index_is_reported(self) -> None:
        index = FaissVectorIndex(self.database, "v1", FakeEmbeddingClient(), self.directory / "missing")
        self.assertEqual(index.status, "not_indexed")
        self.assertEqual(index.search("query", 5), [])

    def test_faiss_entity_filter_uses_chunk_entity_ids(self) -> None:
        index = FaissVectorIndex(self.database, "v1", FakeEmbeddingClient(), self.directory / "faiss")
        index.rebuild(self.chunks)
        result = index.search("other", 5, entity_ids=["anatomy.lung"])
        self.assertEqual([item["chunkId"] for item in result], ["chunk.other"])

    def test_factory_falls_back_to_sqlite_when_faiss_is_unavailable(self) -> None:
        with patch("app.vector.FaissVectorIndex.faiss_available", new_callable=PropertyMock, return_value=False):
            with patch.dict(os.environ, {"VECTOR_BACKEND": "faiss"}):
                index, backend, reason = create_vector_index(
                    self.database, "v1", FakeEmbeddingClient(), self.directory / "faiss"
                )
        self.assertEqual(backend, "sqlite")
        self.assertEqual(index.backend, "sqlite")
        self.assertIsNotNone(reason)


if __name__ == "__main__":
    unittest.main()
