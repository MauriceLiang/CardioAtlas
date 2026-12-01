from __future__ import annotations

import hashlib
import json
import math
import os
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

# ONNX Runtime's official native builds may send usage telemetry unless disabled before import.
os.environ["ORT_DISABLE_TELEMETRY"] = "1"

LOCAL_QUERY_INSTRUCTION_ZH = "为这个句子生成表示以用于检索相关文章："


class EmbeddingUnavailable(RuntimeError):
    pass


class EmbeddingClient(Protocol):
    model: str
    status: str

    def embed(self, texts: list[str]) -> list[list[float]]: ...


@dataclass(frozen=True)
class EmbeddingSettings:
    enabled: bool
    model: str
    revision: str
    model_path: Path

    @property
    def status(self) -> str:
        if not self.enabled:
            return "not_configured"
        if not self.model or not self.revision or not self.model_path.is_dir():
            return "misconfigured"
        return "ready"


def embedding_settings_from_env() -> EmbeddingSettings:
    enabled = os.getenv("VECTOR_SEARCH_ENABLED", "false").strip().casefold() in {"1", "true", "yes", "on"}
    project_root = Path(__file__).resolve().parents[2]
    model_path = Path(os.getenv("LOCAL_EMBEDDING_MODEL_PATH", "data/models/bge-small-zh-v1.5").strip())
    if not model_path.is_absolute():
        model_path = project_root / model_path
    return EmbeddingSettings(
        enabled=enabled,
        model=os.getenv("LOCAL_EMBEDDING_MODEL", "BAAI/bge-small-zh-v1.5").strip(),
        revision=os.getenv("LOCAL_EMBEDDING_MODEL_REVISION", "46fbe35fd4374a00fee7de77dfddaeb6dd6a2c59").strip(),
        model_path=model_path.resolve(),
    )


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_local_embedding_artifact(settings: EmbeddingSettings) -> dict[str, Any]:
    project_root = Path(__file__).resolve().parents[2]
    manifest_path = project_root / "data" / "local_embedding_model_manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        raise EmbeddingUnavailable("local embedding model manifest is missing or invalid") from None
    if (
        manifest.get("model") != settings.model
        or manifest.get("artifactRevision") != settings.revision
        or manifest.get("queryInstruction") != LOCAL_QUERY_INSTRUCTION_ZH
    ):
        raise EmbeddingUnavailable("local embedding model configuration does not match the pinned manifest")
    files = manifest.get("files")
    if not isinstance(files, list) or not files:
        raise EmbeddingUnavailable("local embedding model manifest has no file hashes")
    for entry in files:
        try:
            relative_path = Path(entry["path"])
            expected_size = int(entry["sizeBytes"])
            expected_hash = str(entry["sha256"])
        except (KeyError, TypeError, ValueError):
            raise EmbeddingUnavailable("local embedding model manifest is malformed") from None
        file_path = (settings.model_path / relative_path).resolve()
        if settings.model_path not in file_path.parents:
            raise EmbeddingUnavailable("local embedding model manifest contains an invalid path")
        try:
            actual_size = file_path.stat().st_size
            actual_hash = _sha256_file(file_path)
        except OSError:
            raise EmbeddingUnavailable("a pinned local embedding model file is missing") from None
        if actual_size != expected_size or actual_hash != expected_hash:
            raise EmbeddingUnavailable("a pinned local embedding model file failed its SHA-256 check")
    return manifest


class LocalEmbeddingClient:
    def __init__(self, settings: EmbeddingSettings) -> None:
        self.settings = settings
        self.model = f"{settings.model}@{settings.revision[:12]}+qzh1"
        self._embedder: Any | None = None
        self._status = settings.status
        if settings.enabled and self._status == "ready":
            try:
                verify_local_embedding_artifact(settings)
                from fastembed import TextEmbedding

                self._embedder = TextEmbedding(
                    model_name=settings.model,
                    specific_model_path=str(settings.model_path),
                    local_files_only=True,
                    lazy_load=True,
                )
            except Exception:
                self._status = "misconfigured"

    @property
    def status(self) -> str:
        return self._status

    def embed(self, texts: list[str]) -> list[list[float]]:
        if self.status != "ready" or self._embedder is None:
            raise EmbeddingUnavailable("local embedding model is not ready; verify or prepare the pinned model first")
        if not texts:
            return []
        try:
            vectors = list(self._embedder.embed(texts))
            if len(vectors) != len(texts):
                raise ValueError("embedding count mismatch")
            normalized: list[list[float]] = []
            for vector in vectors:
                raw_values = vector.tolist() if hasattr(vector, "tolist") else vector
                values = [float(value) for value in raw_values]
                if not values or len(values) > 8192 or not all(math.isfinite(value) for value in values):
                    raise ValueError("invalid embedding vector")
                normalized.append(values)
            if len({len(vector) for vector in normalized}) > 1:
                raise ValueError("embedding dimensions do not match")
            return normalized
        except Exception:
            raise EmbeddingUnavailable("local embedding inference returned invalid vectors") from None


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


def reciprocal_rank_fusion_many(
    rankings: list[list[dict[str, Any]]],
    rank_constant: int = 60,
) -> list[dict[str, Any]]:
    """Fuse independent query rankings without treating scores as confidence."""
    fused: dict[str, dict[str, Any]] = {}
    for rows in rankings:
        for rank, row in enumerate(rows, 1):
            chunk_id = row["chunkId"]
            if chunk_id not in fused:
                fused[chunk_id] = {**row, "matchedModes": [], "_rrf": 0.0}
            fused[chunk_id]["_rrf"] += 1 / (rank_constant + rank)
            for mode in row.get("matchedModes", []):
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
            raise EmbeddingUnavailable("set VECTOR_SEARCH_ENABLED=true and prepare the pinned local embedding model first")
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
        return {"vectorVersion": version, "model": self.client.model, "indexedChunkCount": len(chunks)}

    def search(
        self,
        query: str,
        top_k: int,
        entity_ids: list[str] | None = None,
        minimum_score: float = 0.25,
    ) -> list[dict[str, Any]]:
        if self.status != "ready":
            return []
        query_vector = self.client.embed([LOCAL_QUERY_INSTRUCTION_ZH + query])[0]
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
