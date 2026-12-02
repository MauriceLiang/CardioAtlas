from __future__ import annotations

import hashlib
import json
import os
import re
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from neo4j import GraphDatabase
from neo4j.exceptions import Neo4jError

from app.contracts import (
    Entity,
    EntityKind,
    Relation,
    RelationType,
    SourceRecord,
    StatementRecord,
)
from app.course_manifest import course_id_set, course_ids, load_course_manifest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SEED_DIR = PROJECT_ROOT / "data" / "seeds"
SEED_FILES = ("sources.jsonl", "statements.jsonl", "entities.jsonl", "relations.jsonl")
ENTITY_LABELS = {
    EntityKind.ANATOMY: "Anatomy",
    EntityKind.CONDITION: "Condition",
    EntityKind.MECHANISM: "Mechanism",
    EntityKind.SYMPTOM: "Symptom",
    EntityKind.RISK_FACTOR: "RiskFactor",
    EntityKind.TREATMENT: "Treatment",
}
RELATION_TYPES = tuple(item.value for item in RelationType if item is not RelationType.SUPPORTED_BY)


class SeedValidationError(ValueError):
    pass


def _read_jsonl(path: Path, model: type[Any]) -> list[Any]:
    records: list[Any] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            records.append(model.model_validate_json(line))
        except Exception as exc:
            raise SeedValidationError(f"{path.name}:{line_number} 不符合数据契约：{exc}") from exc
    return records


def load_seed_data(seed_dir: Path = SEED_DIR) -> dict[str, Any]:
    sources = _read_jsonl(seed_dir / "sources.jsonl", SourceRecord)
    statements = _read_jsonl(seed_dir / "statements.jsonl", StatementRecord)
    entities = _read_jsonl(seed_dir / "entities.jsonl", Entity)
    relations = _read_jsonl(seed_dir / "relations.jsonl", Relation)

    collections = {
        "sources": sources,
        "statements": statements,
        "entities": entities,
        "relations": relations,
    }
    ids: dict[str, str] = {}
    for collection_name, records in collections.items():
        for record in records:
            if record.id in ids:
                raise SeedValidationError(f"重复 canonical ID：{record.id}（{ids[record.id]} 与 {collection_name}）")
            ids[record.id] = collection_name

    source_ids = {item.id for item in sources}
    statement_by_id = {item.id: item for item in statements}
    entity_ids = {item.id for item in entities}
    relationship_ids = {item.id for item in relations}
    for record in [*entities, *statements]:
        missing = set(record.sourceIds) - source_ids
        if missing:
            raise SeedValidationError(f"{record.id} 引用了不存在的来源：{sorted(missing)}")

    for relation in relations:
        if relation.fromId not in entity_ids or relation.toId not in entity_ids:
            raise SeedValidationError(f"{relation.id} 的关系端点必须引用实体")
        statement = statement_by_id.get(relation.statementId)
        if statement is None:
            raise SeedValidationError(f"{relation.id} 缺少 Statement：{relation.statementId}")
        if not set(relation.sourceIds) <= set(statement.sourceIds):
            raise SeedValidationError(f"{relation.id} 的来源必须包含在其 Statement 来源中")
        if relation.type is RelationType.SUPPORTED_BY:
            raise SeedValidationError("SUPPORTED_BY 仅用于 Statement 到 Source 的来源边，不能作为实体关系种子")
        if relation.fromId.startswith("symptom.") and relation.toId.startswith("condition."):
            raise SeedValidationError(f"禁止症状指向疾病的诊断方向：{relation.id}")

    for statement in statements:
        for source_id in statement.sourceIds:
            support_id = f"rel.supports.{statement.id.split('.', 1)[1]}.{source_id.split('.', 1)[1]}"
            if support_id in relationship_ids:
                raise SeedValidationError(f"来源边 ID 与实体关系 ID 冲突：{support_id}")
            relationship_ids.add(support_id)

    digest = hashlib.sha256()
    for filename in SEED_FILES:
        digest.update(filename.encode("utf-8"))
        digest.update(b"\0")
        digest.update((seed_dir / filename).read_bytes())

    return {
        **collections,
        "seedHash": digest.hexdigest(),
        "graphVersion": f"graph-{digest.hexdigest()[:12]}",
    }


