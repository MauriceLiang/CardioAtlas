# Known issues and release blockers

1. **No approved content:** 100 records (7 sources, 23 entities, 23 statements, 20 relations, 23 chunks, 1 scene, 3 topics) remain draft. Public pages correctly show empty states. The two coronary mesh mappings also remain draft.
2. **No real RAG corpus or provider calls:** FTS5 builds with zero chunks. Vector indexing is blocked without approved chunks. Embedding and chat adapters are optional and disabled; no credentials or real model calls were used.
3. **3D performance acceptance remains open:** G0 reported 60 FPS with ANGLE Metal on the local Apple M1 Pro at 1440×900 and about 7 FPS under forced SwiftShader. The target device and pass threshold are unspecified; no sustained memory/GPU-memory measurement was taken.
4. **Large frontend chunks:** the latest production build succeeds, but Vite warns that the HeartCanvas chunk is about 614.87 kB (GraphView is about 447.07 kB) before gzip. Consider code splitting or asset delivery tuning after target-device profiling.
5. **Compose migrations and backup/restore are unverified:** Docker is not installed. The Compose-pinned Neo4j image differs from the local integration version (`2026.10.2`) and has not been started here. The versioned migration runner, external-volume backup/restore scripts, and CI idempotency/restore drills are implemented, but none has run against Docker locally and the workflow has not run remotely; fresh Compose startup, migration, persistence/restore, and release workflow remain unverified.
6. **Accessibility and user validation remain open:** S6 checks control names, headings, image alt attributes, Tab focus traversal of detected visible controls, retry recovery, per-route refresh, Home↔Explore back/forward, mobile overflow, and that reduced motion disables 3D inertia. Keyboard activation semantics, screen-reader behavior, contrast, and full WCAG review remain unchecked. No real U1–U5 sessions were performed.
7. **Real content printing is blocked:** the generated one-page A4 PDF contains only synthetic QA fixture copy and is not a teaching handout. Real approved topics still need print/page-count review.
8. **Prompt injection coverage is limited:** a regression verifies that a Fake Provider cannot introduce forged citations, entities, or visual actions. This does not replace a wider adversarial suite or live-provider exercise.
9. **Test warning:** the backend suite emits a Starlette/httpx TestClient deprecation warning; tests still pass.

No issue above was hidden by marking its release gate PASS.
