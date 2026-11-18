#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
cd "$repo_root"

: "${CARDIOATLAS_BACKUP_DIR:?Set CARDIOATLAS_BACKUP_DIR to an absolute directory outside the repository}"
if [[ "$CARDIOATLAS_BACKUP_DIR" != /* || ! -d "$CARDIOATLAS_BACKUP_DIR" ]]; then
  printf 'Backup directory must exist and be an absolute path.\n' >&2
  exit 2
fi
backup_dir="$(cd "$CARDIOATLAS_BACKUP_DIR" && pwd -P)"
case "$backup_dir/" in
  "$repo_root/"*)
    printf 'Refusing to store database backups inside the repository.\n' >&2
    exit 2
    ;;
esac

backup_set="${CARDIOATLAS_BACKUP_SET:-cardioatlas-$(date -u '+%Y%m%dT%H%M%SZ')}"
if [[ ! "$backup_set" =~ ^[A-Za-z0-9._-]+$ ]]; then
  printf 'Backup set name may contain only letters, numbers, dot, underscore, and hyphen.\n' >&2
  exit 2
fi
for suffix in neo4j-data.tar.gz cardioatlas-index.tar.gz manifest.json sha256; do
  if [[ -e "$backup_dir/$backup_set.$suffix" ]]; then
    printf 'Backup set already exists: %s\n' "$backup_set" >&2
    exit 2
  fi
done

command -v docker >/dev/null || { printf 'Docker CLI is required.\n' >&2; exit 2; }
docker compose config --quiet
neo4j_container="$(docker compose ps --all --quiet neo4j)"
backend_container="$(docker compose ps --all --quiet backend)"
if [[ -z "$neo4j_container" || -z "$backend_container" ]]; then
  printf 'Start the Compose stack once before backing up its named volumes.\n' >&2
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
neo4j_image="$(docker inspect --format '{{.Config.Image}}' "$neo4j_container")"
backend_image="$(docker inspect --format '{{.Config.Image}}' "$backend_container")"
stack_stopped=0
restart_stack() {
  if [[ "$stack_stopped" -eq 1 ]]; then
    docker compose start >/dev/null || printf 'Warning: Compose services did not restart automatically.\n' >&2
  fi
}
trap restart_stack EXIT

docker compose stop >/dev/null
stack_stopped=1
docker run --rm \
  --mount "type=volume,src=$neo4j_volume,dst=/data,readonly" \
  --mount "type=bind,src=$backup_dir,dst=/backup" \
  alpine:3.21 sh -eu -c 'tar -czf "/backup/$1" -C /data .' sh "$backup_set.neo4j-data.tar.gz"
docker run --rm \
  --mount "type=volume,src=$index_volume,dst=/data,readonly" \
  --mount "type=bind,src=$backup_dir,dst=/backup" \
  alpine:3.21 sh -eu -c 'tar -czf "/backup/$1" -C /data .' sh "$backup_set.cardioatlas-index.tar.gz"

cat > "$backup_dir/$backup_set.manifest.json" <<EOF
{
  "schemaVersion": 1,
  "backupSet": "$backup_set",
  "createdAtUtc": "$(date -u '+%Y-%m-%dT%H:%M:%SZ')",
  "repositoryRevision": "$(git rev-parse HEAD 2>/dev/null || printf 'unknown')",
  "neo4jImage": "$neo4j_image",
  "backendImage": "$backend_image",
  "volumes": {
    "neo4j": "$neo4j_volume",
    "index": "$index_volume"
  }
}
EOF
(cd "$backup_dir" && shasum -a 256 "$backup_set.neo4j-data.tar.gz" "$backup_set.cardioatlas-index.tar.gz" "$backup_set.manifest.json" > "$backup_set.sha256")
printf 'Backup created: %s\n' "$backup_set"
printf 'Location: %s\n' "$backup_dir"
