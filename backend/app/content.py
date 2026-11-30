from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

from pydantic import ConfigDict, Field, ValidationError

from app.assets import MESH_MAP_PATH, verify_model_asset
from app.contracts import (
    CanonicalId,
    CourseEducationData,
    CourseEducationSection,
    PublicSource,
    ReviewStatus,
    SceneData,
    SceneId,
    SceneStep,
    StatementRecord,
    SourceRecord,
    StrictContract,
    Entity,
    VisualAction,
    VisualActionType,
)
from app.course_manifest import course_id_set, load_course_manifest


class SceneCatalogStep(StrictContract):
    model_config = ConfigDict(extra="allow")

    stepId: str = Field(min_length=1)
    label: str = Field(min_length=1)
    visualAction: VisualAction
    sourceIds: list[CanonicalId] = Field(min_length=1)


class SceneCatalogRecord(StrictContract):
    sceneId: SceneId
    kind: str = Field(min_length=1)
    revision: str = Field(min_length=1)
    reviewStatus: ReviewStatus
    disclaimer: str = Field(min_length=1)
    sourceIds: list[CanonicalId] = Field(min_length=1)
    steps: list[SceneCatalogStep] = Field(min_length=1)


class TeachingStep(StrictContract):
    id: str = Field(min_length=1)
    factIds: list[CanonicalId] = Field(min_length=1)
    professionalText: str = Field(min_length=1)
    patientText: str = Field(min_length=1)
    sourceIds: list[CanonicalId] = Field(min_length=1)
    visualAction: VisualAction


class TeachingTopicRecord(StrictContract):
    id: str = Field(pattern=r"^topic\.[a-z0-9_]+$")
    revision: str = Field(min_length=1)
    reviewStatus: ReviewStatus
    title: str = Field(min_length=1)
    purpose: str | None = None
    steps: list[TeachingStep] = Field(min_length=1)
    teachBackQuestions: list[str]
    disclaimer: str = Field(min_length=1)


class MeshEducationRecord(StrictContract):
    sourceConceptId: str = Field(pattern=r"^(UBERON|FMA):\d+$")
    title: str = Field(min_length=1, max_length=120)
    textZh: str = Field(min_length=1, max_length=1000)
    sourceIds: list[CanonicalId] = Field(min_length=1)
    reviewStatus: ReviewStatus
    checkedAt: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    revision: str = Field(min_length=1, max_length=40)


class CourseEducationRecord(StrictContract):
    entityId: CanonicalId
    revision: str = Field(min_length=1, max_length=40)
    reviewStatus: ReviewStatus
    checkedAt: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    sourceIds: list[CanonicalId] = Field(min_length=1)
    sections: list[CourseEducationSection] = Field(min_length=2, max_length=6)


def _read_json_records(directory: Path, model: type[StrictContract]) -> list[StrictContract]:
    if not directory.exists():
        return []
    records: list[StrictContract] = []
    for path in sorted(directory.glob("*.json")):
        try:
            records.append(model.model_validate_json(path.read_text(encoding="utf-8")))
        except (OSError, ValidationError) as exc:
            raise ValueError(f"{directory.name}/{path.name} 不符合内容契约") from exc
    return records


def _read_jsonl(path: Path, model: type[StrictContract]) -> list[StrictContract]:
    if not path.exists():
        return []
    records: list[StrictContract] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            records.append(model.model_validate_json(line))
        except (OSError, ValidationError) as exc:
            raise ValueError(f"{path.name}:{line_number} 不符合内容契约") from exc
    return records


