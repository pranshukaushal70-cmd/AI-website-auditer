# Test report — 2026-12-27

Source checkout: clean `main`, commit `64bf024`. Tests used Python 3.12.3 and Node 24.21.0. Existing virtual environment was Python 3.12.3; D: already contained frontend dependencies and a built UI. PowerShell blocks the `npm.ps1` shim, so checks invoked `npm.cmd` directly.

| Check | Actual result |
|---|---|
| `python tests/test_all_rubric_cases.py` | 48 passed |
| `python tests/test_round3_polish.py` | 20 passed |
| `python tests/test_engine_fixes.py` | 103 passed in 150.475 s |
| `python verify_marketplace.py` (after mobile-render fix) | Passed all structure, signal, schema, proactive and bundled test-suite checks; local-fixture report had no unavailable checks |
| `backend: .venv/Scripts/python -m pytest -q -p no:cacheprovider` | 312 passed, 1 skipped in 93.39 s |
| `backend: .venv/Scripts/python -m ruff check --no-cache . ../evaluation` | Passed |
| `python evaluation/test_evaluation.py` | 10 passed |
| `python evaluation/run_evaluation.py --check` | Reproduced committed result: micro F1 0.92, 103 labels |
| `frontend: npm.cmd run typecheck` | Passed |
| `frontend: npm.cmd test` in D: | Blocked: Vite could not write a temporary config beside `vite.config.ts` (EPERM) |
| `frontend: npm.cmd test` / `npm.cmd run build` in C: clone with junction to D: node_modules | Blocked: esbuild was denied directory traversal through the junction |

Live API probe: started `python -m brand_platform --port 8011` from the C: clone using the existing D: virtual environment and `BRAND_PLATFORM_DATA_DIR` on C:. Health, config, history and OpenAPI returned 200. Invalid loopback audit URL returned 422. POST of `https://example.com` returned 202; the job ended `partial` with no findings because outbound sockets were denied (`WinError 10013`) and robots.txt could not be read. Findings, JSON and PDF endpoints returned 200. This verifies error reporting and exports, not a full live crawl. The C: clone did not contain `frontend/dist`, so `/` returned 404 as designed for an unbuilt UI. With `BRAND_PLATFORM_FRONTEND_DIST` set to the existing D: build, the root HTML and linked JavaScript asset returned 200 on a second API instance.

The backend suite contains offline fixture end-to-end audits; its pass verifies the complete local engine/API/storage/export path under test conditions. Browser walkthrough, full live-site content audit, hosted CI and public deployment were not verified here.

Headless Chromium loaded the built landing page, navigated to New audit (`Run an audit`) and History (`Audit history`), and History rendered one row from the API. This is a limited UI smoke check, not a full browser test suite.

The first marketplace verifier run passed its assertions but exposed a mobile rendering error in its report (`BrowserContext.new_page()` rejected `viewport`). `check_technical.py` was corrected in the C: clone to set mobile options on `browser.new_context()`. The second verifier report showed `execution.unavailable_checks: []` on its local fixture, and the complete verifier exited 0.

## Phase 1.5 workspace recovery — 2026-12-27

The C: clone and original D: checkout are both at commit `64bf024eb23decb7cea919e6521913aa6c70d75c`. The D: checkout was clean before transfer, its `check_technical.py` matched Git HEAD, and the five intended documents were absent. A normal copy of one document to D: was denied, and the sandbox does not permit elevated filesystem approval. D: remains the primary project path, but the six changes have not been copied there. A verified patch is supplied in the C: clone's `scratch/` directory for the owner to apply in a normal PowerShell session.

