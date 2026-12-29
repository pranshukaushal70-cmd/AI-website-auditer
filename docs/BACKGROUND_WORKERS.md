# Durable audit worker and monitoring scheduler

The default `BRAND_PLATFORM_JOB_MODE=local` keeps the original bounded in-process runner and scheduler for lightweight local use. Set `BRAND_PLATFORM_JOB_MODE=durable` for a database-backed queue and run three processes against the same database:

```text
python -m brand_platform --port 8001
python -m brand_platform.durable_jobs worker
python -m brand_platform.durable_jobs scheduler
```

Run these from `backend`. In SQLite mode, set the same `BRAND_PLATFORM_DATA_DIR` for all three. In PostgreSQL mode, install `requirements-postgres.txt` and set the same protected `BRAND_PLATFORM_DATABASE_URL` for all three; PostgreSQL configuration refuses local job mode. Start only one scheduler process. The API does not run audits or monitoring ticks in durable mode. `/api/ready` requires recent worker and scheduler heartbeats and database access; `/api/live` only checks that the API is responding. `/api/queue/metrics` is owner-authenticated and shows aggregate job counts.

Job admission and duplicate host checks run in one transaction. Worker claims use SQLite's write transaction or PostgreSQL row locking with `SKIP LOCKED`. Workers have bounded concurrency, update leases while processing, and check persistent cancellation flags. Queued jobs survive process restart. A worker restart requeues expired leases; failures retry up to three attempts with capped exponential delay. Each audit keeps its existing engine runtime and stage limits. A per-user concurrent/queued audit cap defaults to two via `BRAND_PLATFORM_MAX_USER_JOBS`. Monitoring runs and notification state are persisted; `/api/watchlist/history` is owner-scoped. Monitoring continues only while its scheduler and worker are running.

Verification so far includes a real offline fixture audit picked up after database reopen, cancellation and retry unit tests, simulated stale-lease recovery, atomic duplicate admission across SQLite connections, and persistent monitoring notification tests. **A forced worker-process interruption with a live child process and PostgreSQL multi-worker integration have not yet been exercised.** This queue is not certified for unattended production until those tests and Docker/network controls pass. If all services stop, no monitoring or audit execution occurs; queued work waits for the worker to return.

Phase 6.5 exercised two independent worker processes against isolated PostgreSQL 17. Bounded public audits of example.com and IANA overlapped, completed with reports, and each had one claim. A separate dedicated worker running a deliberately slow local fixture was force-killed with its child process. Its lease expired, the job was requeued, and a replacement worker completed it on attempt two with one stored report version. The test advanced only that test job's retry timestamp after verifying backoff to avoid an idle wait. A scheduler restart did not duplicate the watch run; completion generated one notification. The repeatable Windows drill is `backend/integration/verify_worker_recovery.py` and requires `BRAND_PLATFORM_TEST_POSTGRES_URL` to point to the dedicated `127.0.0.1:55432/phase65` server. These results demonstrate at-least-once retry and idempotent report publication in this scenario, **not exactly-once crawl execution**. Container egress, long-running interruption and unattended production operation remain open.
