# Phase 6 production architecture and current limits

## Current runtime

The FastAPI process serves the API and built React assets, starts an in-process audit thread pool and a monitoring thread, and stores data in SQLite by default. Each audit runs the engine in a separate subprocess with rendering disabled. A process restart marks queued and running audits as interrupted; the scheduler resumes checking persisted watchlist due times while the API is running. No monitoring executes when the application is stopped.

The optional PostgreSQL adapter uses pooled psycopg connections and applies the same ordered schema migrations transactionally under a PostgreSQL advisory lock. It is intended as the data layer for a later separate worker design. **Do not run multiple API replicas or advertise durable audit execution yet.** The current job manager uses a process-local lock and queue; its admission and startup recovery are not safe across independent replicas. Rate limits are also process-local. Public exposure stays disabled.

## Practical production target

Serve the built frontend through a TLS reverse proxy. Run the FastAPI API behind it, separate bounded audit workers and a single scheduler, PostgreSQL for transactional state, and a durable job claim/lease mechanism. Restrict worker egress to public HTTP(S) targets and prohibit browser rendering until subresource filtering and process isolation are verified. Keep application and worker credentials separate. Collect structured logs with request IDs and job IDs, health/readiness signals, and queue metrics. Back up PostgreSQL to protected storage and drill restoration before deployment.

This target is a design, not an implemented or deployed topology. SQLite and the current in-process runner remain the tested lightweight local mode.

## PostgreSQL configuration

Install `backend/requirements-postgres.txt` and set `BRAND_PLATFORM_DATABASE_URL` to a PostgreSQL connection URL. The URL is excluded from `Settings` representation; put it in the process environment or an external secret store, never in Git. Unset the variable for SQLite. Do not point this version at a shared production database until the durable worker, persistent rate limits, recovery tests, and network isolation are implemented and tested.

Authentication, audit creation, and assistant request limits now use a database-backed fixed window counter (migration 9), shared by processes using the same database. Keys are hashed before storage and old entries are removed incrementally. This does not cover network-edge abuse controls or per-tenant job quotas.

`/api/live` checks process responsiveness; `/api/ready` checks database access and the in-process scheduler and runner state. The older `/api/health` continues to report the schema version. These endpoints are local-only under the existing exposure guard and are not a complete worker or queue metrics system.

PostgreSQL support has adapter and migration unit coverage but **no live PostgreSQL integration result** in this checkpoint: no local PostgreSQL service or Docker daemon was available. The database copy utility is therefore not yet certified for a production migration. See [POSTGRES_MIGRATION.md](POSTGRES_MIGRATION.md).