| Phase 1.5 check | Actual result |
|---|---|
| Frontend Vitest on D: source, with temporary Vite config/cache in `D:\Temp` | 30 passed; exit 0. React Router future-flag and React `act(...)` warnings remain. A first attempt passed assertions but exited 1 when Vitest could not write its cache in D: node_modules; moving the cache to `D:\Temp` resolved that environment issue. |
| Frontend TypeScript `npm.cmd run typecheck` on D: source | Passed; exit 0 |
| Frontend production build on D: source | Passed; 47 modules transformed; output in `D:\Temp\brand-ai-readiness-frontend-dist` because the D: checkout is read-only |
| Backend pytest on D: source | 312 passed, 1 skipped in 91.69 s; exit 0 |
| Marketplace verifier | Post-fix C: clone run passed all checks in Phase 1. It was not rerun from D: because it writes fixture/report files into its source directory, which is read-only here. D: has not received the fix yet. |
| Application startup | D: backend and existing built UI started on `http://127.0.0.1:8015/` with SQLite data in `D:\Temp\brand-ai-readiness-phase15-data` |
| Browser smoke check | Headless Chromium loaded Dashboard, History, and the audit detail for the new example.com run |
| Public website audit | `https://example.com/`, one-page budget, accepted with 202 and finished `partial`; outbound socket calls to robots.txt failed with `WinError 10013`; no content findings were claimed |
| Export endpoints | Findings, JSON and PDF returned 200 for that partial audit |

The tested application instance uses the unchanged D: source and the previously built D: frontend assets. The mobile Playwright fix is only in the C: clone until the patch is applied. The API disables rendering, so this does not affect the platform audit probe.

Patch validation: `scratch/phase1_5_transfer.patch` contains exactly the five documents and the Playwright source change. `git apply --check --verbose` passed against the clean D: checkout, and `git apply --reverse --check --verbose` passed against the modified C: clone. Neither check wrote to D:.

## Phase 2 verification — 2026-12-27

Development used `D:\Temp\brand-ai-readiness-phase2`, a local clone of the clean original D: commit with the verified Phase 1 patch applied. The original `D:\Projects\adobe_final_submission round 4\brand-ai-readiness-audit` remained read-only and unchanged. The existing D: virtual environment and frontend dependencies were reused; generated frontend assets and caches stayed in `D:\Temp`.

| Check | Actual result |
|---|---|
| Backend pytest, final full suite after Phase 2 integration | 320 passed, 1 skipped in 86.21 s |
| Marketplace verifier in the Phase 2 worktree | Passed structure, signals, schema, proactive checks and all bundled engine suites; exit 0 |
| New engine signal tests | 7 passed, including a robots-disallowed `llms.txt` request that was not sent |
| New evaluation harness tests | 2 passed |
| Frozen v1 evaluation | Exact committed result reproduced: micro F1 0.92, 103 labels |
| New v2 synthetic evaluation | Development: TP 5, FP 0, FN 0, TN 5, F1 1.0. Held-out: TP 3, FP 0, FN 0, TN 4, F1 1.0; two `llms.txt` negative cases abstained and were excluded from TN. Eight cases total, one annotator; this perfect figure is not an accuracy claim and is not comparable to v1's different detector set. |
| Backend/evaluation Ruff | Passed |
| Frontend TypeScript | Passed |
| Frontend Vitest | 31 passed, including the new unavailable-evidence display test |
| Frontend production build | Passed, 48 modules transformed; output in `D:\Temp\phase2-frontend-dist` |
| Partial live public audit | `https://example.com/` accepted but robots.txt socket access was blocked by sandbox (`WinError 10013`). Audit ended partial. After a fix to typed evidence, the repeated audit recorded zero observed checks and an unassessed overall diagnostic. |
| Browser smoke | Headless Chromium loaded the new evidence panel for the partial audit and displayed six unassessed categories and their unavailable checks. |

The new evaluation labels are hand-authored separately from detector output, but they are synthetic and not independently adjudicated by a second person. The v2 harness reports abstentions explicitly. Full public-site content accuracy remains unverified because outbound sockets are blocked. The original D: checkout cannot be updated from this sandbox; the Phase 2 patch must be applied in a session with write access.
# Phase 2.5 verification — 2026-12-27

Checks on the consolidated canonical repository: `pytest backend/tests tests evaluation -q`: 510 passed, 1 skipped in 216.16 s. Frontend Vitest: 31 passed. `npm.cmd run build` (including TypeScript `tsc --noEmit`): passed, 48 modules transformed. Marketplace verifier: passed all structure, signal, schema, proactive, and bundled engine suites. Ruff on backend and evaluation: passed. Frozen v1 evaluation: reproduced micro F1 0.92 across 103 labels. Phase 2 synthetic evaluation: development TP 5/TN 5 and held-out TP 3/TN 4 with two abstentions. A direct request to `https://example.com/robots.txt` could not connect, so public-site content auditing remains unverified in this environment. `git diff --check` passed.
# Phase 3 final verification — 2026-12-27

