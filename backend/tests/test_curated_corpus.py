from __future__ import annotations

import copy
import json
import unittest

from pydantic import ValidationError

from app.curated import CuratedSourceDocument, chunk_id_for, load_curated_documents, source_slug
from app.graph import PROJECT_ROOT
from scripts.validate_corpus import build_curated_report


class CuratedCorpusTests(unittest.TestCase):
    def setUp(self) -> None:
        self.payload = json.loads(
            (PROJECT_ROOT / "data" / "corpus" / "source.nhlbi_chd_symptoms.json").read_text(encoding="utf-8")
        )

    def test_pilot_corpus_passes(self) -> None:
        report = build_curated_report()
        self.assertEqual(report["result"], "PASS", report.get("errors"))
        self.assertEqual(report["documentCount"], len(load_curated_documents(PROJECT_ROOT)))
        symptom_document = next(
            item for item in report["documents"] if item["sourceId"] == "source.nhlbi_chd_symptoms"
        )
        self.assertEqual(symptom_document["chunkIds"], [
            "chunk.nhlbi_chd_symptoms.symptom_spectrum",
            "chunk.nhlbi_chd_symptoms.silent_chd",
            "chunk.nhlbi_chd_symptoms.nhlbi_abdominal_and_indigestion_signals",
            "chunk.nhlbi_chd_symptoms.silent_and_exertional_ischemia",
        ])

    def test_document_must_be_draft(self) -> None:
        payload = copy.deepcopy(self.payload)
        payload["reviewStatus"] = "approved"
        with self.assertRaises(ValidationError):
            CuratedSourceDocument.model_validate(payload)

    def test_invalid_section_key_is_rejected(self) -> None:
        payload = copy.deepcopy(self.payload)
        payload["sections"][0]["sectionKey"] = "Bad-Key"
        with self.assertRaises(ValidationError):
            CuratedSourceDocument.model_validate(payload)

    def test_duplicate_section_is_reported(self) -> None:
        payload = copy.deepcopy(self.payload)
        payload["sections"].append(copy.deepcopy(payload["sections"][0]))
        document = CuratedSourceDocument.model_validate(payload)
        report = build_curated_report(documents=[document])
        self.assertEqual(report["result"], "FAIL")
        self.assertTrue(any("重复 sectionKey" in error for error in report["errors"]))

    def test_source_url_mismatch_is_reported(self) -> None:
        payload = copy.deepcopy(self.payload)
        payload["url"] = "https://example.com/not-the-registered-source"
        document = CuratedSourceDocument.model_validate(payload)
        report = build_curated_report(documents=[document])
        self.assertEqual(report["result"], "FAIL")
        self.assertTrue(any("URL 与来源登记不一致" in error for error in report["errors"]))
        self.assertTrue(any("allowlist" in error for error in report["errors"]))

    def test_chunk_ids_are_deterministic(self) -> None:
        document = next(
            item for item in load_curated_documents(PROJECT_ROOT)
            if item.sourceId == "source.nhlbi_chd_symptoms"
        )
        self.assertEqual(
            chunk_id_for(document, document.sections[0]),
            "chunk.nhlbi_chd_symptoms.symptom_spectrum",
        )
        self.assertEqual(source_slug("source.nhlbi_chd_symptoms"), "nhlbi_chd_symptoms")

    def test_missing_statement_is_reported(self) -> None:
        payload = copy.deepcopy(self.payload)
        payload["sections"][0]["statementIds"].append("statement.does_not_exist")
        document = CuratedSourceDocument.model_validate(payload)
        report = build_curated_report(documents=[document])
        self.assertEqual(report["result"], "FAIL")
        self.assertTrue(any("不存在的 Statement" in error for error in report["errors"]))

    def test_source_host_allowlist_matches_registry(self) -> None:
        from app.course_manifest import load_course_manifest

        manifest = load_course_manifest(PROJECT_ROOT)
        registry = json.loads(
            (PROJECT_ROOT / "data" / "registries" / "source_host_allowlist.json").read_text(encoding="utf-8")
        )
        self.assertEqual(
            set(manifest["sourceHostAllowlist"]),
            {entry["hostname"] for entry in registry["hosts"]},
        )


if __name__ == "__main__":
    unittest.main()
