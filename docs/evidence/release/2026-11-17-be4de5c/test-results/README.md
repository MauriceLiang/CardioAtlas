# Test result index

Canonical final browser outputs are:

- G0 on Metal (Apple M1 Pro): `g0-browser-metal.log` and the current `g0-browser-results.json`. `g0-browser-pass.log` is the separate SwiftShader run (about 7 FPS).
- S1: `s1-browser-current.log` and `s1-browser-results.json`.
- S2: `s2-browser.log` and `s2-browser-results.json`.
- S3: `s3-browser.log` and `s3-browser-results.json`.
- S4 mechanism fixture: `s4-mechanism-fixture.log` and `mechanism-fixture.json`.
- S5 print fixture: `s5-print-fixture.log` and `presentation-print-fixture.json`.
- Frontend unit checks: `frontend-unit-after-motion.log` (3/3; approved mesh filtering and visual-action allowlist/deep-link helper). `frontend-unit-final.log` is the prior canonical run.
- S6 all-route retry, refresh, Home↔Explore history, Tab traversal of detected visible controls, and reduced-motion damping behavior: `s6-recovery-accessibility-reduced-motion.log` and `s6-recovery-accessibility.json`.
- `s6-live-motion-wait-diagnostic.log` records a noncanonical Playwright wait timeout and the follow-up probe that isolated it to test synchronization; the canonical S6 run above passes.
- S7 synthetic symptom-to-3D review flow after the reduced-motion change: `s7-review-flow-after-reduced-motion.log` and `s7-review-flow-fixture.json`.
- G0 3D Metal regression and S1 draft/deep-link checks after the HeartCanvas change: `g0-browser-after-motion.log` and `s1-browser-after-motion.log`.
- Production build after the reduced-motion change: `frontend-build-after-reduced-motion.log` (1,635 modules; typecheck passes; large-chunk warnings remain).
- Deployment script preflight: `deployment-script-preflight.log` (shell syntax and safety guards pass; no Docker volume operation was run).
- Current backend regression: `backend-unittest-after-migrations.log` includes 4 migration plan tests; the migration command itself has not been run against the user's Neo4j or a Docker database.

The `g0-browser-launch-failed.log`, other older `g0-browser*.log`, `s1-browser.log`, `s4-mechanism-initial-failed.log`, and `s5-print-initial-failed.log` files are raw diagnostic attempts from browser launch, stale selectors, or fixture setup; they are not the canonical final result. Final corrected runs are identified above. The fixture-only scope of S4/S5 is intentional and is not approved medical evidence.

The current backend suite is `backend-unittest-after-migrations.log` (42/42, including four migration-plan tests). `backend-unittest-final.log` is the earlier 38-test run. `backend-unittest-sandbox-blocked.log` records a run denied local Neo4j sockets by the sandbox; `backend-unittest-seed-collision.log` records the expected refusal to overwrite a differing source record during an abandoned metadata edit. The seed edit was reverted, and neither final test run cleared or modified existing seed data.