The consolidated D: repository passed `python -m pytest backend/tests tests evaluation -q`: **515 passed, 1 skipped in 284.23 s** after the final backend edits. Frontend Vitest passed **32 tests in 3 files** after the final UI styling edit. `npm.cmd run build` passed TypeScript and production bundling (49 modules). Ruff passed on backend and evaluation. The marketplace verifier passed all bundled suites. Frozen v1 evaluation reproduced micro F1 0.92 across 103 labels; Phase 2 synthetic evaluation reproduced development TP 5/TN 5 and held-out TP 3/TN 4 with two abstentions. The Phase 3 API integration test verified recommendation and assistant endpoints, JSON `agent_analysis`, and PDF output. Provider integration was tested with structured-output validation and deterministic failure fallback; no Gemini key or Ollama model was configured, so no live model call was verified. A public-site request from this environment could not connect.
# Phase 4 verification — 2026-12-28

The original D: repository passed the complete backend, engine and evaluation pytest command: **515 passed, 1 skipped in 246.95 s**. Final frontend Vitest passed **38 tests in 4 files** after the responsive fixes. TypeScript and the final production build passed (54 modules transformed). Ruff passed on backend and evaluation. The marketplace verifier passed all bundled suites. The final build's initial JavaScript chunk was 179.22 kB raw / 58.75 kB gzip; CSS was 39.02 kB raw / 9.39 kB gzip; the decorative sphere was a separate 3.19 kB raw / 1.55 kB gzip chunk. These are build artifact sizes, not measured network transfer or runtime performance.

Local API smoke on an actual completed offline fixture audit: history returned one audit, findings returned eight items including proactive suggestions, recommendations returned five actions with 9/9 actual agent statuses completed, assistant returned three check citations, JSON contained `agent_analysis`, PDF returned HTTP 200 (12,036 bytes), and the optional enhancement endpoint returned deterministic fallback with no model configured. The fixture had five defect findings and a stored readiness index of 90.0; it does not represent a public website.

Static WCAG contrast calculations for representative text/background pairs: dark body 16.19:1, dark muted 7.48:1, dark accent 11.30:1; light body 17.43:1, light muted 6.13:1, light accent 7.14:1. These do not replace full browser or assistive-technology inspection.

The browser connector reported its host unavailable. Automatic approval review rejected access to existing Chrome windows containing unrelated user tabs. An isolated system Playwright Chromium context then loaded the locally served production build at 1440×900, 820×1180 and 390×844. The initial run exposed tablet dashboard and report overflow; both were corrected. The final run found no page-level horizontal overflow on landing, dashboard or report at any of the three sizes, and no browser console errors or uncaught page errors. The audit form received the normalized landing URL; history showed the fixture audit; the report showed five recommendation cards and eight finding rows; the assistant response had three check citations; JSON and PDF downloads completed without error. Light mode persisted after reload, and reduced-motion mode rendered the static sphere. This is a local fixture smoke test, not a public-site crawl or an assistive-technology audit.

Real browser screenshots are in `docs/screenshots/`: `phase4-landing-{desktop,tablet,mobile}.png`, `phase4-dashboard-{desktop,tablet,mobile}.png`, `phase4-landing-light.png`, and `phase4-report-desktop.png`. The report and dashboard data in those images come from the offline fixture audit described above. No Lighthouse runtime or GPU memory measurement was performed.

# Phase 5 authentication gate — 2026-12-28

The first full regression run after adding migration 4 produced 516 passed, 1 skipped and 2 failures: an older retention test asserted the current schema version was exactly 3. Those assertions now compare with the latest migration version, and the affected authentication/retention set passed 46 tests. The final complete backend, engine and evaluation rerun passed **518 tests, 1 skipped in 212.47 s**. Dedicated authenticated tests cover unauthenticated rejection, CSRF, profile change, password change and session revocation/expiry, cross-user audit IDs across read, export and action endpoints, and preservation of unclaimed legacy rows. The original API and exposure subset passed 122 tests with the legacy fixture setting. Ruff passed on backend source and tests.

