from __future__ import annotations

import json
import os
import sqlite3
import tempfile
import unittest
from dataclasses import dataclass
from pathlib import Path
from unittest.mock import patch

from app.vector import (
    EmbeddingSettings,
    EmbeddingUnavailable,
    LocalEmbeddingClient,
    SQLiteVectorIndex,
    cosine_similarity,
    embedding_settings_from_env,
    reciprocal_rank_fusion,
    reciprocal_rank_fusion_many,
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
            [1.0, 0.0]
            if "match" in text or text == "query" or "检索相关文章" in text
            else [0.0, 1.0]
            for text in texts
        ]


class VectorRetrievalTests(unittest.TestCase):
    def test_onnx_runtime_telemetry_is_disabled_before_local_model_load(self) -> None:
        self.assertEqual(os.getenv("ORT_DISABLE_TELEMETRY"), "1")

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

    def test_multi_query_fusion_preserves_provenance_and_ranks_overlap_first(self) -> None:
        first = [
            {"chunkId": "chunk.shared", "score": 0.1, "matchedModes": ["lexical"]},
            {"chunkId": "chunk.first", "score": 0.9, "matchedModes": ["lexical"]},
        ]
        second = [
            {"chunkId": "chunk.shared", "score": 0.2, "matchedModes": ["vector"]},
            {"chunkId": "chunk.second", "score": 0.8, "matchedModes": ["vector"]},
        ]

        fused = reciprocal_rank_fusion_many([first, second])

        self.assertEqual(fused[0]["chunkId"], "chunk.shared")
        self.assertEqual(set(fused[0]["matchedModes"]), {"lexical", "vector"})
        self.assertGreater(fused[0]["score"], fused[1]["score"])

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
                Chunk("chunk.deprecated", "Deprecated", "matching facts"),
            ])
            self.assertEqual(index.status, "ready")
            result = index.search("query", 5)
            self.assertEqual([item["chunkId"] for item in result], ["chunk.approved"])
            self.assertEqual(result[0]["matchedModes"], ["vector"])
            stale = SQLiteVectorIndex(database, "fts5-new-content", FakeEmbeddingClient())
            self.assertEqual(stale.status, "stale")

    def test_embedding_defaults_to_local_chinese_model_without_api_settings(self) -> None:
        with patch.dict("os.environ", {}, clear=True):
            settings = embedding_settings_from_env()
        self.assertFalse(settings.enabled)
        self.assertEqual(settings.model, "BAAI/bge-small-zh-v1.5")
        self.assertEqual(settings.revision, "46fbe35fd4374a00fee7de77dfddaeb6dd6a2c59")
        self.assertTrue(settings.model_path.as_posix().endswith("data/models/bge-small-zh-v1.5"))

    def test_disabled_local_embedding_does_not_load_or_call_an_api(self) -> None:
        settings = EmbeddingSettings(
            enabled=False,
            model="BAAI/bge-small-zh-v1.5",
            revision="46fbe35fd4374a00fee7de77dfddaeb6dd6a2c59",
            model_path=Path("/missing/local/model"),
        )
        with patch("urllib.request.urlopen") as urlopen:
            client = LocalEmbeddingClient(settings)
            self.assertEqual(client.status, "not_configured")
            with self.assertRaises(EmbeddingUnavailable):
                client.embed(["local test"])
            urlopen.assert_not_called()


if __name__ == "__main__":
    unittest.main()
