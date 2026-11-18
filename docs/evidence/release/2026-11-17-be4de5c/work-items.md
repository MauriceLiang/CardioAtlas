# Delivery hardening work items

## M0 — Baseline and reproduction

- Created branch `feature/cardioatlas-delivery-hardening` from baseline commit `be4de5c987e229e180619f7ae5f4b3c9aa7ffcb1` after checking the original tree.
- Captured baseline frontend typecheck/build and backend test logs. Baseline unit suite had 23 tests; the current backend suite has 42.
- Kept all changes uncommitted and local.

## M1 — Page flows and interaction states

- Added API-backed source cards and linked sources from symptoms, atlas details, graph details, assistant evidence, mechanisms, and presentations.
- Connected symptoms to approved association data, source references, non-diagnostic copy, and valid entity/graph/3D routes.
- Added graph node details, entity and visual-manifest filtering, and guarded deep links.
- Added request cancellation / stale response guards across route-driven pages and playback cleanup on unmount.
- Added mechanism step controls and explicit print layout rules.
- Updated the Playwright smoke scripts to match current routes and accessible labels.
- Verified G0 and S1–S7 browser paths. S4, S5, and S7 are explicitly fixture-only. S6 verifies one-time 503 recovery and deep-link refresh on every route, Home↔Explore back/forward, accessible names, headings, alt text, Tab focus reaching every detected visible control, reduced-motion inertia behavior, and mobile overflow.

## M2 — Medical content review and publication

- Ran schema, references, and publication checks: all 100 candidate records remain draft and `publicationEligible=false`.
- Did not change approval status or fabricate reviewer data. Human source/license/medical review and the two coronary mesh mappings remain blocked.
- Rechecked all seven source URLs/titles and official NIH/AHA/AHRQ use guidance. Kept seed records unchanged because Neo4j correctly rejects source-metadata collisions; the AHA/AHRQ and page-level NIH reuse boundaries remain for human rights review. See `source-and-license-audit.md`.
- Mapped all 23 Statements to their 23 KnowledgeChunks and checked each linked official page section. Flagged wording that is unsupported or more specific than the cited page (including the coronary vessel response statement); this map is reviewer preparation, not approval. See `candidate-evidence-map.md`.

## M3 — Retrieval and controlled model adapter

- Added optional OpenAI-compatible embedding and chat adapters, bounded timeouts/retries, strict response parsing, evidence citation/entity/action validation, and safe excerpt fallback.
- Added configurable SQLite exact-cosine vector storage with a small-corpus scale bound and reciprocal-rank fusion with lexical retrieval.
- Added tests for provider disable/missing key, structured request parsing, timeout retry, invalid citations/actions, unsafe output, safety-before-retrieval, no-evidence behavior, and provider fallback.
- Built the lexical index with zero approved chunks. Vector index build correctly returned `BLOCKED`; no external model call was made.

## M4 — Automated quality checks

- Current backend suite: 42/42 passed, including local Neo4j integration, prompt-injection output-boundary regression, and four pure migration-plan tests.
- OpenAPI contract: 19/19 operations; content references and three asset inventories passed.
- Frontend typecheck/build passed. Browser G0/S1–S7 and the A4 fixture PDF passed with no page errors or unexpected external requests. S6 covers one injected 503 and retry per route; S7 is a synthetic association→source→atlas→graph→3D journey.
- Metal run on Apple M1 Pro reported 60 FPS at 1440×900; this does not define acceptance on an unspecified target device and no long-run memory measurement was performed.
- Full accessibility, full keyboard/history permutations, target-device criteria, real-data journeys, and real-user tasks were not completed.
- Added a dependency-free frontend unit suite for approved mesh destination filtering and visual-action deep-link allowlists; 3/3 tests pass. The production build and S6/S7 browser regressions passed again after integrating the tested helper. This is targeted utility coverage, not full component testing.

## M5 — Deployment and release

- Added full-stack `compose.yaml`, backend/frontend Dockerfiles, nginx reverse proxy, `.env.example`, `.dockerignore`, and GitHub Actions quality/browser/compose smoke jobs.
- Added a versioned Neo4j migration registry/runner (`scripts.migrate`) with forward-only version checks, idempotent constraints, and a migration ledger; Compose CI applies it twice. Added external-directory named-volume backup/restore scripts with SHA-256 validation, image-version guard, pre-restore snapshots, and rollback-on-failure; Compose CI seeds draft data, restores both volumes, and checks raw graph consistency plus the public draft gate. Local Docker is unavailable, so these integration paths remain unverified until remote execution.
- Updated README and deployment operations guidance.
- Docker CLI was absent and remote CI was not run; clean Compose startup, persistence/restore drill, and release workflow remain unverified.
