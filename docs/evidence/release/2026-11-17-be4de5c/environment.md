# Environment record

- Date: 2026-11-17 (Asia/Shanghai)
- Repository: `CardioAtlas_v1.3_Agent_交付包`
- Branch: `feature/cardioatlas-delivery-hardening`
- Baseline commit: `be4de5c987e229e180619f7ae5f4b3c9aa7ffcb1`
- Working tree: implementation and evidence are uncommitted; no push or PR was created.
- Host: macOS on Apple Silicon (`aarch64-apple-darwin`).
- Node.js `v24.22.3`; npm `11.19.1`; project accepts Node `24.22.x`.
- Python `3.11.16`; uv `0.13.8`.
- Browser: Google Chrome `157.0.8103.79`, headless, viewport `1440×900` for desktop and `390×844` for mobile checks.
- 3D browser verification used Google Chrome 157 through Playwright. A forced SwiftShader run reported about 7 FPS; a separate `--use-angle=metal` run reported 60 FPS and `ANGLE (Apple, ANGLE Metal Renderer: Apple M1 Pro, Unspecified Version)` at 1440×900. The Metal run is real local GPU evidence, but no target-device/threshold was specified and no long-run memory sample was taken.
- Neo4j integration tests used the already-running local Neo4j Community `2026.10.2`. Compose's pinned `neo4j:5.26.33-community-ubi10` was not run here.
- Frontend and API were already running locally at `127.0.0.1:5174` and `127.0.0.1:8001`; this task did not restart them.
- Docker, Podman, and nerdctl CLIs are not installed in this environment. Compose build/up/health and clean-checkout reproduction were not run.
- No real LLM or embedding credentials were configured. S4/S5 used isolated synthetic fixtures and made no external requests.
