# Backup and recovery

## SQLite

Run from `backend` with the application data on a durable drive:

```text
python -m brand_platform.backup backup PATH_TO_PLATFORM_SQLITE3 PATH_TO_NEW_BACKUP_SQLITE3
python -m brand_platform.backup verify PATH_TO_NEW_BACKUP_SQLITE3
python -m brand_platform.backup restore PATH_TO_BACKUP_SQLITE3 PATH_TO_NEW_RESTORED_SQLITE3
```

The backup uses SQLite's online backup API and verifies integrity and foreign keys. Backup and restore refuse to overwrite an existing destination. Stop application writes for a restore, verify the restored copy, then switch `BRAND_PLATFORM_DATA_DIR` to a directory containing the restored database. Test this switch before deleting or archiving anything. Set retention and offsite storage policy according to actual recovery needs; no automatic retention or offsite upload is configured.

## PostgreSQL

Use `pg_dump --format=custom` to a new file in protected storage and `pg_restore` into a new empty database. Verify schema migrations, table counts, ownership joins, and representative API reads before switching the application URL. Keep the old database intact for rollback. Set retention, offsite copies and encryption according to deployment requirements; the local drill below did not implement automatic retention or offsite storage.

Phase 6.5 ran this isolated PostgreSQL 17 drill on a test container. The source was `phase65_mig_197922c2ffd1`; a new destination `phase65_restore_6c21ec41463c` was created. Commands were executed only against the named test container, with the dump copied to ignored D: project storage:

```text
docker exec brand-ai-phase65-postgres pg_dump -U phase65 -d phase65_mig_197922c2ffd1 --format=custom --no-owner --no-acl -f /tmp/phase65-phase65_mig_197922c2ffd1.dump
docker cp brand-ai-phase65-postgres:/tmp/phase65-phase65_mig_197922c2ffd1.dump backend/var/phase65/phase65-phase65_mig_197922c2ffd1.dump
docker exec brand-ai-phase65-postgres psql -U phase65 -d postgres -v ON_ERROR_STOP=1 -c "CREATE DATABASE phase65_restore_6c21ec41463c"
docker exec brand-ai-phase65-postgres pg_restore -U phase65 -d phase65_restore_6c21ec41463c --exit-on-error --single-transaction --no-owner --no-acl /tmp/phase65-phase65_mig_197922c2ffd1.dump
```

The destination was empty before restore. Every platform table matched the source count and ordered row digest. Both databases were at schema 11. Password authentication, audit/report reads, conversation ownership, monitoring history and the queued job were verified in the restored database. No existing database was overwritten. For another restore, choose a **new** empty destination and a **new** backup path; never run the sample `CREATE DATABASE` against a database that already exists.

## Interruption recovery

The default local runner marks active audits interrupted on process restart. Their stored reports and historical records remain available. In durable mode, queued audits persist and an external worker requeues expired running leases after a delay; the scheduler resumes monitoring from stored due times and notification state. Neither mode runs work while its required processes are stopped. Phase 6.5 force-killed a dedicated worker tree with a live fixture child; its expired lease was recovered and a replacement worker stored one report version. The isolated PostgreSQL restore above passed; production offsite and point-in-time recovery remain unverified.