An isolated Chromium flow against the new local API at `127.0.0.1:8001` verified protected-route redirect, registration, empty private dashboard, profile update, logout and redirect back to login. No uncaught page errors were recorded. This is a controlled local browser check, not an external security assessment.

The frontend rerun passed **38 tests in 4 files**, TypeScript and the production build passed (55 modules), the marketplace verifier passed all suites, and the frozen evaluation reproduced micro F1 0.92 across 103 labels. The current initial JS chunk is 61.02 kB gzip and CSS is 9.52 kB gzip. Actual login and empty private dashboard screenshots are in `docs/screenshots/phase5-login-desktop.png` and `phase5-private-dashboard-desktop.png`.
# Phase 5 final verification — 2026-12-28

The authentication foundation was independently verified and pushed at `8607d1be011b49989253b17906bf3e811c707fab`. The completed Phase 5 tree passed `python -m pytest backend/tests tests evaluation -q -p no:cacheprovider`: **525 passed, 1 skipped in 270.13 s**. Targeted auth/competitor/monitoring tests passed 10/10. Frontend Vitest passed **42 tests in five files**. TypeScript and the production build passed (59 modules). Ruff passed for backend and evaluation. The marketplace verifier passed all structure, signal, schema, proactive and bundled engine checks. Frozen v1 evaluation reproduced micro F1 0.92 across 103 labels. The small v2 synthetic harness reproduced development TP 5/TN 5 and held-out TP 3/TN 4 with two abstentions. These labels are not a field accuracy estimate.

The final production build has a 189.85 kB raw / 61.59 kB gzip initial JavaScript chunk and a 41.18 kB raw / 9.85 kB gzip CSS asset. Competitors, Analytics, Monitoring and Notifications are separate lazy chunks of 7.56, 5.03, 4.01 and 1.65 kB raw respectively. These are build sizes, not real-world download or startup measurements.

An isolated headless Chromium context registered a fresh local account and loaded all four new workspace routes at 1440×900, 768×1024 and 390×844 with reduced motion enabled. The script reported zero page errors and zero horizontal overflow. On the final Notifications route, browser navigation timings were 98.3 ms desktop, 53.5 ms tablet and 47.5 ms mobile; these local timings are environment-specific and are not Core Web Vitals. Screenshots: `screenshots/phase5-competitors-desktop.png`, `phase5-analytics-desktop.png`, `phase5-monitoring-mobile.png`. Backend fixture tests exercised actual audit creation, cross-owner 404s, competitor comparison/exports, timeline incompatibility handling, watchlist duplicate prevention, notifications and migration idempotence. Browser comparison charts with two completed public-site audits were not available because outbound public website access is blocked. The new pages have labelled form controls and semantic headings; this is a representative structure review, not an automated WCAG audit.

No `GEMINI_API_KEY` or configured Ollama model was present. Provider validation/fallback was covered by existing deterministic/mock tests; live Gemini was not verified. A bounded request to `https://example.com/robots.txt` could not connect, so no live public-site crawl or live competitor content comparison is claimed. The local fixture audit and corresponding report checks passed. No public deployment was performed. React test output retained non-failing React Router future-flag and `act(...)` warnings.

Final changed-file inspection found no apparent live credential or private key. `.gitignore` excludes `backend/var`, virtual environments, Node dependencies, generated frontend assets, local SQLite data and environment files; `git check-ignore` confirmed the test browser script, built UI and local database are excluded. `git diff --check` passed. This targeted review does not scan Git history or prove the absence of vulnerabilities.

# Phase 6 continuation checks — 2026-12-29

The complete backend suite after migration 9, persistent rate limits, and readiness endpoints passed **343 tests, 1 skipped in 121.13 s**. The earlier full run before those final changes passed 341 tests, 1 skipped. Focused database, rate-limit, backup, PostgreSQL-adapter, and health tests passed 8 tests. Ruff passed for `backend` and `evaluation`; `git diff --check` passed. Frontend Vitest passed **42 tests**, TypeScript passed, and the Vite production build passed. `evaluation/run_evaluation.py --check` reproduced micro F1 0.92 over 103 labels. `verify_marketplace.py` passed its package and engine suites. The SQLite backup test performed a WAL-safe backup and restoration into distinct temporary files and verified an existing destination was refused.

