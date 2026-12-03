from __future__ import annotations

import hashlib
import json
import math
import os
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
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
    """Exact cosine search for the small approved teaching corpus; only formally published content is indexed."""

    def __init__(self, database_path: Any, lexical_version: str, client: EmbeddingClient) -> None:
        self.database_path = database_path
        self.lexical_version = lexical_version
        self.client = client

    @property
    def backend(self) -> str:
        return "sqlite"

    @property
    def build_id(self) -> str | None:
        try:
            with sqlite3.connect(self.database_path) as connection:
                row = connection.execute(
                    "SELECT value FROM index_metadata WHERE key='vector_build_id'"
                ).fetchone()
            return row[0] if row else None
        except sqlite3.Error:
            return None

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


def _load_chunk_metadata(database_path: Any) -> dict[str, dict[str, Any]]:
    try:
        with sqlite3.connect(database_path) as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                "SELECT evidence_fts.chunk_id, evidence_fts.source_id, evidence_fts.title, "
                "evidence_fts.url, evidence_fts.passage, evidence_fts.entity_ids, "
                "evidence_metadata.statement_ids "
                "FROM evidence_fts JOIN evidence_metadata USING (chunk_id)"
            ).fetchall()
    except sqlite3.Error:
        return {}
    return {
        row["chunk_id"]: {
            "chunkId": row["chunk_id"],
            "sourceId": row["source_id"],
            "title": row["title"],
            "url": row["url"],
            "passage": row["passage"],
            "entityIds": [value for value in row["entity_ids"].strip("|").split("|") if value],
            "statementIds": [value for value in row["statement_ids"].strip("|").split("|") if value],
        }
        for row in rows
    }


