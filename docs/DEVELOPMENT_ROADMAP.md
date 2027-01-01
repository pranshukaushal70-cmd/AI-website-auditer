# Development roadmap — proposed work

## Phase 9 candidate sequence — after Phase 8, no deployment authorized

1. Build and adversarially test a credential-free browser service with its own deny-by-default network namespace, redirect/DNS/subresource validation and strict resource limits. Keep rendering disabled until the gate passes.
2. Resolve or formally assess the reported API, worker, frontend and PostgreSQL image advisories through pinned base-image and dependency updates, compatibility tests and rescans.
3. Verify a public-ready edge configuration in an isolated environment: trusted proxy/client IP, TLS certificates, host/CORS/CSRF/cookie behavior, rate limiting and independent perimeter assessment.
4. Add encrypted scheduled backups and separately authorized offsite restores; measure recovery under representative data sizes and failures. Complete human accessibility review and independent real-site labels.
5. If a no-card host is selected, design an explicit reduced prototype mode and tell users when background processing and monitoring are unavailable. Any public deployment requires separate authorization after release gates close.

## Phase 8 recommended sequence — 2026-12-30

First close the critical browser subresource and public ingress release gates with an independent network-boundary review; retain disabled rendering if isolation fails. Then implement scheduled encrypted offsite backup and restoration, client-aware edge limits, secret rotation, production TLS/host configuration, and target-environment crash/recovery drills. Resolve or review the Pillow/development-tool advisories, obtain human accessibility and real-site finding labels, and optionally test Gemini with an operator-provided key. Only after the gates pass, prepare a canary and rollback plan for an explicitly authorized prototype. `PHASE8_DEPLOYMENT_PLAN.md` compares current no-card free prototype options; none is verified as a reliable always-on production host for this five-service architecture. No deployment was performed in Phase 7.

All items below are planned unless explicitly described as already present in `PROJECT_STATUS.md`.

## Phase 2: reliable local product

1. Expand the labelled evaluation corpus with real, permissioned sites, multi-page cases, a second annotator, and precision/recall by detector. Version the fixtures and acceptance thresholds.
2. Convert free-text evidence into typed observations: URL, selector, observed value, expected value, fetch/render status, confidence and source timestamp. Keep existing JSON compatibility through versioned adapters.
3. Extend readiness scoring with calibrated category weights, coverage penalties, uncertainty intervals and sensitivity tests. Keep every penalty traceable to evidence and show when data was unavailable.
4. Build dedicated GEO/AEO checks: entity consistency, answer extraction, citation-ready passages, FAQ and product answer coverage, and machine-readable facts. Add technical SEO coverage for canonical/indexing, internal links, sitemap quality, structured data and mobile rendering. Measure each detector before surfacing it as a score.
5. Improve the premium dashboard around job state, evidence drill-down, historical trend charts, comparisons, recommendations and export. Add accessibility and responsive browser tests.

## Phase 3: secure intelligence workflows

6. Add opt-in, provider-agnostic LLM recommendation drafting grounded only in captured evidence. Require citations to observations, validate structured outputs, redact sensitive data, bound cost and tokens, and label generated advice. Keep deterministic checks as the source of truth.
7. Introduce a task graph for specialized research/review agents only after the work needs it: crawl, entity resolution, competitor comparison, recommendation and QA. Persist provenance and human review state; do not equate existing subprocess scripts with autonomous agents.
8. Add explicit competitor sets, comparable public evidence, normalized peer metrics, freshness dates and clear limits on cross-site inference.
9. Add authenticated accounts, tenant isolation, authorization tests, secure sessions, audit ownership, retention controls and database migrations. Only then design public deployment. Move SQLite to managed PostgreSQL when multi-user concurrency and operational requirements justify it.

## Phase 4: operations and release

10. Add scheduled monitoring with change detection, alert preferences, job deduplication, retry/backoff and per-site crawl budgets. Preserve robots compliance and consent history.
11. Keep PDF export and improve branded templates, accessibility and provenance. Add historical comparison in UI and exports using existing run data.
12. Containerize API/worker/frontend, add health checks, resource limits, non-root execution and a safe egress policy. Split queue/workers for horizontal scaling; add observability and backups.
13. Extend existing GitHub Actions with dependency/security scans, browser tests and container tests, then stage releases with rollback. Evaluate free tiers only after authentication and egress isolation are implemented; free quotas and platform terms must be verified at deployment time. No paid service or card is required for current local development.

### Free deployment options to evaluate later

