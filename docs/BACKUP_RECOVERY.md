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

Use `pg_dump --format=custom` to a new file in protected storage and `pg_restore` into a new empty database. Verify schema migrations, table counts, ownership joins, and representative API reads before switching the application URL. Keep the old database intact for rollback. Schedule and test backups using the chosen hosting environment; PostgreSQL backup and restore have not been exercised here because no PostgreSQL server was available.

## Interruption recovery

The default local runner marks active audits interrupted on process restart. Their stored reports and historical records remain available. In durable mode, queued audits persist and an external worker requeues expired running leases after a delay; the scheduler resumes monitoring from stored due times and notification state. Neither mode runs work while its required processes are stopped. Forced worker termination with a live child process and PostgreSQL restore are still unverified.