class FaissVectorIndex:
    """Optional FAISS backend; returns the same chunk metadata contract as SQLiteVectorIndex."""

    def __init__(self, database_path: Any, lexical_version: str, client: EmbeddingClient, index_dir: Path) -> None:
        self.database_path = Path(database_path)
        self.lexical_version = lexical_version
        self.client = client
        self.index_dir = Path(index_dir)
        self.index_path = self.index_dir / f"{self.database_path.stem}.faiss"
        self.meta_path = self.index_dir / f"{self.database_path.stem}.json"
        self._cached_index: Any | None = None
        self._cached_meta: dict[str, Any] | None = None
        self._cached_mtime: int | None = None
        try:
            import faiss  # type: ignore

            self._faiss = faiss
        except Exception:
            self._faiss = None

    @property
    def backend(self) -> str:
        return "faiss"

    @property
    def faiss_available(self) -> bool:
        return self._faiss is not None

    @property
    def build_id(self) -> str | None:
        try:
            meta = json.loads(self.meta_path.read_text(encoding="utf-8"))
            return str(meta["buildId"]) if meta.get("buildId") else None
        except (OSError, KeyError, json.JSONDecodeError):
            return None

    @property
    def status(self) -> str:
        if self._faiss is None:
            return "misconfigured"
        if self.client.status != "ready":
            return self.client.status
        if not self.index_path.exists() or not self.meta_path.exists():
            return "not_indexed"
        try:
            meta = json.loads(self.meta_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return "not_indexed"
        if meta.get("lexicalVersion") != self.lexical_version or meta.get("model") != self.client.model:
            return "stale"
        return "ready"

    def _load_index(self) -> tuple[Any | None, dict[str, Any] | None]:
        if self._faiss is None:
            return None, None
        try:
            mtime = self.index_path.stat().st_mtime_ns
        except OSError:
            return None, None
        if self._cached_index is not None and self._cached_mtime == mtime:
            return self._cached_index, self._cached_meta
        try:
            index = self._faiss.read_index(str(self.index_path))
            meta = json.loads(self.meta_path.read_text(encoding="utf-8"))
        except (OSError, RuntimeError, json.JSONDecodeError):
            return None, None
        self._cached_index = index
        self._cached_meta = meta
        self._cached_mtime = mtime
        return index, meta

    def rebuild(self, chunks: list[Any]) -> dict[str, Any]:
        if self._faiss is None:
            raise EmbeddingUnavailable("faiss is not installed")
        if self.client.status != "ready":
            raise EmbeddingUnavailable("set VECTOR_SEARCH_ENABLED=true and prepare the pinned local embedding model first")
        import numpy as np

        texts = [f"{chunk.title}\n{chunk.textZh}" for chunk in chunks]
        vectors = self.client.embed(texts)
        if len(vectors) != len(chunks):
            raise EmbeddingUnavailable("embedding count does not match approved chunk count")
        array = np.asarray(vectors, dtype="float32")
        self._faiss.normalize_L2(array)
        index = self._faiss.IndexFlatIP(array.shape[1])
        index.add(array)
        digest = hashlib.sha256()
        digest.update(self.lexical_version.encode("utf-8"))
        digest.update(self.client.model.encode("utf-8"))
        for chunk in chunks:
            digest.update(chunk.chunkId.encode("utf-8"))
        build_id = "faiss-" + digest.hexdigest()[:16]
        metadata = {
            "schemaVersion": "1.0.0",
            "backend": "faiss",
            "indexType": "IndexFlatIP",
            "dimension": int(array.shape[1]),
            "model": self.client.model,
            "lexicalVersion": self.lexical_version,
            "chunkIds": [chunk.chunkId for chunk in chunks],
            "chunkCount": len(chunks),
            "buildId": build_id,
            "createdAt": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        }
        self.index_dir.mkdir(parents=True, exist_ok=True)
        temporary_index = self.index_path.with_name(f".{self.index_path.name}.tmp")
        temporary_meta = self.meta_path.with_name(f".{self.meta_path.name}.tmp")
        try:
            self._faiss.write_index(index, str(temporary_index))
            temporary_meta.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            os.replace(temporary_index, self.index_path)
            os.replace(temporary_meta, self.meta_path)
        finally:
            for path in (temporary_index, temporary_meta):
                if path.exists():
                    path.unlink(missing_ok=True)
        self._cached_index = None
        self._cached_meta = None
        self._cached_mtime = None
        return {
            "vectorVersion": build_id,
            "model": self.client.model,
            "indexedChunkCount": len(chunks),
            "backend": "faiss",
        }

    def search(
        self,
        query: str,
        top_k: int,
        entity_ids: list[str] | None = None,
        minimum_score: float = 0.25,
    ) -> list[dict[str, Any]]:
        if self.status != "ready":
            return []
        index, meta = self._load_index()
        if index is None or meta is None:
            return []
        import numpy as np

        query_vector = np.asarray(
            [self.client.embed([LOCAL_QUERY_INSTRUCTION_ZH + query])[0]],
            dtype="float32",
        )
        self._faiss.normalize_L2(query_vector)
        if index.d != query_vector.shape[1]:
            return []
        chunk_ids = meta.get("chunkIds", [])
        if not chunk_ids or len(chunk_ids) != index.ntotal:
            return []
        search_k = min(int(index.ntotal), max(top_k * 20, 100))
        scores, positions = index.search(query_vector, search_k)
        rows = _load_chunk_metadata(self.database_path)
        wanted_entities = set(entity_ids or [])
        selected: list[dict[str, Any]] = []
        for score, position in zip(scores[0], positions[0], strict=True):
            if position < 0 or position >= len(chunk_ids):
                continue
            row = rows.get(chunk_ids[position])
            if row is None:
                continue
            if wanted_entities and not wanted_entities.issubset(set(row["entityIds"])):
                continue
            if float(score) < minimum_score:
                continue
            selected.append({**row, "score": round(float(score), 6), "matchedModes": ["vector"]})
        return sorted(selected, key=lambda row: (-row["score"], row["chunkId"]))[:top_k]


class VectorIndex(Protocol):
    @property
    def backend(self) -> str: ...

    @property
    def build_id(self) -> str | None: ...

    @property
    def status(self) -> str: ...

    def rebuild(self, chunks: list[Any]) -> dict[str, Any]: ...

    def search(
        self,
        query: str,
        top_k: int,
        entity_ids: list[str] | None = None,
        minimum_score: float = 0.25,
    ) -> list[dict[str, Any]]: ...


def create_vector_index(
    database_path: Any,
    lexical_version: str,
    client: EmbeddingClient,
    index_dir: Path,
) -> tuple[VectorIndex, str, str | None]:
    backend = os.getenv("VECTOR_BACKEND", "sqlite").strip().casefold()
    if backend == "faiss":
        candidate = FaissVectorIndex(database_path, lexical_version, client, index_dir)
        if candidate.faiss_available:
            return candidate, "faiss", None
        return SQLiteVectorIndex(database_path, lexical_version, client), "sqlite", "faiss is not available"
    return SQLiteVectorIndex(database_path, lexical_version, client), "sqlite", None