def _as_properties(record: Any) -> dict[str, Any]:
    return record.model_dump(mode="json", by_alias=True, exclude_none=True)


def _public_source_data(source: dict[str, Any]) -> dict[str, Any]:
    fields = ("id", "title", "url", "licenseNote", "checkedAt")
    return {key: source[key] for key in fields if key in source}


class _CoursePreviewSession:
    """For local course demos only; production approval rules remain unchanged."""

    def __init__(self, session: Any, allowed_ids: set[str]) -> None:
        self._session = session
        self._allowed_ids = sorted(allowed_ids)

    def run(self, query: str, *args: Any, **kwargs: Any) -> Any:
        # Only internal fixed Cypher statements pass through this adapter.
        # This does not modify the draft status of any data in Neo4j.
        visible_query = re.sub(
            r"([A-Za-z_][A-Za-z0-9_]*)\.reviewStatus = 'approved'",
            lambda match: (
                f"{match.group(1)}.reviewStatus IN ['approved', 'draft'] "
                f"AND {match.group(1)}.id IN $course_allowed_ids"
            ),
            query,
        )
        if args and isinstance(args[0], dict):
            args = ({**args[0], "course_allowed_ids": self._allowed_ids}, *args[1:])
        else:
            kwargs["course_allowed_ids"] = self._allowed_ids
        return self._session.run(visible_query, *args, **kwargs)


