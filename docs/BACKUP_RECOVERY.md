# Backup and recovery


**Phase 10 deployment gate:** The Phase 9 encrypted synthetic PostgreSQL dump and new-database schema-11 restoration prove local mechanics. A public profile still requires an automatic schedule, retention, independently controlled encryption key, authorized offsite storage, alerts and periodic restore drills. [Phase 10 plan](PHASE10_DEPLOYMENT_PREPARATION.md). No private data was uploaded.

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

## Phase 7 local recovery drill and proposed policy

On 2026-12-30 a separate `brand-ai-phase7-stack` Compose project ran with its own PostgreSQL volume. The running test database had authenticated user, audit/report, job, conversation, competitor, monitoring and notification records. The following commands created a new dump and restored it to a **new** database; they must not be rerun with the same names. The local dump was copied into ignored D-drive project storage.

```text
docker exec brand-ai-phase7-stack-db-1 pg_dump -U phase65stack -d phase65stack --format=custom --no-owner --no-acl -f /tmp/phase7-e2e-8fa7d0.dump
docker cp brand-ai-phase7-stack-db-1:/tmp/phase7-e2e-8fa7d0.dump backend/var/phase65/phase7-e2e-8fa7d0.dump
docker exec brand-ai-phase7-stack-db-1 psql -U phase65stack -d postgres -v ON_ERROR_STOP=1 -c "CREATE DATABASE phase7_restore_8fa7d0"
docker exec brand-ai-phase7-stack-db-1 pg_restore -U phase65stack -d phase7_restore_8fa7d0 --exit-on-error --single-transaction --no-owner --no-acl /tmp/phase7-e2e-8fa7d0.dump
```

The 60,760-byte D-drive dump had SHA-256 `221732f76412d7a77d6928715117f2e74c06ab84322f6729fb37397911c9bf8d`. The read-only verifier compared all 15 table counts and all 14 stable table content digests. `service_heartbeats` had the same two rows, but live workers changed heartbeat timestamps after the dump, so its moving-source digest was excluded. The restored database reached schema 11; counts included 9 users, 10 audits/jobs, 7 reports, 6 conversation messages, 2 monitoring runs and 2 notifications. No existing database was overwritten. This is a small local restore, not a production recovery-time measurement.

An isolated SQLite schema-11 database was copied to `backend/var/phase65/phase7-local-transfer/` and restored to a distinct file. Both copies passed integrity and foreign-key checks, measured 225,280 bytes, and returned the same representative audit. A three-test SQLite backup suite passed, including an injected destination failure: only the newly created incomplete output was removed; a separate existing file and the source remained intact. The transfer stayed on the D drive and is **not** offsite storage.

Suggested deployment policy, pending implementation and drills: take a verified daily backup; retain 7 daily, 4 weekly and 12 monthly recovery points in protected storage; use a separate encrypted destination with a managed encryption key and tested key-recovery procedure. An `age` recipient key or equivalent open-source encryption can be configured by an operator, with the private key held outside the application host. Design for a 24-hour RPO and 4-hour RTO only after scheduling, offsite transfer, regular restore drills and alerting have actually met those objectives. Write dumps to a uniquely named `.partial` path, validate with `pg_restore --list`, then atomically rename to a final name so an interrupted dump cannot masquerade as complete. Automatic scheduling, retention pruning, encryption, offsite transfer, point-in-time recovery and those RPO/RTO objectives remain unverified.

## Phase 8 SQLite snapshot rotation — local only

`python -m brand_platform.backup_rotation SOURCE_SQLITE3 DEDICATED_BACKUP_DIRECTORY --keep 7` creates a verified SQLite online snapshot under a unique name, computes a SHA-256 manifest and atomically publishes the completed file. `--keep` is optional; without it no existing snapshots are pruned. With it, only older files matching this tool's exact managed name pattern **and** matching their SHA-256 manifests are removed. Unknown, symlinked and corrupted files remain for review. Use a dedicated directory. This is a one-shot command for an external scheduler such as Task Scheduler or a systemd timer; the application does not automatically run it.

