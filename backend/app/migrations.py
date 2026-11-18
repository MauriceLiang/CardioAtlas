from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.contracts import RelationType

SCHEMA_VERSION = "1.3.0"
INITIAL_SCHEMA_VERSION = "0.0.0"
SCHEMA_STATE_ID = "cardioatlas"


class MigrationError(RuntimeError):
    pass


@dataclass(frozen=True)
class Migration:
    from_version: str
    version: str
    name: str
    statements: tuple[str, ...]


def _version_tuple(value: str) -> tuple[int, int, int]:
    try:
        parts = tuple(int(part) for part in value.split("."))
    except ValueError as exc:
        raise MigrationError(f"invalid schema version: {value}") from exc
    if len(parts) != 3 or any(part < 0 for part in parts):
        raise MigrationError(f"invalid schema version: {value}")
    return parts  # type: ignore[return-value]


_relation_constraints = tuple(
    "CREATE CONSTRAINT relation_{}_id IF NOT EXISTS FOR ()-[r:{}]-() REQUIRE r.id IS UNIQUE".format(
        relation_type.value.lower(), relation_type.value
    )
    for relation_type in RelationType
)

MIGRATIONS = (
    Migration(
        from_version=INITIAL_SCHEMA_VERSION,
        version=SCHEMA_VERSION,
        name="initialize_unique_ids_and_schema_ledger",
        statements=(
            "CREATE CONSTRAINT entity_id IF NOT EXISTS FOR (n:Entity) REQUIRE n.id IS UNIQUE",
            "CREATE CONSTRAINT source_id IF NOT EXISTS FOR (n:Source) REQUIRE n.id IS UNIQUE",
            "CREATE CONSTRAINT statement_id IF NOT EXISTS FOR (n:Statement) REQUIRE n.id IS UNIQUE",
            *_relation_constraints,
        ),
    ),
)


def pending_migrations(current_version: str, migrations: tuple[Migration, ...] = MIGRATIONS) -> tuple[Migration, ...]:
    current_key = _version_tuple(current_version)
    ordered = tuple(sorted(migrations, key=lambda item: _version_tuple(item.version)))
    if ordered and current_key > _version_tuple(ordered[-1].version):
        raise MigrationError(
            f"database schema {current_version} is newer than this application supports ({ordered[-1].version})"
        )

    pending: list[Migration] = []
    while ordered and current_key < _version_tuple(ordered[-1].version):
        candidates = [item for item in ordered if item.from_version == ".".join(map(str, current_key))]
        if len(candidates) != 1:
            raise MigrationError(f"no unique migration path from schema version {'.'.join(map(str, current_key))}")
        migration = candidates[0]
        pending.append(migration)
        current_key = _version_tuple(migration.version)
    return tuple(pending)


def _record_migration(
    transaction: Any,
    migration: Migration,
) -> bool:
    record = transaction.run(
        "MERGE (state:SchemaState {id: $state_id}) "
        "ON CREATE SET state.currentVersion = $from_version "
        "SET state.lockRevision = coalesce(state.lockRevision, 0) + 1 "
        "RETURN state.currentVersion AS current_version",
        state_id=SCHEMA_STATE_ID,
        from_version=migration.from_version,
    ).single(strict=True)
    current_version = record["current_version"]
    if current_version == migration.version:
        return False
    if current_version != migration.from_version:
        raise MigrationError(
            f"schema changed while applying {migration.version}: expected {migration.from_version}, found {current_version}"
        )

    transaction.run(
        "MERGE (migration:SchemaMigration {version: $version}) "
        "ON CREATE SET migration.name = $name, migration.appliedAt = datetime()",
        version=migration.version,
        name=migration.name,
    ).consume()
    transaction.run(
        "MATCH (state:SchemaState {id: $state_id}) "
        "SET state.currentVersion = $version, state.updatedAt = datetime()",
        state_id=SCHEMA_STATE_ID,
        version=migration.version,
    ).consume()
    return True


def apply_schema_migrations(repository: Any) -> dict[str, Any]:
    applied: list[str] = []
    with repository.driver.session(database=repository.database) as session:
        session.run(
            "CREATE CONSTRAINT schema_state_id IF NOT EXISTS FOR (n:SchemaState) REQUIRE n.id IS UNIQUE"
        ).consume()
        session.run(
            "CREATE CONSTRAINT schema_migration_version IF NOT EXISTS FOR (n:SchemaMigration) REQUIRE n.version IS UNIQUE"
        ).consume()
        record = session.run(
            "MATCH (state:SchemaState {id: $state_id}) RETURN state.currentVersion AS version",
            state_id=SCHEMA_STATE_ID,
        ).single()
        current_version = record["version"] if record else INITIAL_SCHEMA_VERSION
        for migration in pending_migrations(current_version):
            for statement in migration.statements:
                session.run(statement).consume()
            changed = session.execute_write(_record_migration, migration)
            if changed:
                applied.append(migration.version)
        final_record = session.run(
            "MATCH (state:SchemaState {id: $state_id}) RETURN state.currentVersion AS version",
            state_id=SCHEMA_STATE_ID,
        ).single()
        final_version = final_record["version"] if final_record else current_version
    return {
        "schemaVersion": final_version,
        "appliedMigrations": applied,
        "result": "PASS",
    }