class GraphRepository:
    def __init__(self, uri: str, username: str, password: str, database: str = "neo4j") -> None:
        self.database = database
        self.course_preview = os.getenv("CARDIOATLAS_DEMO_MODE", "false").lower() == "true"
        self.course_manifest = load_course_manifest() if self.course_preview else None
        self.course_allowed_ids = course_ids(self.course_manifest) if self.course_manifest else set()
        self.driver = GraphDatabase.driver(
            uri,
            auth=(username, password),
            connection_timeout=3.0,
            max_connection_lifetime=300,
        )
        self.server_version = "unknown"
        self.edition = "unknown"

    @classmethod
    def from_env(cls) -> GraphRepository | None:
        uri = os.getenv("NEO4J_URI")
        username = os.getenv("NEO4J_USERNAME")
        password = os.getenv("NEO4J_PASSWORD")
        if not all((uri, username, password)):
            return None
        return cls(uri, username, password, os.getenv("NEO4J_DATABASE", "neo4j"))

    def verify(self) -> dict[str, str]:
        self.driver.verify_connectivity()
        with self.driver.session(database=self.database) as session:
            record = session.run(
                "CALL dbms.components() YIELD versions, edition "
                "RETURN versions[0] AS version, edition LIMIT 1"
            ).single(strict=True)
        self.server_version = record["version"]
        self.edition = record["edition"]
        return {"version": self.server_version, "edition": self.edition}

    def close(self) -> None:
        self.driver.close()

    def ensure_schema(self) -> None:
        constraints = [
            "CREATE CONSTRAINT entity_id IF NOT EXISTS FOR (n:Entity) REQUIRE n.id IS UNIQUE",
            "CREATE CONSTRAINT source_id IF NOT EXISTS FOR (n:Source) REQUIRE n.id IS UNIQUE",
            "CREATE CONSTRAINT statement_id IF NOT EXISTS FOR (n:Statement) REQUIRE n.id IS UNIQUE",
        ]
        for relation_type in RelationType:
            safe_name = relation_type.value.lower()
            constraints.append(
                f"CREATE CONSTRAINT relation_{safe_name}_id IF NOT EXISTS "
                f"FOR ()-[r:{relation_type.value}]-() REQUIRE r.id IS UNIQUE"
            )
        with self.driver.session(database=self.database) as session:
            for query in constraints:
                session.run(query).consume()

    def seed(self, data: dict[str, Any]) -> dict[str, Any]:
        self.check_seed_collisions(data)
        self.ensure_schema()
        with self.driver.session(database=self.database) as session:
            session.execute_write(self._seed_transaction, data)
        status_counts = Counter(item.reviewStatus.value for group in data.values() if isinstance(group, list) for item in group if hasattr(item, "reviewStatus"))
        return {
            "result": "PASS",
            "seedHash": data["seedHash"],
            "graphVersion": data["graphVersion"],
            "sourceCount": len(data["sources"]),
            "statementCount": len(data["statements"]),
            "entityCount": len(data["entities"]),
            "relationCount": len(data["relations"]),
            "reviewStatusCounts": dict(sorted(status_counts.items())),
        }

    def check_seed_collisions(self, data: dict[str, Any]) -> None:
        expected_nodes: dict[str, tuple[str, dict[str, Any]]] = {}
        for entity in data["entities"]:
            expected_nodes[entity.id] = (ENTITY_LABELS[entity.kind], _as_properties(entity))
        for label, collection in (("Source", "sources"), ("Statement", "statements")):
            for item in data[collection]:
                expected_nodes[item.id] = (label, _as_properties(item))

        with self.driver.session(database=self.database) as session:
            existing_nodes = list(
                session.run(
                    "MATCH (record) WHERE properties(record)['id'] IN $ids "
                    "RETURN properties(record)['id'] AS id, labels(record) AS labels, properties(record) AS properties",
                    ids=sorted(expected_nodes),
                )
            )
            seen_node_ids: set[str] = set()
            for record in existing_nodes:
                record_id = record["id"]
                if record_id in seen_node_ids:
                    raise SeedValidationError(f"Neo4j 中存在重复节点 ID：{record_id}")
                seen_node_ids.add(record_id)
                expected_label, expected_properties = expected_nodes[record_id]
                actual_properties = record["properties"]
                if expected_label not in record["labels"] or any(
                    actual_properties.get(key) != value for key, value in expected_properties.items()
                ):
                    raise SeedValidationError(f"Neo4j 已有节点与种子不一致，拒绝覆盖：{record_id}")

            expected_relationships: dict[str, tuple[str, dict[str, Any]]] = {}
            for relation in data["relations"]:
                expected_relationships[relation.id] = (relation.type.value, _as_properties(relation))
            for statement in data["statements"]:
                for source_id in statement.sourceIds:
                    relation_id = f"rel.supports.{statement.id.split('.', 1)[1]}.{source_id.split('.', 1)[1]}"
                    expected_relationships[relation_id] = (
                        RelationType.SUPPORTED_BY.value,
                        {
                            "id": relation_id,
                            "statementId": statement.id,
                            "sourceId": source_id,
                            "sourceIds": [source_id],
                            "type": RelationType.SUPPORTED_BY.value,
                            "reviewStatus": statement.reviewStatus.value,
                        },
                    )
            existing_relationships = list(
                session.run(
                    "MATCH ()-[relation]->() WHERE properties(relation)['id'] IN $ids "
                    "RETURN properties(relation)['id'] AS id, type(relation) AS type, properties(relation) AS properties",
                    ids=sorted(expected_relationships),
                )
            )
            seen_relationship_ids: set[str] = set()
            for record in existing_relationships:
                relation_id = record["id"]
                if relation_id in seen_relationship_ids:
                    raise SeedValidationError(f"Neo4j 中存在重复关系 ID：{relation_id}")
                seen_relationship_ids.add(relation_id)
                expected_type, expected_properties = expected_relationships[relation_id]
                actual_properties = record["properties"]
                if record["type"] != expected_type or any(
                    actual_properties.get(key) != value for key, value in expected_properties.items()
                ):
                    raise SeedValidationError(f"Neo4j 已有关系与种子不一致，拒绝覆盖：{relation_id}")

    @staticmethod
    def _seed_transaction(transaction: Any, data: dict[str, Any]) -> None:
        for kind, label in ENTITY_LABELS.items():
            rows = [_as_properties(item) for item in data["entities"] if item.kind is kind]
            if rows:
                transaction.run(
                    f"UNWIND $rows AS row MERGE (entity:Entity:{label} {{id: row.id}}) SET entity += row",
                    rows=rows,
                ).consume()

        for collection, label in (("sources", "Source"), ("statements", "Statement")):
            rows = [_as_properties(item) for item in data[collection]]
            if rows:
                transaction.run(
                    f"UNWIND $rows AS row MERGE (record:{label} {{id: row.id}}) SET record += row",
                    rows=rows,
                ).consume()

        relations_by_type: dict[RelationType, list[dict[str, Any]]] = {}
        for relation in data["relations"]:
            relations_by_type.setdefault(relation.type, []).append(_as_properties(relation))
        for relation_type, rows in relations_by_type.items():
            transaction.run(
                f"""UNWIND $rows AS row
                MATCH (from:Entity {{id: row.fromId}}), (to:Entity {{id: row.toId}})
                MERGE (from)-[relation:{relation_type.value} {{id: row.id}}]->(to)
                SET relation += row""",
                rows=rows,
            ).consume()

        source_links = [
            {
                "id": f"rel.supports.{statement.id.split('.', 1)[1]}.{source_id.split('.', 1)[1]}",
                "statementId": statement.id,
                "sourceId": source_id,
                "sourceIds": [source_id],
                "type": RelationType.SUPPORTED_BY.value,
                "reviewStatus": statement.reviewStatus.value,
            }
            for statement in data["statements"]
            for source_id in statement.sourceIds
        ]
        if source_links:
            transaction.run(
                """UNWIND $rows AS row
                MATCH (statement:Statement {id: row.statementId}), (source:Source {id: row.sourceId})
                MERGE (statement)-[relation:SUPPORTED_BY {id: row.id}]->(source)
                SET relation += row""",
                rows=source_links,
            ).consume()

    def ping(self) -> bool:
        with self.driver.session(database=self.database) as session:
            return session.run("RETURN 1 AS ok").single(strict=True)["ok"] == 1

    @contextmanager
    def _public_session(self):
        with self.driver.session(database=self.database) as session:
            if getattr(self, "course_preview", False):
                yield _CoursePreviewSession(session, self.course_allowed_ids)
            else:
                yield session

    def list_entities(self, q: str | None, kind: EntityKind | None, page: int, size: int) -> dict[str, Any]:
        where = """entity.reviewStatus = 'approved'
        AND ALL(sourceId IN entity.sourceIds WHERE EXISTS {
            MATCH (source:Source {id: sourceId}) WHERE source.reviewStatus = 'approved'
        })
        AND ($kind IS NULL OR entity.kind = $kind)
        AND ($q IS NULL OR toLower(entity.zhName) CONTAINS toLower($q)
            OR toLower(coalesce(entity.enName, '')) CONTAINS toLower($q)
            OR any(alias IN coalesce(entity.aliases, []) WHERE toLower(alias) CONTAINS toLower($q)))"""
        params = {"kind": kind.value if kind else None, "q": q, "skip": (page - 1) * size, "size": size}
        with self._public_session() as session:
            total = session.run(f"MATCH (entity:Entity) WHERE {where} RETURN count(entity) AS total", params).single(strict=True)["total"]
            records = session.run(
                f"MATCH (entity:Entity) WHERE {where} RETURN properties(entity) AS entity "
                "ORDER BY entity.zhName SKIP $skip LIMIT $size",
                params,
            )
            return {"items": [record["entity"] for record in records], "total": total, "page": page}

    def get_entity(self, entity_id: str) -> dict[str, Any] | None:
        with self._public_session() as session:
            record = session.run(
                """MATCH (entity:Entity {id: $entity_id})
                WHERE entity.reviewStatus = 'approved'
                AND ALL(sourceId IN entity.sourceIds WHERE EXISTS {
                    MATCH (source:Source {id: sourceId}) WHERE source.reviewStatus = 'approved'
                })
                RETURN properties(entity) AS entity""",
                entity_id=entity_id,
            ).single()
        if record is None:
            return None
        entity = record["entity"]
        return {
            "entity": entity,
            "sourceIds": entity["sourceIds"],
            "visual": {"sceneId": entity.get("visualSceneId"), "renderMode": entity.get("renderMode")},
        }

    def entity_review_status(self, entity_id: str) -> str | None:
        if self.course_manifest and entity_id not in course_id_set(self.course_manifest, "entityIds"):
            return None
        with self._public_session() as session:
            record = session.run(
                "MATCH (entity:Entity {id: $entity_id}) RETURN entity.reviewStatus AS status",
                entity_id=entity_id,
            ).single()
        return record["status"] if record else None

    def symptom_associations(self, symptom_id: str, depth: int, graph_version: str) -> dict[str, Any] | None:
        relation_filter = self._relation_is_public_query("relation")
        node_filter = "node.reviewStatus = 'approved' AND " + self._source_is_approved_query("node")
        symptom_filter = "symptom.reviewStatus = 'approved' AND " + self._source_is_approved_query("symptom")
        query = f"""MATCH (symptom:Entity {{id: $symptom_id}})
        WHERE {symptom_filter} AND symptom.kind = 'symptom'
        OPTIONAL MATCH p=(condition:Entity)-[relations*1..{depth}]->(symptom)
        WHERE ALL(node IN nodes(p) WHERE {node_filter})
            AND ALL(relation IN relations WHERE {relation_filter} AND type(relation) = 'MAY_PRESENT_WITH')
        WITH symptom, collect(nodes(p)) AS node_paths, collect(relationships(p)) AS relationship_paths
        RETURN symptom, node_paths, relationship_paths"""
        with self._public_session() as session:
            record = session.run(
                query,
                symptom_id=symptom_id,
                relation_types=RELATION_TYPES,
            ).single()
        if record is None:
            return None

        nodes = {record["symptom"]["id"]: self._node_data(record["symptom"])}
        edges: dict[str, dict[str, Any]] = {}
        source_ids: set[str] = set()
        for node_path in record["node_paths"]:
            for node in node_path or []:
                nodes[node["id"]] = self._node_data(node)
        for relationship_path in record["relationship_paths"]:
            for relation in relationship_path or []:
                edge = self._edge_data(relation)
                edges[edge["id"]] = edge
                source_ids.update(edge["sourceIds"])

        symptom = dict(record["symptom"])
        return {
            "symptom": symptom,
            "graph": {
                "nodes": sorted(nodes.values(), key=lambda item: item["id"]),
                "edges": sorted(edges.values(), key=lambda item: item["id"]),
                "sources": self._public_sources(source_ids),
                "graphVersion": graph_version,
            },
            "explanations": ["“可能伴随”仅表示一般知识关联，不代表该表现可以诊断个人疾病。"],
            "nonDiagnostic": True,
        }

    def list_sources(self, q: str | None = None) -> list[dict[str, Any]]:
        with self._public_session() as session:
            records = session.run(
                """MATCH (source:Source)
                WHERE source.reviewStatus = 'approved'
                AND ($q IS NULL OR toLower(source.title) CONTAINS toLower($q))
                RETURN properties(source) AS source ORDER BY source.title LIMIT 100""",
                q=q,
            )
            return [_public_source_data(record["source"]) for record in records]

    def get_source(self, source_id: str) -> dict[str, Any] | None:
        with self._public_session() as session:
            record = session.run(
                "MATCH (source:Source {id: $source_id}) WHERE source.reviewStatus = 'approved' "
                "RETURN properties(source) AS source",
                source_id=source_id,
            ).single()
        return _public_source_data(record["source"]) if record else None

    def source_review_status(self, source_id: str) -> str | None:
        if self.course_manifest and source_id not in course_id_set(self.course_manifest, "sourceIds"):
            return None
        with self._public_session() as session:
            record = session.run(
                "MATCH (source:Source {id: $source_id}) RETURN source.reviewStatus AS status",
                source_id=source_id,
            ).single()
        return record["status"] if record else None

    @staticmethod
    def _source_is_approved_query(alias: str) -> str:
        return (
            f"ALL(sourceId IN {alias}.sourceIds WHERE EXISTS {{ "
            "MATCH (source:Source {id: sourceId}) WHERE source.reviewStatus = 'approved' })"
        )

    @staticmethod
    def _relation_is_public_query(alias: str) -> str:
        return f"""{alias}.reviewStatus = 'approved'
        AND {alias}.type IN $relation_types
        AND size({alias}.sourceIds) > 0
        AND EXISTS {{ MATCH (statement:Statement {{id: {alias}.statementId}})
            WHERE statement.reviewStatus = 'approved' }}
        AND ALL(sourceId IN {alias}.sourceIds WHERE EXISTS {{
            MATCH (statement:Statement {{id: {alias}.statementId}})-[:SUPPORTED_BY]->(source:Source {{id: sourceId}})
            WHERE statement.reviewStatus = 'approved' AND source.reviewStatus = 'approved'
        }})"""

    def stats(self, graph_version: str) -> dict[str, Any]:
        relation_filter = self._relation_is_public_query("relation")
        entity_filter = "entity.reviewStatus = 'approved' AND " + self._source_is_approved_query("entity")
        with self._public_session() as session:
            record = session.run(
                f"""CALL () {{ MATCH (entity:Entity) WHERE {entity_filter} RETURN count(entity) AS entityCount }}
                CALL () {{ MATCH (from:Entity)-[relation]->(to:Entity)
                    WHERE {relation_filter} AND from.reviewStatus = 'approved' AND to.reviewStatus = 'approved'
                    RETURN count(relation) AS relationCount }}
                CALL () {{ MATCH (source:Source) WHERE source.reviewStatus = 'approved'
                    RETURN count(source) AS sourceCount }}
                RETURN entityCount, relationCount, sourceCount""",
                relation_types=RELATION_TYPES,
            ).single(strict=True)
        return {
            "entityCount": record["entityCount"],
            "relationCount": record["relationCount"],
            "sourceCount": record["sourceCount"],
            "graphVersion": graph_version,
        }

    @staticmethod
    def _node_data(node: Any) -> dict[str, Any]:
        return {
            "id": node["id"],
            "kind": node["kind"],
            "label": node["zhName"],
            "renderMode": node.get("renderMode"),
        }

    @staticmethod
    def _edge_data(relation: Any) -> dict[str, Any]:
        return {
            "id": relation["id"],
            "fromId": relation.start_node["id"],
            "toId": relation.end_node["id"],
            "type": relation.type,
            "statementId": relation["statementId"],
            "sourceIds": relation["sourceIds"],
        }

    def _public_sources(self, source_ids: set[str]) -> list[dict[str, Any]]:
        if not source_ids:
            return []
        with self._public_session() as session:
            records = session.run(
                """MATCH (source:Source) WHERE source.id IN $ids AND source.reviewStatus = 'approved'
                RETURN properties(source) AS source ORDER BY source.title""",
                ids=sorted(source_ids),
            )
            return [_public_source_data(record["source"]) for record in records]

    def neighborhood(self, entity_id: str, depth: int, limit: int, graph_version: str) -> dict[str, Any] | None:
        relation_filter = self._relation_is_public_query("relation")
        node_filter = "node.reviewStatus = 'approved' AND " + self._source_is_approved_query("node")
        start_filter = "start.reviewStatus = 'approved' AND " + self._source_is_approved_query("start")
        query = f"""MATCH (start:Entity {{id: $entity_id}})
        WHERE {start_filter}
        OPTIONAL MATCH p=(start)-[relations*1..{depth}]-(target:Entity)
        WHERE ALL(node IN nodes(p) WHERE {node_filter})
            AND ALL(relation IN relations WHERE {relation_filter})
        WITH start, p ORDER BY length(p) LIMIT $limit
        RETURN start, collect(nodes(p)) AS node_paths, collect(relationships(p)) AS relationship_paths"""
        with self._public_session() as session:
            record = session.run(query, entity_id=entity_id, limit=limit, relation_types=RELATION_TYPES).single()
        if record is None:
            return None
        node_map = {record["start"]["id"]: self._node_data(record["start"])}
        edges_by_id: dict[str, dict[str, Any]] = {}
        source_ids: set[str] = set()
        for path_nodes in record["node_paths"]:
            for node in path_nodes or []:
                node_map[node["id"]] = self._node_data(node)
        for path_relations in record["relationship_paths"]:
            for relation in path_relations or []:
                edge = self._edge_data(relation)
                edges_by_id[edge["id"]] = edge
                source_ids.update(edge["sourceIds"])
        return {
            "nodes": sorted(node_map.values(), key=lambda item: item["id"]),
            "edges": sorted(edges_by_id.values(), key=lambda item: item["id"]),
            "sources": self._public_sources(source_ids),
            "graphVersion": graph_version,
        }

    def neighborhood_with_evidence(
        self,
        entity_id: str,
        depth: int,
        limit: int,
        graph_version: str,
    ) -> dict[str, Any] | None:
        graph = self.neighborhood(entity_id, depth, limit, graph_version)
        if graph is None:
            return None
        statement_ids = sorted({edge["statementId"] for edge in graph["edges"]})
        if not statement_ids:
            return {"graph": graph, "statements": []}
        with self._public_session() as session:
            records = session.run(
                """MATCH (statement:Statement)
                WHERE statement.id IN $statement_ids AND statement.reviewStatus = 'approved'
                    AND ALL(sourceId IN statement.sourceIds WHERE EXISTS {
                        MATCH (source:Source {id: sourceId}) WHERE source.reviewStatus = 'approved'
                    })
                RETURN statement.id AS id, statement.textZh AS textZh,
                    statement.sourceIds AS sourceIds, statement.revision AS revision
                ORDER BY statement.id LIMIT $limit""",
                statement_ids=statement_ids,
                limit=min(max(limit, 1), 60),
            )
            statements = [
                {
                    "id": record["id"],
                    "textZh": record["textZh"],
                    "sourceIds": record["sourceIds"],
                    "revision": record["revision"],
                }
                for record in records
            ]
        return {"graph": graph, "statements": statements}

    def find_path(self, from_id: str, to_id: str, max_depth: int) -> dict[str, Any]:
        if from_id == to_id:
            with self._public_session() as session:
                record = session.run(
                    f"MATCH (node:Entity {{id: $entity_id}}) WHERE node.reviewStatus = 'approved' AND {self._source_is_approved_query('node')} RETURN node",
                    entity_id=from_id,
                ).single()
            nodes = [self._node_data(record["node"])] if record else []
            return {"nodes": nodes, "edges": [], "found": bool(nodes)}

        relation_filter = self._relation_is_public_query("relation")
        node_filter = "node.reviewStatus = 'approved' AND " + self._source_is_approved_query("node")
        query = f"""MATCH (start:Entity {{id: $from_id}}), (finish:Entity {{id: $to_id}})
        WHERE start.reviewStatus = 'approved' AND finish.reviewStatus = 'approved'
            AND {self._source_is_approved_query('start')} AND {self._source_is_approved_query('finish')}
        MATCH p=(start)-[relations*1..{max_depth}]->(finish)
        WHERE ALL(node IN nodes(p) WHERE {node_filter})
            AND ALL(relation IN relations WHERE {relation_filter})
        RETURN nodes(p) AS nodes, relationships(p) AS relations ORDER BY length(p) LIMIT 1"""
        with self._public_session() as session:
            record = session.run(query, from_id=from_id, to_id=to_id, relation_types=RELATION_TYPES).single()
        if record is None:
            return {"nodes": [], "edges": [], "found": False}
        return {
            "nodes": [self._node_data(node) for node in record["nodes"]],
            "edges": [self._edge_data(relation) for relation in record["relations"]],
            "found": True,
        }

    def assert_consistency(self) -> dict[str, Any]:
        with self.driver.session(database=self.database) as session:
            record = session.run(
                """CALL () { MATCH (entity:Entity) RETURN count(entity) AS entityCount }
                CALL () { MATCH (source:Source) RETURN count(source) AS sourceCount }
                CALL () { MATCH (statement:Statement) RETURN count(statement) AS statementCount }
                CALL () { MATCH ()-[relation]->() WHERE relation.type IN $relation_types
                    RETURN count(relation) AS relationCount }
                CALL () { MATCH (entity:Entity)
                    WHERE any(sourceId IN entity.sourceIds WHERE NOT EXISTS {
                        MATCH (:Source {id: sourceId}) }) RETURN count(entity) AS entitiesWithMissingSources }
                CALL () { MATCH (statement:Statement)
                    WHERE any(sourceId IN statement.sourceIds WHERE NOT EXISTS {
                        MATCH (statement)-[:SUPPORTED_BY]->(:Source {id: sourceId})
                    }) RETURN count(statement) AS statementsWithMissingSourceLinks }
                CALL () { MATCH (from:Entity)-[relation]->(to:Entity)
                    WHERE relation.type IN $relation_types AND (
                        NOT EXISTS { MATCH (:Statement {id: relation.statementId}) }
                        OR any(sourceId IN relation.sourceIds WHERE NOT EXISTS {
                            MATCH (:Source {id: sourceId}) })
                        OR any(sourceId IN relation.sourceIds WHERE NOT EXISTS {
                            MATCH (statement:Statement {id: relation.statementId})-[:SUPPORTED_BY]->(:Source {id: sourceId})
                        })
                    ) RETURN count(relation) AS relationsWithMissingEvidence }
                RETURN entityCount, sourceCount, statementCount, relationCount,
                    entitiesWithMissingSources, statementsWithMissingSourceLinks, relationsWithMissingEvidence""",
                relation_types=RELATION_TYPES,
            ).single(strict=True)
        result = dict(record)
        if (
            result["entitiesWithMissingSources"]
            or result["statementsWithMissingSourceLinks"]
            or result["relationsWithMissingEvidence"]
        ):
            raise RuntimeError("图谱存在缺失来源或 Statement 的实体/关系")
        return result


def seed_report(data: dict[str, Any]) -> dict[str, Any]:
    status_counts = Counter(
        item.reviewStatus.value
        for group in (data["sources"], data["statements"], data["entities"], data["relations"])
        for item in group
    )
    return {
        "result": "PASS",
        "seedHash": data["seedHash"],
        "graphVersion": data["graphVersion"],
        "sourceCount": len(data["sources"]),
        "statementCount": len(data["statements"]),
        "entityCount": len(data["entities"]),
        "relationCount": len(data["relations"]),
        "reviewStatusCounts": dict(sorted(status_counts.items())),
    }


def load_graph_version() -> str:
    try:
        return load_seed_data()["graphVersion"]
    except (OSError, json.JSONDecodeError, SeedValidationError):
        return "unavailable"


__all__ = [
    "GraphRepository",
    "Neo4jError",
    "RELATION_TYPES",
    "SEED_DIR",
    "SeedValidationError",
    "load_graph_version",
    "load_seed_data",
    "seed_report",
]
