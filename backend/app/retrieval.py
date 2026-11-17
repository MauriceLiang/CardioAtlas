from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from pathlib import Path
from typing import Any

from app.contracts import Entity, KnowledgeChunk, ReviewStatus, SourceRecord, StatementRecord


class IndexUnavailable(RuntimeError):
    pass


def _load_jsonl(path: Path, model: type) -> list[Any]:
    if not path.exists():
        return []
    records: list[Any] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            records.append(model.model_validate_json(line))
        except Exception as exc:
            raise ValueError(f"{path.name}:{line_number} 内容不符合数据契约") from exc
    return records


def _fts_tokens(text: str) -> list[str]:
    tokens: list[str] = []
    for segment in re.findall(r"[\u3400-\u9fff]+|[a-zA-Z0-9]+", text.casefold()):
        if segment[0] >= "\u3400":
            if len(segment) == 1:
                tokens.append(segment)
            else:
                tokens.extend(segment[index : index + 2] for index in range(len(segment) - 1))
        else:
            tokens.append(segment)
    return list(dict.fromkeys(tokens))


class RetrievalService:
    def __init__(self, chunks_path: Path, sources_path: Path, database_path: Path) -> None:
        self.chunks_path = chunks_path
        self.sources_path = sources_path
        self.database_path = database_path
        self.index_version = "unavailable"
        self.approved_chunk_count = 0
        self._build_index()

    @classmethod
    def from_project_root(cls, project_root: Path) -> "RetrievalService":
        data_root = project_root / "data"
        return cls(
            data_root / "knowledge_chunks.jsonl",
            data_root / "seeds" / "sources.jsonl",
            data_root / "index" / "cardioatlas.sqlite3",
        )

    def _approved_chunks(self) -> list[KnowledgeChunk]:
        sources = _load_jsonl(self.sources_path, SourceRecord)
        self.approved_sources = {
            source.id: source for source in sources if source.reviewStatus == ReviewStatus.APPROVED
        }
        entities_path = self.sources_path.parent / "entities.jsonl"
        entities = _load_jsonl(entities_path, Entity)
        approved_entities = {entity.id for entity in entities if entity.reviewStatus == ReviewStatus.APPROVED}
        statements_path = self.sources_path.parent / "statements.jsonl"
        statements = _load_jsonl(statements_path, StatementRecord)
        approved_statements = {
            statement.id: statement
            for statement in statements
            if statement.reviewStatus == ReviewStatus.APPROVED
            and set(statement.sourceIds).issubset(self.approved_sources)
        }
        chunks = _load_jsonl(self.chunks_path, KnowledgeChunk)
        return [
            chunk
            for chunk in chunks
            if chunk.reviewStatus == ReviewStatus.APPROVED
            and chunk.sourceId in self.approved_sources
            and str(chunk.url) == str(self.approved_sources[chunk.sourceId].url)
            and set(chunk.entityIds).issubset(approved_entities)
            and set(chunk.statementIds).issubset(approved_statements)
            and all(chunk.sourceId in approved_statements[item].sourceIds for item in chunk.statementIds)
        ]

    def _build_index(self) -> None:
        approved = self._approved_chunks()
        digest_input = {
            "chunks": [chunk.model_dump(mode="json") for chunk in approved],
            "sources": {
                source_id: source.model_dump(mode="json")
                for source_id, source in sorted(self.approved_sources.items())
                if any(chunk.sourceId == source_id for chunk in approved)
            },
        }
        self.index_version = "fts5-" + hashlib.sha256(
            json.dumps(digest_input, ensure_ascii=False, sort_keys=True).encode("utf-8")
        ).hexdigest()[:16]
        self.approved_chunk_count = len(approved)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with sqlite3.connect(self.database_path) as connection:
                connection.execute(
                    "CREATE VIRTUAL TABLE IF NOT EXISTS evidence_fts USING fts5("
                    "chunk_id UNINDEXED, source_id UNINDEXED, title, url UNINDEXED, passage, "
                    "entity_ids UNINDEXED, tokens)"
                )
                connection.execute(
                    "CREATE TABLE IF NOT EXISTS evidence_metadata ("
                    "chunk_id TEXT PRIMARY KEY, statement_ids TEXT NOT NULL)"
                )
                previous = connection.execute(
                    "CREATE TABLE IF NOT EXISTS index_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
                )
                stored_version = connection.execute(
                    "SELECT value FROM index_metadata WHERE key = 'index_version'"
                ).fetchone()
                if stored_version and stored_version[0] == self.index_version:
                    return
                connection.execute("DELETE FROM evidence_fts")
                connection.execute("DELETE FROM evidence_metadata")
                connection.executemany(
                    "INSERT INTO evidence_fts VALUES (?, ?, ?, ?, ?, ?, ?)",
                    [
                        (
                            chunk.chunkId,
                            chunk.sourceId,
                            chunk.title,
                            str(chunk.url),
                            chunk.textZh,
                            "|" + "|".join(chunk.entityIds) + "|",
                            " ".join(_fts_tokens(f"{chunk.title} {chunk.textZh}")),
                        )
                        for chunk in approved
                    ],
                )
                connection.executemany(
                    "INSERT INTO evidence_metadata(chunk_id, statement_ids) VALUES (?, ?)",
                    [
                        (chunk.chunkId, "|" + "|".join(chunk.statementIds) + "|")
                        for chunk in approved
                    ],
                )
                connection.execute(
                    "INSERT INTO index_metadata(key, value) VALUES ('index_version', ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (self.index_version,),
                )
        except sqlite3.Error as exc:
            raise IndexUnavailable("FTS5 索引初始化失败") from exc

    def search(self, query: str, entity_ids: list[str] | None = None, top_k: int = 6) -> dict[str, Any]:
        tokens = _fts_tokens(query)
        if not tokens:
            return {"items": [], "queryMode": "lexical_only", "indexVersion": self.index_version}
        expression = "tokens : (" + " OR ".join('"' + token.replace('"', '""') + '"' for token in tokens[:128]) + ")"
        ids = entity_ids or []
        entity_filter = "".join(" AND instr(entity_ids, ?) > 0" for _ in ids)
        parameters: list[Any] = [expression, *(f"|{entity_id}|" for entity_id in ids), top_k]
        try:
            with sqlite3.connect(self.database_path) as connection:
                connection.row_factory = sqlite3.Row
                rows = connection.execute(
                    "SELECT evidence_fts.chunk_id, source_id, title, url, passage, entity_ids, "
                    "evidence_metadata.statement_ids, "
                    "bm25(evidence_fts, 0, 0, 1, 0, 1, 0, 1) AS rank "
                    "FROM evidence_fts JOIN evidence_metadata USING (chunk_id) "
                    "WHERE evidence_fts MATCH ?" + entity_filter +
                    " ORDER BY rank LIMIT ?",
                    parameters,
                ).fetchall()
        except sqlite3.Error as exc:
            raise IndexUnavailable("FTS5 检索暂不可用") from exc
        items = [
            {
                "chunkId": row["chunk_id"],
                "sourceId": row["source_id"],
                "title": row["title"],
                "url": row["url"],
                "passage": row["passage"],
                "score": round(1 / (1 + abs(float(row["rank"]))), 6),
                "matchedModes": ["lexical"],
                "statementIds": [value for value in row["statement_ids"].strip("|").split("|") if value],
                "entityIds": [value for value in row["entity_ids"].strip("|").split("|") if value],
            }
            for row in rows
        ]
        return {"items": items, "queryMode": "lexical_only", "indexVersion": self.index_version}