The existing backup helper now closes SQLite connections explicitly. The new interruption and retention tests passed five focused backup tests in total. A separate ignored D-drive drill created three snapshots from a synthetic schema-11 database, retained two, restored the newest into a different file, and verified integrity and the representative audit. Backup calls took 0.058, 0.029 and 0.047 seconds; copy, verification and restore took 0.042 seconds for a 225,280-byte database. These are tiny local timings, **not** production RPO/RTO evidence. The first manual PowerShell drill command failed due quoting; the corrected ignored Python drill passed. No existing application database was used or overwritten.

Scheduled invocation, PostgreSQL rotation, encryption, independent offsite transfer, key recovery and interruption of an actual timer remain unverified. Do not treat this local retention tool as a complete disaster-recovery policy. The earlier PostgreSQL restore drill remains the verified database recovery evidence.

## Interruption recovery

The default local runner marks active audits interrupted on process restart. Their stored reports and historical records remain available. In durable mode, queued audits persist and an external worker requeues expired running leases after a delay; the scheduler resumes monitoring from stored due times and notification state. Neither mode runs work while its required processes are stopped. Phase 6.5 force-killed a dedicated worker tree with a live fixture child; its expired lease was recovered and a replacement worker stored one report version. The isolated PostgreSQL restore above passed; production offsite and point-in-time recovery remain unverified.

## Phase 9 optional encrypted SQLite copy — local drill

`backend/brand_platform/backup_encrypted.py` supports an external, free [age](https://age-encryption.org/) command. Generate and retain an age private identity **outside the repository and backup host** under operator control. Use its public `age1...` recipient for the backup. The program creates a verified SQLite online copy in a protected temporary directory, encrypts it, checks the age header and publishes only a new `.age` destination. It never overwrites an existing file. Restore requires the private identity, decrypts into a temporary directory, verifies SQLite integrity and foreign keys, then writes a **new** destination file. It does not print age stderr or private key material. An interrupted operation cleans only its newly created temporary files. Protect the temporary disk: deletion is not a secure wipe on Windows.

```text
python -m brand_platform.backup_encrypted backup SOURCE_SQLITE3 NEW_BACKUP.age --recipient PUBLIC_AGE_RECIPIENT
python -m brand_platform.backup_encrypted restore BACKUP.age NEW_RESTORED.sqlite3 --identity-file PRIVATE_IDENTITY_FILE
```

If age is not on `PATH`, pass `--age-executable PATH_TO_AGE`. A synthetic local drill used official age v1.4.0 after checking its published SHA-256. Its 226,987-byte ciphertext restored a schema-11 record exactly; tampering, a different private identity and existing destinations were rejected. These checks used **synthetic data only** and no external upload. Two new failure-boundary tests and the five existing backup/rotation tests passed. Existing `backup_rotation` still produces verified **plaintext** local snapshots and requires a dedicated directory; it is not an encrypted retention scheduler. No Brand backup Task Scheduler entry was found. PostgreSQL encryption, scheduled execution, key recovery, offsite transfer, independent restore and production RPO/RTO remain unverified. Do not use a repository or frontend secret for the age private identity.

## Recovered Docker PostgreSQL encrypted drill — 2027-01-02

The running Phase 6.5 PostgreSQL container was used only to create two uniquely named **synthetic** databases, `phase9s_2988ad8b` and `phase9r_2988ad8b`. The application initialized schema 11 and one synthetic audit in the first. `pg_dump --format=custom --no-owner --no-acl` created a new ignored D-drive dump, `pg_restore --list` validated its archive, and age v1.4.0 encrypted it to a 35,036-byte file. Decryption matched the original dump SHA-256 byte for byte. `pg_restore --single-transaction --exit-on-error` populated the new destination; application reads confirmed schema 11 and the same audit ID. The original application database, other databases and volumes were untouched. This proves a small local encrypted round trip, not scheduled backup, retention, offsite recovery, independent key custody, point-in-time recovery or operational RPO/RTO. The synthetic age identity and artifacts remain only in ignored D-drive test storage; do not reuse that identity for real backups.

After the worker/scheduler image update, the existing `brand-ai-phase65-stack_pgdata` volume and all other named volumes remained present; the database stayed healthy and served a queued audit through worker restart. No Brand backup Task Scheduler task or Compose PostgreSQL backup rotation was found. Application audit retention is separate from backup retention. Configure a protected schedule, encrypted rotation, independent key custody and authorized offsite restore before claiming disaster recovery or production readiness; do not upload private data as part of the local demonstration.