class ContentCatalog:
    """Read only reviewed scene/topic records and their approved references."""

    def __init__(self, project_root: Path) -> None:
        self.data_root = project_root / "data"
        self.course_preview = os.getenv("CARDIOATLAS_DEMO_MODE", "false").lower() == "true"
        self.course_manifest = load_course_manifest(project_root) if self.course_preview else None

    def _is_visible(self, status: ReviewStatus) -> bool:
        return status == ReviewStatus.APPROVED or (self.course_preview and status == ReviewStatus.DRAFT)

    def _snapshot(self) -> dict[str, object]:
        manifest = self.course_manifest
        sources = _read_jsonl(self.data_root / "seeds" / "sources.jsonl", SourceRecord)
        approved_sources = {
            source.id: source
            for source in sources
            if self._is_visible(source.reviewStatus)
            and (manifest is None or source.id in course_id_set(manifest, "sourceIds"))
        }
        statements = _read_jsonl(self.data_root / "seeds" / "statements.jsonl", StatementRecord)
        approved_statements = {
            item.id: item
            for item in statements
            if self._is_visible(item.reviewStatus)
            and set(item.sourceIds).issubset(approved_sources)
            and (manifest is None or item.id in course_id_set(manifest, "statementIds"))
        }
        entities = _read_jsonl(self.data_root / "seeds" / "entities.jsonl", Entity)
        approved_entities = {
            item.id: item
            for item in entities
            if self._is_visible(item.reviewStatus)
            and set(item.sourceIds).issubset(approved_sources)
            and (manifest is None or item.id in course_id_set(manifest, "entityIds"))
        }
        approved_entity_ids = set(approved_entities)
        raw_scenes = _read_json_records(self.data_root / "scenes", SceneCatalogRecord)
        scenes = {
            item.sceneId: item
            for item in raw_scenes
            if self._is_visible(item.reviewStatus)
            and set(item.sourceIds).issubset(approved_sources)
            and all(set(step.sourceIds).issubset(approved_sources) for step in item.steps)
            and (manifest is None or item.sceneId in course_id_set(manifest, "sceneIds"))
        }
        mesh_names = self._approved_mesh_names(self.course_preview)
        if manifest is not None:
            mesh_names &= {
                mesh_name
                for mapping in manifest["meshMappings"]
                if mapping.get("entityId") in approved_entity_ids
                for mesh_name in mapping.get("meshNames", [])
            }
        while True:
            validated_scenes = {
                scene_id: scene
                for scene_id, scene in scenes.items()
                if all(
                    self._valid_action(step.visualAction, approved_entity_ids, scenes, mesh_names)
                    for step in scene.steps
                )
            }
            if len(validated_scenes) == len(scenes):
                break
            scenes = validated_scenes
        raw_topics = _read_json_records(self.data_root / "teaching", TeachingTopicRecord)
        topics = {
            item.id: item
            for item in raw_topics
            if self._is_visible(item.reviewStatus)
            and (manifest is None or item.id in course_id_set(manifest, "topicIds"))
            and all(
                set(step.sourceIds).issubset(approved_sources)
                and set(step.factIds).issubset(approved_statements)
                and set().union(*(set(approved_statements[fact_id].sourceIds) for fact_id in step.factIds)).issubset(step.sourceIds)
                and self._valid_action(step.visualAction, approved_entity_ids, scenes, mesh_names)
                for step in item.steps
            )
        }
        return {
            "sources": approved_sources,
            "entities": approved_entities,
            "scenes": scenes,
            "topics": topics,
            "allSceneIds": {item.sceneId for item in raw_scenes},
            "allTopicIds": {item.id for item in raw_topics},
        }

    @staticmethod
    @lru_cache(maxsize=2)
    def _approved_mesh_names(include_draft: bool = False) -> set[str]:
        try:
            manifest = verify_model_asset()
            model_mesh_names = set(manifest["meshNames"])
            mesh_map = json.loads(MESH_MAP_PATH.read_text(encoding="utf-8"))
        except (OSError, KeyError, ValueError, json.JSONDecodeError):
            return set()
        return {
            mesh_name
            for mapping in mesh_map["mappings"]
            if mapping["reviewStatus"] == "approved" or (include_draft and mapping["reviewStatus"] == "draft")
            for mesh_name in mapping["meshNames"]
            if mesh_name in model_mesh_names
        }

    @staticmethod
    def _valid_action(
        action: VisualAction,
        approved_entities: set[str],
        scenes: dict[str, SceneCatalogRecord],
        approved_mesh_names: set[str],
    ) -> bool:
        if action.targetId not in approved_entities:
            return False
        if action.type in {VisualActionType.FOCUS_MESH, VisualActionType.HIGHLIGHT_MESH}:
            return action.parameters is not None and action.parameters.get("meshName") in approved_mesh_names
        if action.type in {VisualActionType.OPEN_MECHANISM, VisualActionType.SHOW_DIAGRAM}:
            return action.sceneId in scenes
        return action.type == VisualActionType.NONE

    def list_topics(self) -> list[dict[str, str | None]]:
        topics = self._snapshot()["topics"]
        assert isinstance(topics, dict)
        return [
            {"id": item.id, "title": item.title, "revision": item.revision, "purpose": item.purpose}
            for item in sorted(topics.values(), key=lambda topic: topic.id)
        ]

    def topic(self, topic_id: str, audience: str) -> dict[str, object] | None:
        snapshot = self._snapshot()
        topics = snapshot["topics"]
        sources = snapshot["sources"]
        assert isinstance(topics, dict) and isinstance(sources, dict)
        topic = topics.get(topic_id)
        if topic is None:
            return None
        steps = [
            {
                "id": step.id,
                "factIds": step.factIds,
                "text": step.patientText if audience == "patient" else step.professionalText,
                "sourceIds": step.sourceIds,
                "visualAction": step.visualAction.model_dump(mode="json", exclude_none=True),
            }
            for step in topic.steps
        ]
        source_ids = list(dict.fromkeys(source_id for step in topic.steps for source_id in step.sourceIds))
        return {
            "id": topic.id,
            "revision": topic.revision,
            "title": topic.title,
            "audience": audience,
            "steps": steps,
            "teachBackQuestions": topic.teachBackQuestions,
            "sourceIds": source_ids,
            "disclaimer": topic.disclaimer,
        }

    def handout(self, topic_id: str, audience: str) -> dict[str, object] | None:
        snapshot = self._snapshot()
        topics = snapshot["topics"]
        sources = snapshot["sources"]
        assert isinstance(topics, dict) and isinstance(sources, dict)
        topic = topics.get(topic_id)
        if topic is None:
            return None
        text_field = "patientText" if audience == "patient" else "professionalText"
        source_ids = list(dict.fromkeys(source_id for step in topic.steps for source_id in step.sourceIds))
        public_sources = [
            PublicSource(
                id=sources[source_id].id,
                title=sources[source_id].title,
                url=sources[source_id].url,
                licenseNote=sources[source_id].licenseNote,
                checkedAt=sources[source_id].checkedAt.isoformat(),
            )
            for source_id in source_ids
        ]
        return {
            "title": topic.title,
            "summary": topic.purpose or topic.title,
            "sections": [
                {"heading": f"讲解步骤 {index}", "body": getattr(step, text_field)}
                for index, step in enumerate(topic.steps, 1)
            ],
            "sources": public_sources,
            "revision": topic.revision,
            "disclaimer": topic.disclaimer,
        }

    def scene(self, scene_id: str) -> dict[str, object] | None:
        scenes = self._snapshot()["scenes"]
        assert isinstance(scenes, dict)
        scene = scenes.get(scene_id)
        if scene is None:
            return None
        return SceneData(
            sceneId=scene.sceneId,
            kind=scene.kind,
            disclaimer=scene.disclaimer,
            steps=[SceneStep.model_validate(step.model_dump(exclude_none=True)) for step in scene.steps],
        ).model_dump(mode="json", exclude_none=True)

    def course_scene_for_mechanism(self, mechanism_id: str) -> str | None:
        """Resolve a unique candidate scene for local course preview without mutating seed data."""
        if not self.course_preview:
            return None
        scenes = self._snapshot()["scenes"]
        assert isinstance(scenes, dict)
        matching = [
            scene_id for scene_id, scene in scenes.items()
            if any(step.visualAction.targetId == mechanism_id for step in scene.steps)
        ]
        return matching[0] if len(matching) == 1 else None

    def approved_scene_ids(self) -> list[str]:
        scenes = self._snapshot()["scenes"]
        assert isinstance(scenes, dict)
        return sorted(scenes)

    def allowed_visual_actions(self, entity_ids: list[str]) -> list[dict[str, object]]:
        snapshot = self._snapshot()
        entities = snapshot["entities"]
        scenes = snapshot["scenes"]
        assert isinstance(entities, dict) and isinstance(scenes, dict)
        approved_mesh_names = self._approved_mesh_names(self.course_preview)
        manifest_mappings = None
        if self.course_manifest is not None:
            manifest_mappings = {
                (mapping.get("entityId"), mesh_name)
                for mapping in self.course_manifest["meshMappings"]
                for mesh_name in mapping.get("meshNames", [])
            }
            approved_mesh_names &= {mesh_name for _, mesh_name in manifest_mappings}
        try:
            mesh_map = json.loads(MESH_MAP_PATH.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            mesh_map = {"mappings": []}

        actions: list[VisualAction] = []
        for entity_id in dict.fromkeys(entity_ids):
            entity = entities.get(entity_id)
            if entity is None:
                continue
            mappings = [
                mapping
                for mapping in mesh_map.get("mappings", [])
                if (mapping.get("reviewStatus") == "approved" or (self.course_preview and mapping.get("reviewStatus") == "draft"))
                and mapping.get("entityId") == entity_id
                and (manifest_mappings is None or all((entity_id, name) in manifest_mappings for name in mapping.get("meshNames", [])))
                and mapping.get("renderMode") == "mesh"
            ]
            for mapping in mappings:
                for mesh_name in mapping.get("meshNames", []):
                    if mesh_name in approved_mesh_names:
                        actions.append(
                            VisualAction(
                                type=VisualActionType.FOCUS_MESH,
                                targetId=entity_id,
                                parameters={"meshName": mesh_name},
                                reviewed=not self.course_preview,
                            )
                        )
            scene_id = entity.visualSceneId
            if scene_id and scene_id in scenes:
                actions.append(
                    VisualAction(
                        type=VisualActionType.SHOW_DIAGRAM,
                        targetId=entity_id,
                        sceneId=scene_id,
                        reviewed=True,
                    )
                )
        return [action.model_dump(mode="json", exclude_none=True) for action in actions]

    def has_unapproved_topic(self, topic_id: str) -> bool:
        return topic_id in self._snapshot()["allTopicIds"]

    def has_unapproved_scene(self, scene_id: str) -> bool:
        return scene_id in self._snapshot()["allSceneIds"]

    def mesh_education(self, source_concept_id: str) -> dict[str, object] | None:
        """Return source-backed structure education only when the publication gates allow it."""
        manifest = self.course_manifest
        if manifest is not None and source_concept_id not in set(manifest.get("meshEducationConceptIds", [])):
            return None

        records = _read_jsonl(self.data_root / "demo" / "heart_mesh_education.jsonl", MeshEducationRecord)
        record = next((item for item in records if item.sourceConceptId == source_concept_id), None)
        if record is None or not self._is_visible(record.reviewStatus):
            return None
        if manifest is not None and not set(record.sourceIds).issubset(course_id_set(manifest, "sourceIds")):
            return None

        sources = _read_jsonl(self.data_root / "seeds" / "sources.jsonl", SourceRecord)
        public_sources = {
            item.id: item
            for item in sources
            if self._is_visible(item.reviewStatus)
            and (manifest is None or item.id in course_id_set(manifest, "sourceIds"))
        }
        if not set(record.sourceIds).issubset(public_sources):
            return None

        return {
            "sourceConceptId": record.sourceConceptId,
            "title": record.title,
            "textZh": record.textZh,
            "sourceIds": record.sourceIds,
            "sources": [
                PublicSource(
                    id=public_sources[source_id].id,
                    title=public_sources[source_id].title,
                    url=public_sources[source_id].url,
                    licenseNote=public_sources[source_id].licenseNote,
                    checkedAt=public_sources[source_id].checkedAt.isoformat(),
                )
                for source_id in record.sourceIds
            ],
            "disclaimer": "一般解剖知识，仅供学习；参考模型不代表个体解剖，也不用于诊断或判断个人血流。",
        }

    def encyclopedia_article(self, entity_id: str) -> dict[str, object] | None:
        """Return source-backed encyclopedia detail only for the course manifest allowlist."""
        manifest = self.course_manifest
        if manifest is None or entity_id not in course_id_set(manifest, "entityIds"):
            return None

        records = _read_jsonl(self.data_root / "demo" / "encyclopedia_articles.jsonl", CourseEducationRecord)
        matches = [record for record in records if record.entityId == entity_id]
        if len(matches) > 1:
            raise ValueError(f"课程百科介绍存在重复实体记录：{entity_id}")
        if not matches:
            return None

        record = matches[0]
        allowed_sources = course_id_set(manifest, "sourceIds")
        if not self._is_visible(record.reviewStatus) or not set(record.sourceIds).issubset(allowed_sources):
            return None

        sources = _read_jsonl(self.data_root / "seeds" / "sources.jsonl", SourceRecord)
        public_source_ids = {
            source.id
            for source in sources
            if self._is_visible(source.reviewStatus) and source.id in allowed_sources
        }
        if not set(record.sourceIds).issubset(public_source_ids):
            return None

        return CourseEducationData(
            revision=record.revision,
            checkedAt=record.checkedAt,
            sourceIds=record.sourceIds,
            sections=record.sections,
        ).model_dump(mode="json")