- [Cloudflare Pages](https://developers.cloudflare.com/pages/platform/limits/) can host the built React assets on its free plan. It does not run this Python crawler/API as written; a separate secured backend would still be needed.
- [Render free web service and static site](https://render.com/docs/free) can host a prototype, and its [getting-started guide](https://render.com/docs/your-first-deploy) says no payment is required. Its free service sleeps, has monthly limits, and its filesystem is ephemeral. The current loopback-only server cannot be deployed there without first implementing authentication, deployment controls and persistent storage. Render explicitly says its free instances are not for production applications.
- [GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/creating-a-github-pages-site) can host a public demo or documentation from a public repository on GitHub Free. [GitHub's limits](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits) exclude commercial SaaS hosting, so this is not the platform's production target.

These are research options, not deployed or approved infrastructure. Recheck terms, quotas and card requirements at implementation time.

Release gates: repeatable offline fixtures; measured detector quality; passing API/UI/security suites; explicit tenant isolation; safe crawler egress; operational recovery and documented deployment limits.

## Phase 2 implementation checkpoint

Typed check evidence, additive category scoring, sampled broken-link/exact-duplicate/Open Graph signals, and optional `llms.txt` discovery have been implemented in the D: temporary worktree. These are bounded diagnostic additions, not complete GEO/AEO/SEO coverage. Further Phase 3 work should prioritize a larger independently annotated dataset, page-level source/provenance fields, safe rendering isolation, near-duplicate and fuller internal-link sampling, entity/topic coverage, performance measurement, and calibration of scores against observed outcomes. Authentication and a durable multi-user data model remain prerequisites for public deployment.
# Phase 4 proposed work

Refine the dashboard's visual system and mobile layouts; expand accessible keyboard and screen-reader flows; add richer audit comparison and progress views; evaluate recommendation quality on independently labelled real-site audits when public-site network access is available; and run controlled provider integration checks with an operator-supplied key. Keep the deterministic engine as the source of measured findings and reserve deployment for explicit authorization.
# Phase 5 proposed work

Run independent real-site evaluations when outbound network access is available; expand accessibility auditing with automated and manual assistive-technology checks; add persisted assistant conversations only if users need cross-session history; and evaluate provider-generated implementation steps against a labelled, evidence-grounded rubric. Consider deployment and authentication only after an explicit request and a separate security design review.
# Phase 5 security gate — 2026-12-28

Authentication and owner-scoped audits are the prerequisite for competitor, history and monitoring features. The next work adds competitor sites and comparable audit views, then historical trends and local watchlists. Public deployment remains a separate future project requiring TLS, durable rate limiting, account recovery and infrastructure review.
# Post-Phase 5 roadmap — 2026-12-28

## Phase 6 continuation — 2026-12-29

1. Verify the optional PostgreSQL adapter and SQLite copy utility against an isolated PostgreSQL server. Exercise migration rollback, repeat startup, row counts, report reads, and cross-owner API access; then complete Checkpoint A.
2. The durable claimed job table, bounded worker service, and separate scheduler are implemented in SQLite mode. Complete forced process-interruption and PostgreSQL multi-worker tests, verify lease recovery and cancellation under failure, then claim Checkpoint B.
3. Verify persistent abuse limits against PostgreSQL and across processes. Production configuration validation and session rotation are implemented; complete account-enumeration resistance, crawler egress and browser subrequest isolation before public exposure or Checkpoint C sign-off.
4. Add container services, readiness/metrics, PostgreSQL restore drills and CI integration jobs (Checkpoint D). Run live Gemini and public-site checks only with a configured key and allowed network, then complete the final regression and backup (Checkpoint E).

Bounded public HTTP audits of example.com and IANA completed on 2026-12-29 with TLS verification, one page per site and robots checks. Isolated API imports verified deterministic recommendations, competitor comparisons and exports. Checkpoint E remains open because the Gemini key is absent and the full production-mode gates are unmet. See `TEST_REPORT.md`.

Phase 6.5 Checkpoint A now has real PostgreSQL 17 migrations and API integration, a representative SQLite copy with digest verification and injected transactional rollback, plus repeat-copy refusal. The next gates are a separate PostgreSQL restore drill, forced worker-process recovery, crawler/browser egress isolation, then Docker application integration and final regression. Public exposure stays disabled.
Phase 6.5 Checkpoint A now has real PostgreSQL 17 migrations and API integration, a representative SQLite copy with digest verification and injected transactional rollback, plus repeat-copy refusal. Checkpoint B restored a real PostgreSQL custom-format backup into a separate database and verified every table. The next gates are forced worker-process recovery, crawler/browser egress isolation, then Docker application integration and final regression. Public exposure stays disabled.
Phase 6.5 Checkpoint A now has real PostgreSQL 17 migrations and API integration, a representative SQLite copy with digest verification and injected transactional rollback, plus repeat-copy refusal. Checkpoint B restored a real PostgreSQL custom-format backup into a separate database and verified every table. Checkpoint C verified concurrent public audits by two PostgreSQL workers, actual worker-tree interruption and recovery, and one scheduler notification after restart. The next gates are crawler/browser egress isolation, Docker application integration and final regression. Public exposure stays disabled.

Phase 5 implements local authentication, tenant isolation, competitor comparison, historical analytics and in-process monitoring. Phase 6 should focus on a reviewed public deployment architecture: TLS and proxy trust configuration, durable distributed queues/scheduling, Redis or persistent abuse controls, PostgreSQL migration with row-level defense, email-based recovery, backup/restore drills, production-safe isolated rendering and broader accessibility/security review. It should also add paginated analytics for large histories and externally validated real-site evaluation when access is available. Deployment is not part of Phase 5; the older proposals below are retained as planning history.

## Phase 6.5 verification update - 2026-12-29

Isolated PostgreSQL migration, rollback, backup/restore, concurrent workers, force-kill recovery and scheduler restart are verified. A five-service Docker stack and restricted worker egress completed an actual bounded public audit through localhost. Remaining release gates before public deployment: isolate browser subresources in a separate credential-free network namespace, add production TLS/secret delivery and offsite backup/retention drills, test adversarial DNS rebinding end to end, and commission a deployment security review. Live Gemini remains pending a user-supplied key. Phase 7 should focus on these gates and operational load/recovery exercises; this Phase 6.5 test stack is not production ready.
