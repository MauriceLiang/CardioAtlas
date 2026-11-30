#!/usr/bin/env bash
set -euo pipefail

NEO4J_VERSION="5.26.33"
NEO4J_ARCHIVE="neo4j-community-${NEO4J_VERSION}-unix.tar.gz"
# SHA-256 of the official Neo4j Community Unix archive.
NEO4J_SHA256="db8f7ab2eab05109c87d8bb2096e14100532e5701a76d56257f06301569b6c26"
NEO4J_DOWNLOAD_URL="https://dist.neo4j.org/${NEO4J_ARCHIVE}"
TEMP_ROOT="${RUNNER_TEMP:-${TMPDIR:-/tmp}}"
ARCHIVE_PATH="$TEMP_ROOT/$NEO4J_ARCHIVE"
NEO4J_HOME="$TEMP_ROOT/neo4j-community-$NEO4J_VERSION"

if [[ -z "${NEO4J_PASSWORD:-}" ]]; then
  echo "NEO4J_PASSWORD must be set before starting the CI database." >&2
  exit 1
fi

for tool in curl tar sha256sum java; do
  command -v "$tool" >/dev/null 2>&1 || {
    echo "Required tool not found: $tool" >&2
    exit 1
  }
done

curl --fail --silent --show-error --location --retry 3 \
  "$NEO4J_DOWNLOAD_URL" --output "$ARCHIVE_PATH"
printf '%s  %s\n' "$NEO4J_SHA256" "$ARCHIVE_PATH" | sha256sum --check --status || {
  echo "Neo4j archive SHA-256 did not match the pinned release." >&2
  exit 1
}
tar --extract --gzip --file "$ARCHIVE_PATH" --directory "$TEMP_ROOT"

[[ -x "$NEO4J_HOME/bin/neo4j" && -x "$NEO4J_HOME/bin/neo4j-admin" && -x "$NEO4J_HOME/bin/cypher-shell" ]] || {
  echo "Neo4j archive is missing expected command-line tools." >&2
  exit 1
}

export NEO4J_HOME
"$NEO4J_HOME/bin/neo4j-admin" dbms set-initial-password "$NEO4J_PASSWORD"
"$NEO4J_HOME/bin/neo4j" start

for attempt in $(seq 1 60); do
  if "$NEO4J_HOME/bin/cypher-shell" \
    -a bolt://127.0.0.1:7687 \
    -u neo4j \
    -p "$NEO4J_PASSWORD" \
    'RETURN 1' >/dev/null 2>&1; then
    echo "Neo4j Community $NEO4J_VERSION is ready on localhost:7687."
    exit 0
  fi
  sleep 2
done

"$NEO4J_HOME/bin/neo4j" status || true
if [[ -f "$NEO4J_HOME/logs/neo4j.log" ]]; then
  tail -n 120 "$NEO4J_HOME/logs/neo4j.log" >&2
fi
echo "Timed out waiting for local Neo4j to become ready." >&2
exit 1