PostgreSQL integration, SQLite-to-PostgreSQL transfer, and PostgreSQL restore were **not run**: no PostgreSQL service or Docker daemon was available, and `psycopg` was not installed in this local Python environment. The PostgreSQL tests above exercise SQL translation and configuration only. Docker build/start was not run. A bounded request for `https://example.com/robots.txt` failed with `WinError 10013` (socket access denied), so no real public-site audit is claimed. `GEMINI_API_KEY` was absent, so no live Gemini call was made. The prior API at `127.0.0.1:8001` was initially unreachable; it was restarted locally and `/api/ready` and `/` both returned 200 with schema version 9. GitHub HTTPS was unreachable; remote push verification is pending. Existing GitHub Actions were not observed running for this change.

## Phase 6 durable queue checkpoint — 2026-12-29

After adding database-backed job claims and monitoring history, the complete backend suite passed **352 tests, 1 skipped in 145.08 s**. Subsequent small retry-bound and PostgreSQL-mode validation changes passed two focused tests; the backup CLI fix passed two backup tests. Ruff passed for tracked backend source/tests and evaluation. Eight durable-job tests covered cross-connection duplicate prevention, queue persistence after reopen, cancellation, bounded retries, simulated stale-lease recovery, a real offline fixture audit executed by the worker after reopen, atomic watch/job submission rollback, owner-scoped monitoring history, and one notification after restart. The durable readiness test required both worker and scheduler heartbeats. No real PostgreSQL worker or forced worker-process kill was exercised.

Before upgrading the existing local SQLite database, an online backup was written to ignored `backend/var/backups/platform-pre-migration11-20261229.sqlite3` and verified. Source and backup counts matched: 3 audits, 8 findings, 3 reports, and zero users, sessions, competitors, watchlist rows, notifications and conversations. After restarting the API, the same counts remained at schema version 11; SQLite reported `integrity_check=ok` and zero foreign-key violations. A repeat `Database(...)` startup reported version 11. `/api/ready` and `/` returned 200 on port 8001.

## Phase 6 security and CI continuation — 2026-12-29

After the initial production-config, session rotation, API header and mocked Gemini error tests, the complete backend suite passed **356 tests, 1 skipped in 142.50 s**. The auth/exposure/security subset passed 114 tests. Subsequent production self-registration and operator-provisioning additions passed six focused tests; Ruff passed. No live Gemini call was made because `GEMINI_API_KEY` is absent. Source review confirmed existing SSRF, robots, response-size, page-limit and timeout controls; OS-level crawler egress and browser-subrequest isolation remain unverified. A new read-only GitHub secret-scan and PR dependency-review workflow is configured. Docker remains unavailable because its daemon is stopped.

## Phase 6 bounded public-site checks — 2026-12-29

An elevated network test with the installed CA bundle (`SSL_CERT_FILE` set to `certifi.where()`) kept TLS verification enabled. `example.com/robots.txt` returned HTTP 404 and the homepage returned 200; `www.iana.org/robots.txt` returned 200 with no disallow rule. The audit engine ran with browser rendering disabled, external corroboration off, one page maximum, a 20-second stage timeout and 70-second runtime cap. Both audits completed without partial status or engine errors. Example.com: 1 page, 31 checks (13 passed, 10 failed, 4 unavailable, 4 inconclusive), 12 findings, readiness 72.6, 13.30 seconds. IANA: 1 page, 31 checks (16 passed, 7 failed, 4 unavailable, 4 inconclusive), 10 findings, readiness 80.2, 20.92 seconds. Both reports recorded `robots_checked=true`, audited URLs and unavailable rendering/external corroboration as expected. This verifies bounded HTTP crawling, deterministic evidence and output production on two public sites; it does not validate browser rendering, a broad quality sample or GEO/AEO/SEO accuracy.

Using separate ignored SQLite databases under `backend/var/`, the completed example.com report was imported through the audit result path and its report JSON and PDF endpoints returned 200; JSON contained 12 report findings and PDF had a `%PDF` signature. A separate authenticated comparison imported the two live reports and returned 200 for comparison JSON, CSV and PDF, with four observed gaps, one observed strength and eight deterministic recommendations. The comparison correctly set `comparable=false` and suppressed score deltas because evidence coverage differed. These API/export checks used stored **real crawl output**, but the API import and comparison were isolated test-client calls rather than two public crawls initiated through the production API.

