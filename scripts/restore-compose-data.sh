#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
cd "$repo_root"

: "${CARDIOATLAS_BACKUP_DIR:?Set CARDIOATLAS_BACKUP_DIR to the directory containing the backup set}"
: "${CARDIOATLAS_BACKUP_SET:?Set CARDIOATLAS_BACKUP_SET to the exact backup set name}"
if [[ "${CARDIOATLAS_RESTORE_CONFIRM:-}" != YES ]]; then
  printf 'Restore replaces both Compose data volumes. Set CARDIOATLAS_RESTORE_CONFIRM=YES after verifying the backup.\n' >&2
  exit 2
fi
if [[ "$CARDIOATLAS_BACKUP_DIR" != /* || ! "$CARDIOATLAS_BACKUP_SET" =~ ^[A-Za-z0-9._-]+$ ]]; then
  printf 'Use an absolute backup directory and a valid backup set name.\n' >&2
  exit 2
fi
backup_dir="$(cd "$CARDIOATLAS_BACKUP_DIR" && pwd -P)"
case "$backup_dir/" in
  "$repo_root/"*)
    printf 'Refusing to restore a backup stored inside the repository.\n' >&2
    exit 2
    ;;
esac
for suffix in neo4j-data.tar.gz cardioatlas-index.tar.gz manifest.json sha256; do
  if [[ ! -f "$backup_dir/$CARDIOATLAS_BACKUP_SET.$suffix" ]]; then
    printf 'Backup file is missing: %s\n' "$CARDIOATLAS_BACKUP_SET.$suffix" >&2
    exit 2
  fi
done
(cd "$backup_dir" && shasum -a 256 -c "$CARDIOATLAS_BACKUP_SET.sha256")
if ! grep -Fq "\"backupSet\": \"$CARDIOATLAS_BACKUP_SET\"" "$backup_dir/$CARDIOATLAS_BACKUP_SET.manifest.json"; then
  printf 'Backup manifest does not match the selected backup set.\n' >&2
  exit 2
fi
command -v python3 >/dev/null || { printf 'Python 3 is required to validate backup metadata.\n' >&2; exit 2; }
json_field() {
  python3 -c 'import json,sys; print(json.load(open(sys.argv[1], encoding="utf-8"))[sys.argv[2]])' "$1" "$2"
}
backup_schema="$(json_field "$backup_dir/$CARDIOATLAS_BACKUP_SET.manifest.json" schemaVersion)"
if [[ "$backup_schema" != 1 ]]; then
  printf 'Unsupported backup manifest schema: %s\n' "$backup_schema" >&2
  exit 2
fi

command -v docker >/dev/null || { printf 'Docker CLI is required.\n' >&2; exit 2; }
docker compose config --quiet
neo4j_container="$(docker compose ps --all --quiet neo4j)"
backend_container="$(docker compose ps --all --quiet backend)"
if [[ -z "$neo4j_container" || -z "$backend_container" ]]; then
  printf 'Start the Compose stack once before restoring its named volumes.\n' >&2
  exit 2
fi
neo4j_image="$(docker inspect --format '{{.Config.Image}}' "$neo4j_container")"
backend_image="$(docker inspect --format '{{.Config.Image}}' "$backend_container")"
backup_neo4j_image="$(json_field "$backup_dir/$CARDIOATLAS_BACKUP_SET.manifest.json" neo4jImage)"
backup_backend_image="$(json_field "$backup_dir/$CARDIOATLAS_BACKUP_SET.manifest.json" backendImage)"
if [[ "$neo4j_image" != "$backup_neo4j_image" || "$backend_image" != "$backup_backend_image" ]]; then
  printf 'Backup image versions do not match the current Compose containers; refusing a raw-volume restore.\n' >&2
  printf 'Backup Neo4j/backend: %s / %s\nCurrent: %s / %s\n' "$backup_neo4j_image" "$backup_backend_image" "$neo4j_image" "$backend_image" >&2
  exit 2
fi

volume_for_mount() {
  local container_id="$1"
  local destination="$2"
  local volume_name
  volume_name="$(docker inspect --format "{{range .Mounts}}{{if eq .Destination \"$destination\"}}{{.Name}}{{end}}{{end}}" "$container_id")"
  if [[ -z "$volume_name" ]]; then
    printf 'Could not find named volume mounted at %s.\n' "$destination" >&2
    return 1
  fi
  printf '%s' "$volume_name"
}

neo4j_volume="$(volume_for_mount "$neo4j_container" /data)"
index_volume="$(volume_for_mount "$backend_container" /workspace/data/index)"
pre_restore_set="$CARDIOATLAS_BACKUP_SET.pre-restore-$(date -u '+%Y%m%dT%H%M%SZ')"
for suffix in neo4j-data.tar.gz cardioatlas-index.tar.gz sha256; do
  if [[ -e "$backup_dir/$pre_restore_set.$suffix" ]]; then
    printf 'Pre-restore snapshot already exists: %s\n' "$pre_restore_set" >&2
    exit 2
  fi
done
snapshot_volume() {
  local volume_name="$1"
  local archive_name="$2"
  docker run --rm \
    --mount "type=volume,src=$volume_name,dst=/data,readonly" \
    --mount "type=bind,src=$backup_dir,dst=/backup" \
    alpine:3.21 sh -eu -c 'tar -czf "/backup/$1" -C /data .' sh "$archive_name"
}
replace_volume() {
  local volume_name="$1"
  local archive_name="$2"
  docker run --rm \
    --mount "type=volume,src=$volume_name,dst=/data" \
    --mount "type=bind,src=$backup_dir,dst=/backup,readonly" \
    alpine:3.21 sh -eu -c 'find /data -mindepth 1 -maxdepth 1 -exec rm -rf -- {} +; tar -xzf "/backup/$1" -C /data' sh "$archive_name"
}

stack_stopped=0
restore_started=0
cleanup() {
  local exit_code="$?"
  trap - EXIT
  if [[ "$restore_started" -eq 1 ]]; then
    if ! replace_volume "$neo4j_volume" "$pre_restore_set.neo4j-data.tar.gz"; then
      printf 'Automatic rollback of Neo4j data failed; preserve the pre-restore snapshot for manual recovery.\n' >&2
      exit_code=1
    fi
    if ! replace_volume "$index_volume" "$pre_restore_set.cardioatlas-index.tar.gz"; then
      printf 'Automatic rollback of the search index failed; preserve the pre-restore snapshot for manual recovery.\n' >&2
      exit_code=1
    fi
  fi
  if [[ "$stack_stopped" -eq 1 ]] && ! docker compose start >/dev/null; then
    printf 'Compose services did not restart automatically.\n' >&2
    exit_code=1
  fi
  exit "$exit_code"
}
trap cleanup EXIT

docker compose stop >/dev/null
stack_stopped=1
snapshot_volume "$neo4j_volume" "$pre_restore_set.neo4j-data.tar.gz"
snapshot_volume "$index_volume" "$pre_restore_set.cardioatlas-index.tar.gz"
(cd "$backup_dir" && shasum -a 256 "$pre_restore_set.neo4j-data.tar.gz" "$pre_restore_set.cardioatlas-index.tar.gz" > "$pre_restore_set.sha256")
restore_started=1
replace_volume "$neo4j_volume" "$CARDIOATLAS_BACKUP_SET.neo4j-data.tar.gz"
replace_volume "$index_volume" "$CARDIOATLAS_BACKUP_SET.cardioatlas-index.tar.gz"
restore_started=0
printf 'Restored backup set: %s\n' "$CARDIOATLAS_BACKUP_SET"
printf 'Pre-restore snapshot: %s\n' "$pre_restore_set"
