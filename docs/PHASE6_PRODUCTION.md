# Phase 6 production architecture and current limits

## Current runtime

In the default local mode, the FastAPI process serves the API and built React assets, starts an in-process audit thread pool and a monitoring thread, and stores data in SQLite. Each audit runs the engine in a separate subprocess with rendering disabled. A process restart marks local queued and running audits as interrupted. An optional durable mode persists jobs, starts a separate worker and scheduler, and keeps the API out of audit execution. Queued jobs and monitoring schedules survive database reopen. No monitoring executes while the required processes are stopped. See [BACKGROUND_WORKERS.md](BACKGROUND_WORKERS.md).

The optional PostgreSQL adapter uses pooled psycopg connections and applies the same ordered schema migrations transactionally under a PostgreSQL advisory lock. PostgreSQL requires durable job mode. Database transactions coordinate job admission, claims, cancellation and leases across processes. **Do not run multiple API replicas or advertise production durability yet:** PostgreSQL multi-worker behavior and abrupt worker interruption remain untested, and public exposure stays disabled.

## Practical production target

Serve the built frontend through a TLS reverse proxy. Run the FastAPI API behind it, separate bounded audit workers and a single scheduler, PostgreSQL for transactional state, and a durable job claim/lease mechanism. Restrict worker egress to public HTTP(S) targets and prohibit browser rendering until subresource filtering and process isolation are verified. Keep application and worker credentials separate. Collect structured logs with request IDs and job IDs, health/readiness signals, and queue metrics. Back up PostgreSQL to protected storage and drill restoration before deployment.

The database-backed queue and separate worker/scheduler entry points are implemented, but container networking and full recovery drills remain. SQLite and the original in-process runner remain the tested lightweight local mode.

## PostgreSQL configuration

Install `backend/requirements-postgres.txt`, set `BRAND_PLATFORM_JOB_MODE=durable`, and set `BRAND_PLATFORM_DATABASE_URL` to a PostgreSQL connection URL. The URL is excluded from `Settings` representation; put it in the process environment or an external secret store, never in Git. Unset the variable for SQLite. Do not point this version at a shared production database until PostgreSQL worker recovery and network isolation are tested.

Authentication, audit creation, and assistant request limits now use a database-backed fixed window counter (migration 9), shared by processes using the same database. Keys are hashed before storage and old entries are removed incrementally. This does not cover network-edge abuse controls or per-tenant job quotas.

`/api/live` checks process responsiveness; `/api/ready` checks database access and the in-process scheduler and runner state. The older `/api/health` continues to report the schema version. These endpoints are local-only under the existing exposure guard and are not a complete worker or queue metrics system.

Phase 6.5 added a localhost-bound, isolated PostgreSQL 17 test container. Actual migrations reached schema 11 and repeat startup was idempotent. Three opt-in integration tests passed for API authentication, reports, recommendations, conversations, tenant isolation, atomic duplicate admission and claims, lease/retry behavior, and an SQLite copy with transactional rollback. The copy drill used representative linked records and verified digests. These results do not yet cover a production cutover, PostgreSQL backup/restore, forced worker-process interruption, crawler egress isolation or Docker application services. See [POSTGRES_MIGRATION.md](POSTGRES_MIGRATION.md).
Phase 6.5 added a localhost-bound, isolated PostgreSQL 17 test container. Actual migrations reached schema 11 and repeat startup was idempotent. Three opt-in integration tests passed for API authentication, reports, recommendations, conversations, tenant isolation, atomic duplicate admission and claims, lease/retry behavior, and an SQLite copy with transactional rollback. The copy drill used representative linked records and verified digests. A separate custom-format PostgreSQL backup was restored into a new database and every table matched its source digest. These results do not yet cover a production cutover, forced worker-process interruption, crawler egress isolation or Docker application services. See [POSTGRES_MIGRATION.md](POSTGRES_MIGRATION.md) and [BACKUP_RECOVERY.md](BACKUP_RECOVERY.md).
