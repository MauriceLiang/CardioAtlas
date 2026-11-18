from __future__ import annotations

import unittest

from app.migrations import Migration, MigrationError, pending_migrations


class MigrationPlanTests(unittest.TestCase):
    def test_fresh_database_selects_initial_schema_migration(self) -> None:
        pending = pending_migrations("0.0.0")
        self.assertEqual([item.version for item in pending], ["1.3.0"])

    def test_current_database_has_no_pending_migrations(self) -> None:
        self.assertEqual(pending_migrations("1.3.0"), ())

    def test_newer_database_is_not_downgraded(self) -> None:
        with self.assertRaisesRegex(MigrationError, "newer than this application"):
            pending_migrations("1.4.0")

    def test_missing_version_hop_is_rejected(self) -> None:
        registry = (
            Migration("0.0.0", "1.2.0", "legacy", ()),
            Migration("1.3.0", "1.4.0", "later", ()),
        )
        with self.assertRaisesRegex(MigrationError, "no unique migration path"):
            pending_migrations("0.0.0", registry)


if __name__ == "__main__":
    unittest.main()
