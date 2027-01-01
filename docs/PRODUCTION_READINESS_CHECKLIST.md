# Phase 6.5 production release gates

**Current checklist:** [Phase 8 release readiness](PHASE8_RELEASE_READINESS.md). The historical gate table below records the Phase 6.5 state and later notes; do not use it alone for a current release decision.

Status as of 2026-12-29. This is evidence from isolated tests, not permission to deploy publicly.

| Gate | Evidence | Status |
| --- | --- | --- |
| Real PostgreSQL schema and operations | PostgreSQL 17, schema 11, API/auth/tenant and concurrent queue integration tests | Verified in isolated instance |
| SQLite transfer and rollback | 14 table count/digest checks, injected transaction rollback, retry and repeat refusal | Verified in isolated databases |
| PostgreSQL restore | Custom dump restored to a new database with all 14 table digests and schema matching | Verified in isolated databases |
| Worker interruption | Separate workers overlapped; killed dedicated worker/child recovered after lease expiry; one report version | Verified for tested failure, at-least-once attempts |
| Scheduler restart | One watch run and one notification after restart | Verified in isolated database |
| Container worker egress | Unprivileged worker denied six local/private/metadata targets and connected to example.com:443; firewall counters checked | Verified for tested destinations |
| Public HTTP crawl through stack | One-page example.com audit through localhost Caddy/API/worker: robots checked, 12 findings, eight deterministic recommendations, cross-tenant 404 | Verified |
| API/frontend service restart | Separate networks and a mode-0660 Unix socket relay replaced namespace sharing; API restart recovered API route to 200 without recreation, and static frontend stayed at 200. Frontend health changed unhealthy/healthy when API stopped/started | Verified for controlled restart; automatic crash restart still open |
| Browser subresource isolation | Rendering disabled by platform subprocess; no separate browser request policy or malicious-page integration | **Open: keep rendering disabled** |
| DNS rebinding and redirect defense | Injected public-to-loopback DNS switch against a controlled local HTTP server blocked all three fetchers; live worker firewall blocked an internal HTTP fixture | Tested layers; adversarial DNS-server and browser-path tests still open |
| TLS and file secrets | Local Caddy internal CA on localhost:18443, validated TLS chain and secure cookie/proxy tests; owner-only secret file check in nonroot Linux container | Verified locally; public ingress and trusted certificates **open** |
| Backup and restore | Phase 7 separate PostgreSQL restore: 15 table counts, 14 stable digests; SQLite copy/restore and injected partial-output cleanup passed | Verified locally; scheduling, encryption, offsite and point-in-time recovery **open** |
| Live Gemini | No configured key in Phase 7; deterministic fallback and controlled provider tests only | **Open: no live model response** |
| Dependency advisories | `npm audit --omit=dev`: 0 runtime findings after React Router 7 and compatible patches; full lockfile: 8 development-tool findings (3 moderate, 2 high, 3 critical). `pip-audit`: 1 Pillow 13.0.0 advisory without a published fix; 14 earlier Starlette findings cleared by FastAPI/Starlette update | **Open: developer-tool and Pillow advisories** |
| Production security assessment | No independent penetration test or review of final deployment perimeter | **Open** |

Public exposure and a production-ready claim remain blocked by browser isolation, deployment TLS/secrets/ingress and operational recovery gaps. The localhost development service at port 8001 and the isolated stack at port 18001 are different environments.

Phase 7 local HTTPS is `https://localhost:18443` with an internal CA. It does not close the public TLS/ingress gate. The dependency counts above are point-in-time advisory-feed results, not a guarantee of future vulnerability absence.

Phase 7's additional one-page Python.org audit completed in the firewalled worker; W3C returned HTTP 403 and its report was partial. Additive v3 original fixtures produced 12/12 correct labels in a single-annotator offline check, but this does not validate general real-site precision. See `PHASE7_LIVE_EVALUATION.md`.

Phase 8 Checkpoint A updated frontend development dependencies and cleared the npm advisory report locally, but Trivy 0.77.0 found substantial Debian, Alpine and Caddy binary findings in the existing and rebuilt images. Pillow remained unfixed in the published advisory feed. See `PHASE8_IMAGE_SECURITY.md`; the dependency/container release gate remains open. Local ingress checks and 114 focused tests passed, but the public proxy/client-IP and browser-isolation gates remain closed. Rust and Debian one-page audits completed; one Rust stale-activity false positive was corrected in source and needs a rebuilt-worker live rerun. See `PHASE8_CONTINUATION.md` and `PHASE8_LIVE_EVALUATION.md`.

The separate Phase 7 localhost Docker project passed the authenticated workflow and a persistent login rate-limit restart check. Bounded readiness p95 was 12.3 ms for 100 sequential keep-alive requests and 81.6 ms for 100 requests at four clients; no sustained capacity claim follows. Axe-core found zero automated violations after a wordmark label fix across 18 scanned views, but contrast/name checks were inconclusive and assistive-technology testing remains open. See `PHASE7_PERFORMANCE_ACCESSIBILITY.md`.
