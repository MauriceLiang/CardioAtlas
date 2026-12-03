from __future__ import annotations

import importlib.util
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch


STARTUP_PATH = Path(__file__).resolve().parents[2] / "scripts" / "start-platform.py"
STARTUP_SPEC = importlib.util.spec_from_file_location("cardioatlas_start_platform", STARTUP_PATH)
assert STARTUP_SPEC is not None and STARTUP_SPEC.loader is not None
STARTUP = importlib.util.module_from_spec(STARTUP_SPEC)
STARTUP_SPEC.loader.exec_module(STARTUP)


class StartupBootstrapTests(unittest.TestCase):
    def test_startup_validates_and_imports_all_formal_data_before_serving(self) -> None:
        environment = {"NEO4J_URI": "bolt://127.0.0.1:7687", "NEO4J_PASSWORD": "local"}
        with patch.object(STARTUP.subprocess, "run") as run:
            STARTUP.initialize_project_data(environment)

        modules_and_args = [
            (call.args[0][5], call.args[0][6:])
            for call in run.call_args_list
        ]
        self.assertEqual(
            modules_and_args,
            [
                ("scripts.validate_corpus", []),
                ("scripts.validate_content", []),
                ("scripts.verify_asset", []),
                ("scripts.seed_graph", ["--dry-run"]),
                ("scripts.migrate", []),
                ("scripts.seed_graph", []),
                ("scripts.assert_consistency", []),
                ("scripts.build_index", []),
            ],
        )
        self.assertTrue(all(call.kwargs["check"] for call in run.call_args_list))
        self.assertTrue(all(call.kwargs["cwd"] == STARTUP.BACKEND_DIR for call in run.call_args_list))
        self.assertTrue(all(call.kwargs["env"] is environment for call in run.call_args_list))

    def test_startup_stops_before_serving_when_data_initialization_fails(self) -> None:
        with patch.object(
            STARTUP.subprocess,
            "run",
            side_effect=subprocess.CalledProcessError(1, ["uv", "run"]),
        ) as run:
            with self.assertRaises(STARTUP.StartupError):
                STARTUP.initialize_project_data({})

        run.assert_called_once()


if __name__ == "__main__":
    unittest.main()