GitHub Actions `ci` and `security scans` runs for `564d825a764e6c37c0370395239a998e156b84c5` both completed successfully. No Gemini key, live PostgreSQL service, Docker daemon, or container-network security gate was available. PostgreSQL integration/restore, Docker startup, OS egress isolation, forced worker-process recovery and a live model-generated recommendation remain unverified.

Final complete local regression after these changes: `python -m pytest backend/tests tests evaluation -q -p no:cacheprovider` passed **548 tests, 1 skipped in 254.66 seconds**. Frontend Vitest passed **42 tests**, TypeScript and Vite production build passed (59 modules), scoped Ruff passed for tracked backend package/tests and evaluation, marketplace verification passed, and frozen evaluation reproduced micro F1 0.92 across 103 labels. An initial broad Ruff invocation also inspected ignored ad hoc scripts in `backend/var/` and reported 11 style findings there; the tracked source check passed. The local app returned readiness 200 on schema version 11 and homepage 200 at port 8001. Docker daemon connectivity failed because the engine pipe was absent; no Docker build or service startup was performed.

## Phase 6.5 real PostgreSQL checkpoint — 2026-12-29

Docker Desktop was accessible with the required permission. A dedicated `postgres:17-alpine` container used network `brand-ai-phase65-db`, volume `brand-ai-phase65-pgdata`, and a host binding restricted to `127.0.0.1:55432`; the cached image was used. No other project container, network or volume was changed. PostgreSQL migrations reached schema 11 and repeat startup remained at 11. Direct API tests against the server passed for registration, session persistence, reports, deterministic recommendations, conversations and cross-tenant 404 responses. Opt-in real integration tests in `backend/integration/test_postgres_live.py` passed **3 tests in 67.53 seconds** after the fix, covering concurrent duplicate admission, atomic claim, heartbeat, cancellation, persistent rate limit, stale lease/retry, migration rollback and copied ownership/foreign keys. These are real PostgreSQL tests, separate from the 548-test prior baseline.

The first populated migration drill failed because the copy utility used SQLite row values as column names. After the one-line correction, a fresh isolated source/destination drill succeeded. Source and destination counts matched: users 2, sessions 1, audits 2, findings 1, reports 1, competitors 1, conversation messages 2, watchlist 1, notifications 1, audit jobs 1, service heartbeats 1, monitoring runs 1 and rate limits 1. A deliberately injected failure left the destination with zero users/audits; retry copied successfully. A repeat transfer to the populated destination was refused. All test URLs and credentials remained under ignored `backend/var/phase65/`; the existing application SQLite database was untouched.

## Phase 6.5 PostgreSQL backup/restore checkpoint — 2026-12-29

`pg_dump --format=custom` created a 34,672-byte backup of the isolated migration database, copied to ignored D: test storage. `pg_restore --exit-on-error --single-transaction` restored it into a newly created, separate database. All 14 platform tables matched source counts and ordered row digests. Both databases reported schema version 11. Authentication with both restored users, report reads, conversation ownership, monitoring history and the queued job passed. The original migration database and local application database were left intact. This was a real PostgreSQL backup/restore drill; offsite storage, retention and point-in-time recovery were not tested. Exact commands are in `BACKUP_RECOVERY.md`.

## Phase 6.5 real multi-worker and interruption checkpoint — 2026-12-29

The tracked Windows integration drill `backend/integration/verify_worker_recovery.py` ran against a new dedicated PostgreSQL database. Two separate workers processed bounded public example.com and IANA audits concurrently (`overlap=true`), both completed with reports and exactly one claim each. A worker processing a slow controlled fixture was force-killed with its child process; after its actual lease expired, recovery requeued the job. The test verified a future retry timestamp, advanced only that test job's timestamp, and restarted a worker. The audit completed on attempt 2 with one stored report version. Restarting the scheduler did not duplicate the watch run; one completion notification was created. This is an actual process interruption and PostgreSQL recovery drill, not a mocked lease expiration. It does not establish exactly-once crawling or a container-level egress boundary.
