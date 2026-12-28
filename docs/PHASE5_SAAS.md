# Phase 5 local SaaS architecture

## Ownership and migration

SQLite migrations 4–8 are ordered, transactional and idempotent. Migration 4 adds users, revocable sessions and nullable audit ownership. Pre-existing audits remain unclaimed, with their reports and findings intact. The preview-first `brand_platform.claim_legacy` operator command assigns selected legacy audits to an existing account. No account automatically receives historical data. Migrations 5–8 add owner-scoped competitor sites, watchlists, notifications and conversation messages. Removing a competitor archives its registration, retaining linked audit history. Removing a watch entry does not delete audits.

All audit, export, comparison, recommendation, conversation, competitor, history, watchlist and notification routes require a backend session and owner check. Unknown and foreign IDs return 404. Session cookies are opaque, HttpOnly, SameSite Strict and time-limited; only a token hash is stored. State-changing routes require the session CSRF token. Registration and login have bounded in-memory rate limits. Passwords use salted scrypt. No email recovery is offered without email infrastructure. The frontend route guard improves navigation but is not the authorization boundary.

## Competitor intelligence

Registered competitor sites are validated by the existing URL/SSRF gate and audited by the unchanged engine. The comparison endpoint accepts two completed audits belonging to the same owner; the target must be linked to a registered competitor. It computes internal category diagnostics from stored typed checks. Gaps and strengths require the same assessed check ID on both reports. Score deltas disappear if the engine/category model, crawl budget, page count or evidence coverage differs materially, or either run is partial. CSV and PDF exports carry the caveats. There are no traffic, ranking, revenue, citation-frequency or market-share estimates.

## Historical analytics

The timeline reads an owner's stored reports for one host, within optional inclusive date bounds. It reports score/category series, evidence coverage and new/resolved/recurring/inconclusive findings via the existing comparison engine. Methodology and crawl-scope mismatches break trend lines and suppress deltas. JSON, CSV and PDF are available. Stored history is capped to the most recent 500 runs per host in this local view; wider archives need pagination in a later phase.

## Monitoring and notifications

The in-process scheduler wakes every 30 seconds while FastAPI is running. Calendar-based daily, weekly and monthly due dates are persisted in SQLite. Atomic claims and active-job checks prevent duplicate scheduled/manual runs. Jobs use the existing bounded worker queue, request limits, robots handling and URL/SSRF validation. A five-minute lease and at most three bounded admission retries handle transient starts; app shutdown stops scheduling. Completed runs create one owner-scoped in-app notification with observed new/resolved/inconclusive counts. Job cancellation calls the existing runner. Monitoring does not continue with the app stopped; durable external scheduling and multi-process leases are future production work.

## Database and deployment boundary

SQLite uses WAL, short-lived connections, serialized writes and indexes on owner/history/due queries. It is appropriate for a local single-process workspace. A PostgreSQL migration would translate the schema, backfill ownership explicitly, introduce row-level policies as defense in depth, move jobs to a durable queue and replace in-memory auth rate limits before a public multi-node deployment. No production deployment is included in Phase 5.
