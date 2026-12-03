from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlparse

from pydantic import Field, HttpUrl, ValidationError

from app.contracts import CanonicalId, StrictContract

SECTION_KEY_PATTERN = r"^[a-z0-9_]+$"
CHUNK_MAX_CHARS = 2000
MAX_ENTITY_IDS = 20


class CuratedSection(StrictContract):
    sectionKey: str = Field(pattern=SECTION_KEY_PATTERN, min_length=1, max_length=80)
    heading: str = Field(min_length=1, max_length=200)
    statementIds: list[CanonicalId] = Field(min_length=1)
    entityIds: list[CanonicalId] = Field(min_length=1, max_length=MAX_ENTITY_IDS)


class CuratedSourceDocument(StrictContract):
    schemaVersion: Literal["1.0.0"]
    sourceId: CanonicalId
    title: str = Field(min_length=1)
    url: HttpUrl
    checkedAt: date
    licenseNote: str = Field(min_length=1, max_length=500)
    reviewStatus: Literal["approved"]
    revision: str = Field(min_length=1, max_length=40)
    sections: list[CuratedSection] = Field(min_length=1)


def load_curated_documents(project_root: Path) -> list[CuratedSourceDocument]:
    corpus_dir = project_root / "data" / "corpus"
    documents: list[CuratedSourceDocument] = []
    for path in sorted(corpus_dir.glob("*.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            documents.append(CuratedSourceDocument.model_validate(payload))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"{path.name}: 无法读取语料文件：{exc}") from exc
        except ValidationError as exc:
            raise ValueError(f"{path.name}: 不符合语料格式：{exc}") from exc
    return documents


def source_slug(source_id: str) -> str:
    prefix, _, slug = source_id.partition(".")
    if prefix != "source" or not slug:
        raise ValueError(f"不是来源 ID：{source_id}")
    return slug


def chunk_id_for(document: CuratedSourceDocument, section: CuratedSection) -> str:
    return f"chunk.{source_slug(document.sourceId)}.{section.sectionKey}"
