# Phase 10 deployment preparation — 2027-01-02

**Decision: local Docker demonstration is ready; public deployment is blocked.** No cloud account, public resource, billing method or deployment was created. `deploy/phase10/production.env.example` is a planning template, not a deployable profile. Recheck provider terms at the time of authorized deployment.

## Current verified architecture

```mermaid
flowchart LR
  U[Local browser] --> C[Caddy frontend and local HTTPS]
  C --> A[FastAPI via Unix socket relay]
  A --> P[(PostgreSQL)]
  W[Durable audit worker] --> P
  S[Monitoring scheduler] --> P
  A --> G[Gemini API, bounded enhancement]
  W --> E[Deterministic audit engine]
```

Phase 9 verified five healthy Docker services on loopback, 609 passing tests and two Windows-only skips, a real `gemini-3.5-flash-lite` audit enhancement, an encrypted synthetic PostgreSQL dump and isolated schema-11 restore. Deterministic checks and citations remain the factual source. Local URLs are `http://127.0.0.1:18001/` and `https://localhost:18443/` (internal CA). The local HTTPS certificate is not a public certificate.

## Current free-hosting research

| Provider | Official free limits and payment condition | Fit |
| --- | --- | --- |
| [Render Free](https://render.com/docs/free) | $0 web service, [512 MB and 0.1 CPU](https://render.com/docs/compute-plans); 750 shared free instance-hours/month; sleep after 15 minutes idle with roughly one-minute wake; ephemeral disk; managed TLS. Hobby workspace includes [5 GB outbound bandwidth and 500 build minutes](https://render.com/hosting/static-sites) monthly; without a payment method, excess bandwidth suspends free services and excess build minutes stops new builds. Free Render PostgreSQL expires after 30 days. [Docker Free web](https://render.com/hosting/docker) needs no card; background workers and cron are paid service types. | Candidate single-web reduced demonstration only after code and security gates close. No continuous jobs or monitoring. |
| [Neon Free PostgreSQL](https://neon.com/docs/introduction/plans) | $0, no card, 100 CU-hours/project/month, 1 GB storage/project, 5 GB transfer/project/month, scale to zero after five idle minutes. Quota exhaustion suspends compute until reset; no free SLA. [Pricing](https://neon.com/pricing) confirms permanent free plan. | Persistent demonstration database, subject to quota and independent backup. Use direct Gemini API; Neon AI Gateway is a separate prepaid product. |
| [Vercel Hobby](https://vercel.com/docs/plans/hobby) | $0 with function/transfer limits and [300-second maximum function duration](https://vercel.com/docs/functions/limitations); [Hobby terms](https://vercel.com/legal/terms) restrict use to personal, non-commercial projects. Card condition for this account path was not established. | Static UI possible; current durable Python worker/scheduler and same-origin security design do not map to functions. |
| [Cloudflare Pages](https://developers.cloudflare.com/pages/platform/limits/) / [Workers Free](https://developers.cloudflare.com/workers/platform/limits/) | Pages has 500 builds/month. Workers Free has 100,000 requests/day, 10 ms CPU/request and 128 MB memory. Card condition was not established for this account path. | Static UI possible; current Python crawl/worker cannot run within Workers Free bounds. |
| [Koyeb Free](https://www.koyeb.com/docs/faqs/pricing) | One free 512 MB, 0.1-vCPU web instance and limited database hours; official FAQ requires a card and describes a temporary $29 authorization hold. | Excluded by no-card requirement and worker capacity. |
| [Fly.io Free](https://fly.io/pricing/) | $5 monthly usage allowance, card required; usage above allowance can incur cost. | Excluded by no-card/no-paid rule. |
| [Oracle Cloud Free](https://www.oracle.com/cloud/free/faq/) | Always Free compute exists, but signup requires payment-card verification and capacity/availability vary. | Excluded by no-card preference and operational uncertainty. |

No investigated no-card free combination reliably hosts the **full five-service** platform. Do not keep a sleeping web service awake by synthetic traffic and call that continuous processing.

## Proposed profiles and release gates

**A. Reduced online demonstration, research only:** one same-origin Render Free Docker web endpoint for frontend and API, external Neon Free PostgreSQL, managed runtime-only secrets and direct free-tier Gemini. A future deliberately reduced execution mode would need to handle only bounded user-initiated audits while the instance is awake, persist state in PostgreSQL, and clearly disable scheduled monitoring and continuous worker promises. The current app has no such verified mode. The API launcher and `ExposureGuard` refuse public clients/hosts; production settings require PostgreSQL and durable jobs; `/api/ready` requires worker and scheduler heartbeats. Consequently this is **not deployable from the current repository**. Authentication, Gemini enhancements, evidence-backed recommendations and reports are proposed features after a dedicated public-ingress and job-lifecycle implementation and full test. They are verified locally only.

**B. Full deployment target:** PostgreSQL, API, worker, scheduler and frontend behind reviewed public HTTPS ingress. Run a bounded worker with independent network controls, managed secret files, scheduled encrypted offsite backups with separate key custody, restore drills, and monitoring/alerts. This needs always-on funded or institutionally provided compute. Render's free worker/cron absence and web sleep rule make full free no-card operation infeasible.

```mermaid
flowchart LR
  U[Public browser] --> I[Reviewed TLS ingress and abuse controls]
  I --> F[Frontend]
  I --> A[API]
  A --> P[(Managed PostgreSQL)]
  W[Isolated bounded worker] --> P
  S[Always-on scheduler] --> P
  B[Encrypted scheduled backup] --> O[Authorized offsite store]
```

## Security release gate

The current loopback-only guard, fixed Host policy and proxy assumptions must be redesigned and tested for a trusted public edge, canonical client IP, strict Host/origin allowlists, CSRF, secure cookies, TLS and rate limits. Preserve the present fail-closed behavior until a separate public-ingress review passes. Do not use a tunnel as a shortcut. Browser rendering stays disabled until redirect, subresource and DNS-rebinding isolation is verified. The local Gemini `.env` mount is read-only and API-only, but its Windows-backed mode was `0777`; hosted secret-file permissions and non-root access need verification. Never pass secrets as Docker build args or copy them into images; [Render warns](https://render.com/docs/docker-secrets) that Docker secret files enter the build context unless `.dockerignore` excludes them.

Phase 9 Trivy results on the then-running bytes: API 259 (55 high), worker 263 (55 high), scheduler 259 (55 high), frontend 38 (nine high, Caddy Go binary), PostgreSQL 159 (73 high, one critical). These are **open findings**, not a passing image gate. PostgreSQL critical CVE-2025-68121 is Go TLS resumption metadata in `gosu`; the privilege-drop utility has no expected TLS path, but it is still present. The [gosu maintainer's security policy](https://github.com/tianon/gosu/security) explains why embedded Go-version matches need reachable-code review; this does not suppress the scan. Caddy Go findings need a compatible rebuilt upstream image and fresh scan. The [Pillow advisory](https://security-tracker.debian.org/tracker/CVE-2026-137940) affects versions before 13.1.0 via ImageMath integer divide/modulo; the application does not call that path. [Pillow 13.1.0](https://pypi.org/project/pillow/) was published on 2027-01-02 and is now pinned. A separate verification API image built with it; full resolved pip audit found zero known vulnerabilities and fresh Trivy reported 258 matches (55 high, zero critical) with no Pillow match. The running application images retain their Phase 9 bytes and need a separately verified rebuild before claiming runtime remediation.

Public release additionally requires daily scheduled encrypted PostgreSQL backup, retention, **independent offsite** storage and key recovery, periodic new-database restore drills, alerting, image update cadence, manual accessibility review, and a staged penetration/abuse test. No actual RPO, RTO, SLA or production throughput is claimed.

## Resource and quota plan

The last Phase 9 five-container idle snapshot totaled **275.97 MiB**; a Phase 10 healthy-container snapshot is recorded in `TEST_REPORT.md`. The API, worker and frontend alone used about 176 MiB in that prior snapshot, before audit children, TLS proxy changes, build overhead or Postgres connections. This is **not a peak measurement** and cannot establish fit in a 512-MiB Render service. The current five services each have their own memory cap; combining them on one free instance would change the failure envelope. Measure concurrent RSS/working sets and process children during a bounded audit plus cold start before selecting a host. Worker concurrency is one in Compose, engine pages hard-cap at six (demo template uses one), stage timeout is 60 seconds, runtime cap is 240 seconds, and queued work is bounded. Gemini requests have a per-call cap, timeout, bounded retries and cache. Each PostgreSQL process pool currently allows up to eight connections; API, worker and scheduler can therefore provision up to 24, before other admin connections. Verify Neon pooled endpoint compatibility and provider connection limits before cloud use.

## Preparation, migration, rollback and operator steps

1. Obtain explicit authorization **after** release gates close; create provider accounts manually. Verify current Render/Neon card and quota terms. Do not attach paid billing. Create a separate synthetic demo Neon database and restrict access. Store URL and Gemini key as separate runtime secret files, accessible only to the API where required; never in Git, build args, static assets, logs or screenshot exports. Keep `.env` ignored.
2. Implement and test the chosen public ingress and reduced job lifecycle (Profile A) or always-on services (Profile B). Use a reviewed, immutable build, a single explicit HTTPS origin, trusted proxy allowlist and real client-IP-aware abuse controls. Do not use the local Compose file as public infrastructure-as-code.
3. Build frontend with `npm ci && npm run build`; build the appropriate backend images from `Dockerfile`. Run PostgreSQL migrations through the existing startup/migration path **against a new demo database first**, check schema and `/api/live` plus `/api/ready`, then test auth, tenant isolation, one bounded audit, Gemini and deterministic fallback, exports and secure cookies. A sleeping Profile A must have an honestly defined readiness and job recovery contract before this step can pass.
4. Before traffic, create and independently restore an encrypted backup into a **new** database. Define backup schedule, retention, key custody, alerts and access logs. Run a staged smoke and security test. Only then cut over public DNS/TLS under separate deployment approval.
5. For rollback, stop new writes, preserve the old database and backup, route traffic to the previous verified immutable image, and restore to a **new** database if a migration is incompatible. Verify schema compatibility and tenant-scoped reads before switching URLs. Never overwrite an existing database or volume.

The current dry run is intentionally local: existing Docker health, loopback ingress refusal, configuration validation, focused regression, and production build. It does not validate a public cloud environment or create any external resource.

## Portfolio demonstration and interview notes

Show the local Docker dashboard, submit a one-page authorized audit, trace deterministic evidence into eight recommendations, identify the one Gemini-enhanced recommendation and its validated citations, ask the saved assistant a question, export JSON/PDF, then show worker-backed monitoring and tenant isolation using synthetic accounts. Explain that AI improves implementation wording while the deterministic engine owns findings and scoring. Describe the API-only secret mount, bounded provider use and fallback, worker network restrictions, durable PostgreSQL jobs, local encrypted restore, and the intentionally closed public release gate. The architecture uses Python/FastAPI, PostgreSQL, React/TypeScript/Vite, Caddy, Docker Compose and Gemini. Explain free-service sleep and why it precludes continuous monitoring.
