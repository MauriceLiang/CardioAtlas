from __future__ import annotations

import os
import unittest

from fastapi.testclient import TestClient

from app.graph import GraphRepository, load_seed_data
from app.main import app

HAS_NEO4J_CONFIG = all(
    os.getenv(name) for name in ("NEO4J_URI", "NEO4J_USERNAME", "NEO4J_PASSWORD")
)


@unittest.skipUnless(HAS_NEO4J_CONFIG, "设置本机 Neo4j 环境变量后运行真实集成测试")
class Neo4jSprintOneIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.repository = GraphRepository.from_env()
        if cls.repository is None:
            raise RuntimeError("Neo4j 配置在测试开始时不可用")
        cls.server = cls.repository.verify()
        cls.seed_data = load_seed_data()
        cls.repository.seed(cls.seed_data)

    @classmethod
    def tearDownClass(cls) -> None:
        if getattr(cls, "repository", None) is not None:
            cls.repository.close()

    def _seed_counts(self) -> tuple[int, int, int, int]:
        with self.repository.driver.session(database=self.repository.database) as session:
            record = session.run(
                """MATCH (entity:Entity) WHERE entity.id IN $entity_ids WITH count(entity) AS entities
                MATCH (source:Source) WHERE source.id IN $source_ids WITH entities, count(source) AS sources
                MATCH (statement:Statement) WHERE statement.id IN $statement_ids WITH entities, sources, count(statement) AS statements
                MATCH ()-[relation]->() WHERE relation.id IN $relation_ids
                RETURN entities, sources, statements, count(relation) AS relations""",
                entity_ids=[item.id for item in self.seed_data["entities"]],
                source_ids=[item.id for item in self.seed_data["sources"]],
                statement_ids=[item.id for item in self.seed_data["statements"]],
                relation_ids=[item.id for item in self.seed_data["relations"]],
            ).single(strict=True)
        return record["entities"], record["sources"], record["statements"], record["relations"]

    def test_real_schema_seed_is_idempotent_and_evidence_is_traceable(self):
        before = self._seed_counts()
        expected_counts = tuple(
            len(self.seed_data[key])
            for key in ("entities", "sources", "statements", "relations")
        )
        first = self.repository.seed(self.seed_data)
        after_first = self._seed_counts()
        second = self.repository.seed(self.seed_data)
        after_second = self._seed_counts()

        self.assertEqual(before, expected_counts)
        self.assertEqual(after_first, before)
        self.assertEqual(after_second, before)
        self.assertEqual(first["seedHash"], second["seedHash"])
        expected_review_counts: dict[str, int] = {}
        for key in ("entities", "sources", "statements", "relations"):
            for item in self.seed_data[key]:
                status = item.reviewStatus.value
                expected_review_counts[status] = expected_review_counts.get(status, 0) + 1
        self.assertEqual(first["reviewStatusCounts"], expected_review_counts)
        consistency = self.repository.assert_consistency()
        self.assertEqual(consistency["entitiesWithMissingSources"], 0)
        self.assertEqual(consistency["relationsWithMissingEvidence"], 0)

        with self.repository.driver.session(database=self.repository.database) as session:
            row = session.run(
                """MATCH (condition:Entity {id: 'condition.coronary_heart_disease'})
                -[relation:MAY_PRESENT_WITH]->(symptom:Entity {id: 'symptom.chest_discomfort'})
                MATCH (statement:Statement {id: relation.statementId})-[:SUPPORTED_BY]->(source:Source)
                RETURN relation.id AS relationId, statement.id AS statementId, source.id AS sourceId"""
            ).single(strict=True)
            reverse_count = session.run(
                """MATCH (:Entity {id: 'symptom.chest_discomfort'})
                -[:MAY_PRESENT_WITH]->(:Entity {id: 'condition.coronary_heart_disease'})
                RETURN count(*) AS total"""
            ).single(strict=True)["total"]
        self.assertEqual(row["relationId"], "rel.chd_may_present_with_chest_discomfort")
        self.assertEqual(row["statementId"], "statement.chd_may_include_chest_discomfort")
        self.assertEqual(row["sourceId"], "source.nhlbi_chd_symptoms")
        self.assertEqual(reverse_count, 0)
        self.assertIsNone(
            self.repository.symptom_associations(
                "symptom.chest_discomfort", 2, self.seed_data["graphVersion"]
            )
        )

    def test_live_api_reports_review_gate_without_publishing_drafts(self):
        with TestClient(app) as client:
            health = client.get("/api/v1/health")
            entities = client.get("/api/v1/catalog/entities")
            sources = client.get("/api/v1/catalog/sources")
            symptoms = client.get("/api/v1/symptoms")
            mechanisms = client.get("/api/v1/mechanisms")
            topics = client.get("/api/v1/present/topics")
            draft_symptom_associations = client.get(
                "/api/v1/symptoms/symptom.chest_discomfort/associations"
            )
            draft_mechanism = client.get("/api/v1/mechanisms/mechanism.coronary_stenosis")
            missing_scene = client.get("/api/v1/visual/scenes/scene.coronary_stenosis")
            missing_topic = client.get("/api/v1/present/topics/topic.coronary_stenosis")
            missing_handout = client.get("/api/v1/present/topics/topic.coronary_stenosis/handout")
            invalid_audience = client.get(
                "/api/v1/present/topics/topic.coronary_stenosis?audience=child"
            )
            invalid_symptom_depth = client.get(
                "/api/v1/symptoms/symptom.chest_discomfort/associations?depth=3"
            )
            stats = client.get("/api/v1/graph/stats")
            draft_entity = client.get("/api/v1/catalog/entities/anatomy.left_coronary_artery")
            draft_graph = client.get(
                "/api/v1/graph/neighborhood",
                params={"entity_id": "anatomy.left_coronary_artery", "depth": 1},
            )
            visual = client.get("/api/v1/visual/manifest")

        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json()["data"]["services"]["graph"], "ok")
        self.assertEqual(health.json()["data"]["services"]["content"], "awaiting_review")
        self.assertEqual(entities.json()["data"]["items"], [])
        self.assertEqual(sources.json()["data"]["items"], [])
        self.assertEqual(symptoms.json()["data"]["items"], [])
        self.assertIn("不用于诊断", symptoms.json()["data"]["safetyNotice"])
        self.assertEqual(mechanisms.json()["data"]["items"], [])
        self.assertEqual(topics.json()["data"]["items"], [])
        self.assertEqual(draft_symptom_associations.status_code, 404)
        self.assertEqual(draft_symptom_associations.json()["error"]["code"], "CONTENT_NOT_APPROVED")
        self.assertEqual(draft_mechanism.status_code, 404)
        self.assertEqual(draft_mechanism.json()["error"]["code"], "CONTENT_NOT_APPROVED")
        self.assertEqual(missing_scene.status_code, 404)
        self.assertEqual(missing_topic.status_code, 404)
        self.assertEqual(missing_handout.status_code, 404)
        self.assertEqual(invalid_audience.status_code, 422)
        self.assertEqual(invalid_audience.json()["error"]["code"], "INVALID_INPUT")
        self.assertEqual(invalid_symptom_depth.status_code, 422)
        self.assertEqual(invalid_symptom_depth.json()["error"]["code"], "INVALID_INPUT")
        self.assertEqual(
            {key: stats.json()["data"][key] for key in ("entityCount", "relationCount", "sourceCount")},
            {"entityCount": 0, "relationCount": 0, "sourceCount": 0},
        )
        self.assertEqual(draft_entity.status_code, 404)
        self.assertEqual(draft_entity.json()["error"]["code"], "CONTENT_NOT_APPROVED")
        self.assertEqual(draft_graph.status_code, 404)
        self.assertEqual(draft_graph.json()["error"]["code"], "CONTENT_NOT_APPROVED")
        self.assertEqual(visual.json()["data"]["meshMappings"], [])


if __name__ == "__main__":
    unittest.main()
