# Phase 7 release readiness — local verification only

Status: **not production-ready; public exposure disabled.** Evidence refers to the canonical D-drive repository and localhost-only test stacks. Checkpoint commit SHAs and exact test counts are in `PHASE7_CONTINUATION.md` and `TEST_REPORT.md`.

| Release gate | Actual evidence | Decision |
| --- | --- | --- |
| Source, remote and baseline | Canonical `main`; Checkpoint F `9e54f403` pushed with matching remote SHA; hosted CI and security scans passed; final local regression passed 556 with two skips | Source and checkpoint verified |
| Database and queue | PostgreSQL 17 schema 11, Phase 6.5 multi-worker lease recovery, Phase 7 isolated authenticated workflow and database restore | Local integration verified; no exactly-once claim |
| API/frontend restart | Separate socket relay; controlled API restart returned frontend API route to 200 with unchanged test records | Controlled recovery verified; automatic crash-loop failover not proven |
| Crawler URL and network policy | Injected DNS switch blocked three urllib fetchers; live firewall blocked internal fixture and allowed public HTTPS | Tested layers verified; adversarial DNS server and independent review open |
| Browser rendering | Platform rendering disabled; no separate browser namespace/subresource policy integration | **Critical blocker: keep disabled** |
| TLS, secrets and ingress | Local internal-CA HTTPS, secure-cookie/proxy tests, owner-only Linux secret-file test | Public certificates, client-IP edge limits and production host chain **open** |
| Real provider | No Gemini API key; deterministic fallback and controlled provider tests | Live Gemini **open**, optional feature |
| Real sites and evaluation | Python.org one-page complete; W3C 403 partial; v3 12-label fixture result reproduced | Limited evidence; independent real-site labels and recommendation review open |
| Performance | 100+100 keep-alive readiness requests and 20 Edge navigations measured on 4 CPU/3.76 GiB Docker | Bounded laptop sample only; sustained capacity unknown |
| Accessibility | 18 axe scans clear after wordmark fix; mobile keyboard skip link and responsive check | Contrast/name incomplete, screen-reader/user testing **open** |
| Backup and restoration | Separate PostgreSQL restore: 15 counts and 14 stable digests; isolated SQLite restore and injected interruption test | Scheduling, encrypted offsite, PITR and proven RPO/RTO **open** |
| Dependencies and CI | Local `npm audit` runtime zero, eight dev findings; pip-audit one Pillow finding; Node 24 LTS Docker build passed; CI uses read-only permissions and secret scan; hosted F checks passed | Advisories and container image CVE scan unresolved |
| Production perimeter | Loopback exposure guard remains enabled; all test host ports bind localhost | **Critical blocker: no public deployment** |

Before any release, complete the critical browser and ingress gates, verify trusted TLS and client-aware rate limits, implement external secrets and backups, resolve or formally accept advisories, run human accessibility and independent security reviews, and repeat restart/recovery drills on the target infrastructure. Local test results do not establish a production service-level objective.

Local startup: use the existing lightweight SQLite entrypoint described in `README.md`, or start the isolated Compose profile using the ignored private environment file as described in `DOCKER.md`. The original app is `http://127.0.0.1:8001/`; the Phase 6.5 stack uses `http://127.0.0.1:18001/` and local `https://localhost:18443/`; the disposable Phase 7 test stack uses localhost 18002/18444. For rollback, preserve the current database, take and verify a new backup, stop only the targeted application services, start the prior verified image with compatible configuration, and restore only into a **new** database if needed. Never replace the existing data volume in place.
