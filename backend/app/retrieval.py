from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
from pathlib import Path
from typing import Any

from app.contracts import Entity, KnowledgeChunk, ReviewStatus, SourceRecord, StatementRecord
from app.course_manifest import course_id_set, load_course_manifest
from app.vector import (
    EmbeddingUnavailable,
    LocalEmbeddingClient,
    create_vector_index,
    embedding_settings_from_env,
    reciprocal_rank_fusion,
    reciprocal_rank_fusion_many,
)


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
        self.course_preview = os.getenv("CARDIOATLAS_DEMO_MODE", "false").lower() == "true"
        self.course_manifest = (
            load_course_manifest(sources_path.parents[2]) if self.course_preview else None
        )
        self.index_version = "unavailable"
        self.approved_chunk_count = 0
        self.approved_chunks = self._approved_chunks()
        self._build_index(self.approved_chunks)
        index_dir_setting = os.getenv("FAISS_INDEX_DIR", "").strip()
        if index_dir_setting:
            index_dir = Path(index_dir_setting)
            if not index_dir.is_absolute():
                index_dir = (Path(__file__).resolve().parents[2] / index_dir).resolve()
        else:
            index_dir = (self.database_path.parent / "faiss" / self.database_path.stem).resolve()
        self.vector_index, self.vector_backend, self.vector_fallback_reason = create_vector_index(
            self.database_path,
            self.index_version,
            LocalEmbeddingClient(embedding_settings_from_env()),
            index_dir,
        )
        self.vector_search_status = self.vector_index.status

    @classmethod
    def from_project_root(cls, project_root: Path) -> "RetrievalService":
        data_root = project_root / "data"
        return cls(
            data_root / "knowledge_chunks.jsonl",
            data_root / "seeds" / "sources.jsonl",
            data_root / "index" / ("cardioatlas-demo.sqlite3" if os.getenv("CARDIOATLAS_DEMO_MODE", "false").lower() == "true" else "cardioatlas.sqlite3"),
        )

    def _approved_chunks(self) -> list[KnowledgeChunk]:
        sources = _load_jsonl(self.sources_path, SourceRecord)
        manifest = self.course_manifest
        def visible(status: ReviewStatus) -> bool:
            return status == ReviewStatus.APPROVED or (self.course_preview and status == ReviewStatus.DRAFT)
        self.approved_sources = {
            source.id: source
            for source in sources
            if visible(source.reviewStatus)
            and (manifest is None or source.id in course_id_set(manifest, "sourceIds"))
        }
        entities_path = self.sources_path.parent / "entities.jsonl"
        entities = _load_jsonl(entities_path, Entity)
        approved_entities = {
            entity.id for entity in entities
            if visible(entity.reviewStatus)
            and (manifest is None or entity.id in course_id_set(manifest, "entityIds"))
        }
        statements_path = self.sources_path.parent / "statements.jsonl"
        statements = _load_jsonl(statements_path, StatementRecord)
        approved_statements = {
            statement.id: statement
            for statement in statements
            if visible(statement.reviewStatus)
            and set(statement.sourceIds).issubset(self.approved_sources)
            and (manifest is None or statement.id in course_id_set(manifest, "statementIds"))
        }
        chunks = _load_jsonl(self.chunks_path, KnowledgeChunk)
        return [
            chunk
            for chunk in chunks
            if visible(chunk.reviewStatus)
            and (manifest is None or chunk.chunkId in course_id_set(manifest, "chunkIds"))
            and chunk.sourceId in self.approved_sources
            and str(chunk.url) == str(self.approved_sources[chunk.sourceId].url)
            and set(chunk.entityIds).issubset(approved_entities)
            and set(chunk.statementIds).issubset(approved_statements)
            and all(chunk.sourceId in approved_statements[item].sourceIds for item in chunk.statementIds)
        ]

    def _build_index(self, approved: list[KnowledgeChunk]) -> None:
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

    def build_vector_index(self) -> dict[str, Any]:
        if not self.approved_chunks:
            raise EmbeddingUnavailable("there are no approved KnowledgeChunk records to index")
        report = self.vector_index.rebuild(self.approved_chunks)
        self.vector_search_status = self.vector_index.status
        report.setdefault("backend", self.vector_backend)
        return report

    def _search_lexical(self, query: str, entity_ids: list[str] | None, top_k: int) -> list[dict[str, Any]]:
        tokens = _fts_tokens(query)
        if not tokens:
            return []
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
        return [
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
    def search(self, query: str, entity_ids: list[str] | None = None, top_k: int = 6) -> dict[str, Any]:
        lexical_error: IndexUnavailable | None = None
        try:
            lexical_items = self._search_lexical(query, entity_ids, top_k)
        except IndexUnavailable as exc:
            lexical_items = []
            lexical_error = exc

        vector_items: list[dict[str, Any]] = []
        vector_error: EmbeddingUnavailable | None = None
        if self.vector_index.status == "ready":
            try:
                vector_items = self.vector_index.search(query, top_k, entity_ids)
            except EmbeddingUnavailable as exc:
                vector_error = exc

        if lexical_items and vector_items:
            items = reciprocal_rank_fusion(lexical_items, vector_items)[:top_k]
            query_mode = "hybrid"
        elif vector_items:
            items = vector_items
            query_mode = "vector_only"
        elif lexical_error is None:
            items = lexical_items
            query_mode = "lexical_only"
        elif vector_error is None:
            raise lexical_error
        else:
            raise IndexUnavailable("关键词与向量检索均不可用") from lexical_error

        for item in items:
            source = self.approved_sources.get(item["sourceId"])
            if source is None:
                continue
            item.update({
                "sourceTitle": source.title,
                "sourceCheckedAt": source.checkedAt.isoformat(),
                "sourceRevision": source.revision,
                "sourceLicenseNote": source.licenseNote,
            })

        if vector_error is not None:
            self.vector_search_status = "degraded"
        index_version = self.index_version
        if query_mode in {"hybrid", "vector_only"}:
            vector_build = getattr(self.vector_index, "build_id", None)
            if vector_build:
                index_version = f"{self.index_version}+{vector_build}"
        return {"items": items, "queryMode": query_mode, "indexVersion": index_version}

    def search_many(
        self,
        queries: list[str],
        entity_ids: list[str] | None = None,
        top_k: int = 6,
    ) -> dict[str, Any]:
        normalized: list[str] = []
        seen: set[str] = set()
        for query in queries:
            candidate = " ".join(query.split())[:500]
            key = candidate.casefold()
            if candidate and key not in seen:
                normalized.append(candidate)
                seen.add(key)
            if len(normalized) == 4:
                break
        if not normalized:
            return {"items": [], "queryMode": "lexical_only", "indexVersion": self.index_version}
        if len(normalized) == 1:
            return self.search(normalized[0], entity_ids, top_k)

        rankings: list[list[dict[str, Any]]] = []
        modes: list[str] = []
        versions: list[str] = []
        failures: list[IndexUnavailable] = []
        for query in normalized:
            try:
                result = self.search(query, entity_ids, max(top_k, 20))
            except IndexUnavailable as exc:
                failures.append(exc)
                continue
            rankings.append(result["items"])
            modes.append(result["queryMode"])
            versions.append(result["indexVersion"])
        if not rankings:
            raise failures[0] if failures else IndexUnavailable("no query could be searched")
        query_mode = "hybrid" if "hybrid" in modes else (
            "vector_only" if modes and all(mode == "vector_only" for mode in modes)
            else "lexical_only"
        )
        return {
            "items": reciprocal_rank_fusion_many(rankings)[:top_k],
            "queryMode": query_mode,
            "indexVersion": versions[0] if versions else self.index_version,
        }
