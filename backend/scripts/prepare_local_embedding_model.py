from __future__ import annotations

import argparse
import json
import os
from dataclasses import replace
from pathlib import Path
from typing import Any

from app.graph import PROJECT_ROOT
from app.vector import (
    EmbeddingUnavailable,
    LocalEmbeddingClient,
    embedding_settings_from_env,
    verify_local_embedding_artifact,
)


def load_manifest() -> dict[str, Any]:
    path = PROJECT_ROOT / "data" / "local_embedding_model_manifest.json"
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise EmbeddingUnavailable("pinned local embedding model manifest is unavailable") from exc
    return manifest


def download_model(settings: Any, manifest: dict[str, Any]) -> None:
    from huggingface_hub import snapshot_download

    settings.model_path.mkdir(parents=True, exist_ok=True)
    snapshot_download(
        repo_id=manifest["artifactRepository"],
        revision=manifest["artifactRevision"],
        local_dir=str(settings.model_path),
        allow_patterns=[entry["path"] for entry in manifest["files"]],
        max_workers=4,
    )


def verify_and_embed(settings: Any, manifest: dict[str, Any]) -> dict[str, Any]:
    verified = verify_local_embedding_artifact(settings)
    if verified != manifest:
        raise EmbeddingUnavailable("local embedding manifest changed during model preparation")
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["ORT_DISABLE_TELEMETRY"] = "1"
    client = LocalEmbeddingClient(replace(settings, enabled=True))
    if client.status != "ready":
        raise EmbeddingUnavailable("pinned local embedding model could not be loaded")
    vectors = client.embed(["CardioAtlas local embedding smoke test"])
    dimension = int(manifest["dimension"])
    if len(vectors) != 1 or len(vectors[0]) != dimension:
        raise EmbeddingUnavailable("local model output dimension does not match its manifest")
    return {
        "result": "PASS",
        "model": settings.model,
        "revision": settings.revision,
        "dimension": dimension,
        "modelPath": str(settings.model_path.relative_to(PROJECT_ROOT)),
        "sha256": "verified",
        "inference": "local-only",
        "onnxRuntimeTelemetry": "disabled",
        "embeddingApiRequests": 0,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Prepare the pinned local Chinese embedding model.")
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="do not download files; verify hashes and run one offline inference",
    )
    args = parser.parse_args()

    settings = embedding_settings_from_env()
    manifest = load_manifest()
    if settings.model != manifest.get("model") or settings.revision != manifest.get("artifactRevision"):
        raise SystemExit(".env model or revision differs from data/local_embedding_model_manifest.json")
    try:
        if not args.verify_only:
            try:
                verify_local_embedding_artifact(settings)
            except EmbeddingUnavailable:
                download_model(settings, manifest)
        report = verify_and_embed(settings, manifest)
    except EmbeddingUnavailable as exc:
        raise SystemExit(str(exc)) from exc
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
