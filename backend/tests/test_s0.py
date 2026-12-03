import json
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.assets import verify_model_asset
from app.content import SceneCatalogRecord, SceneCatalogStep
from app.contracts import (
    Entity,
    EntityKind,
    ErrorCode,
    KnowledgeChunk,
    Relation,
    SourceRecord,
    StatementRecord,
    VisualAction,
    VisualActionType,
)
from app.main import app
from scripts.validate_content import build_report as build_content_validation_report
from scripts.verify_openapi_contract import compare_openapi_contract


class SprintZeroTests(unittest.TestCase):
    def test_health_envelope_reports_actual_degraded_state(self):
        with patch.dict("os.environ", {"VECTOR_SEARCH_ENABLED": "false", "LLM_ENABLED": "false"}):
            with TestClient(app) as client:
                response = client.get("/api/v1/health")

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(set(body), {"data", "meta"})
        self.assertEqual(body["data"]["status"], "degraded")
        self.assertEqual(body["data"]["services"]["api"], "ok")
        self.assertIn(body["data"]["services"]["graph"], {"ok", "not_configured", "unavailable"})
        self.assertEqual(body["data"]["services"]["content"], "loaded")
        self.assertEqual(body["data"]["services"]["visual_asset"], "verified")
        self.assertEqual(body["data"]["services"]["retrieval"], "ready")
        self.assertEqual(body["data"]["services"]["vector_search"], "not_configured")
        self.assertEqual(body["data"]["services"]["llm"], "disabled")
        self.assertEqual(body["meta"]["schema_version"], "1.3.0")
        self.assertEqual(response.headers["x-request-id"], body["meta"]["request_id"])

    def test_unknown_path_uses_failure_envelope(self):
        with TestClient(app) as client:
            response = client.get("/api/v1/not-a-route")

        self.assertEqual(response.status_code, 404)
        body = response.json()
        self.assertEqual(set(body), {"error", "meta"})
        self.assertEqual(body["error"]["code"], "NOT_FOUND")
        self.assertTrue(body["meta"]["request_id"])

    def test_generated_openapi_is_served_under_the_api_prefix(self):
        with TestClient(app) as client:
            response = client.get("/api/v1/openapi.json")

        self.assertEqual(response.status_code, 200)
        self.assertIn("/api/v1/health", response.json()["paths"])

    def test_cors_allows_only_the_configured_frontend_origin(self):
        with TestClient(app) as client:
            allowed = client.options(
                "/api/v1/health",
                headers={
                    "Origin": "http://127.0.0.1:5174",
                    "Access-Control-Request-Method": "GET",
                },
            )
            denied = client.options(
                "/api/v1/health",
                headers={
                    "Origin": "https://untrusted.example",
                    "Access-Control-Request-Method": "GET",
                },
            )

        self.assertEqual(allowed.headers["access-control-allow-origin"], "http://127.0.0.1:5174")
        self.assertNotIn("access-control-allow-origin", denied.headers)

    def test_generated_openapi_health_matches_machine_contract(self):
        result = compare_openapi_contract()
        self.assertEqual(result["result"], "PASS")
        self.assertIn("/api/v1/health", result["checkedPaths"])
        self.assertEqual(result["checkedOperationCount"], 23)
        self.assertEqual(result["unimplementedContractPaths"], 0)

    def test_actual_model_and_coronary_mappings_match_hash(self):
        audit = verify_model_asset()
        self.assertEqual(audit["sha256"], "738f4ef251728c2d52e9abb00191efa0e7d1f1b4079dc0a5451855130b49a946")
        self.assertEqual(audit["meshCount"], 51)
        self.assertIn("VH_M_left_coronary_artery", audit["meshNames"])
        self.assertIn("VH_M_right_coronary_artery", audit["meshNames"])
        self.assertEqual(audit["showcaseAsset"]["sha256"], "5ca211d7ced50856a70cdd0df58e38e1ba3091b2007676d62b5f393ba5629ab7")
        self.assertEqual(audit["showcaseAsset"]["meshCount"], 1)

    def test_runtime_types_follow_machine_contract_not_conflicting_example(self):
        root = Path(__file__).resolve().parents[2]
        contracts = [
            ("entity.schema.json", Entity),
            ("relation.schema.json", Relation),
            ("source.schema.json", SourceRecord),
            ("statement.schema.json", StatementRecord),
            ("knowledge_chunk.schema.json", KnowledgeChunk),
            ("visual_action.schema.json", VisualAction),
        ]
        for filename, model in contracts:
            schema = json.loads((root / "contracts" / filename).read_text(encoding="utf-8"))
            self.assertEqual(set(schema["required"]), {
                name for name, field in model.model_fields.items() if field.is_required()
            })
            self.assertEqual(set(schema["properties"]), set(model.model_fields))
            self.assertEqual(model.model_config["extra"], "forbid")

        with self.assertRaises(ValidationError):
            VisualAction(
                type="none",
                targetId="anatomy.left_coronary_artery",
                actionId="not-in-contract",
            )

    def test_content_validator_reports_owner_published_data_without_claiming_clinical_review(self):
        report = build_content_validation_report()

        self.assertEqual(report["result"], "PASS", report["errors"])
        self.assertGreaterEqual(report["recordCounts"]["knowledgeChunks"], 15)
        self.assertTrue(report["publicationEligible"])
        self.assertEqual(report["publicationStatus"], "formal")
        self.assertEqual(report["reviewStatusCounts"], {"approved": 627})
        self.assertIn("No clinician review is claimed", report["medicalReview"])

    def test_scene_content_type_matches_machine_schema(self):
        root = Path(__file__).resolve().parents[2]
        contract_models = [
            ("scene_catalog.schema.json", SceneCatalogRecord, SceneCatalogStep),
        ]
        for filename, model, step_model in contract_models:
            schema = json.loads((root / "contracts" / filename).read_text(encoding="utf-8"))
            self.assertEqual(set(schema["properties"]), set(model.model_fields))
            self.assertEqual(
                set(schema["required"]),
                {name for name, field in model.model_fields.items() if field.is_required()},
            )
            step_schema = schema["properties"]["steps"]["items"]
            self.assertEqual(set(step_schema["properties"]), set(step_model.model_fields))
            self.assertEqual(
                set(step_schema["required"]),
                {name for name, field in step_model.model_fields.items() if field.is_required()},
            )
        visual_action = json.loads((root / "contracts" / "visual_action.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(set(visual_action["properties"]), set(VisualAction.model_fields))
        self.assertEqual(
            set(visual_action["required"]),
            {name for name, field in VisualAction.model_fields.items() if field.is_required()},
        )

    def test_registry_values_match_runtime_contract_enums(self):
        root = Path(__file__).resolve().parents[2]
        registry = json.loads((root / "data" / "registries" / "canonical_ids.json").read_text(encoding="utf-8"))
        self.assertEqual(set(registry["visualActionTypes"]), {item.value for item in VisualActionType})
        self.assertEqual(set(registry["errorCodes"]), {item.value for item in ErrorCode})
        self.assertEqual(set(registry["entityKinds"]), {item.value for item in EntityKind})


if __name__ == "__main__":
    unittest.main()
