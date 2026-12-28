# Authentication and tenant ownership

Phase 5 adds local accounts without an external identity provider. Passwords are salted and hashed with the memory-hard scrypt KDF (`N=16384, r=8, p=1`). Session cookies contain random opaque tokens; only SHA-256 token hashes are stored in SQLite. Cookies are HttpOnly, SameSite=Strict, scoped to `/`, expire after seven days, and use Secure when served over HTTPS. Logout and password change revoke sessions in the database. State-changing authenticated endpoints require the session's `X-CSRF-Token`, and the existing Origin/Fetch Metadata guard remains active. Login and registration have in-memory per-address limits; login also has a per-account limit. These controls assume the existing single local server process, not a distributed deployment.

All audit access is checked on the server. New audits store `owner_id`; history queries filter by it, and direct audit IDs return 404 to other users. Findings, reports, recommendations, assistant answers, comparison, cancellation and exports all pass through that check. The browser route guard improves usability but is not the authorization boundary.

Migration 4 adds users, sessions and audit ownership without rewriting or deleting existing reports or findings. Historical audits have `owner_id = NULL` and are intentionally invisible to signed-in users until an operator assigns them. After registering the intended owner, preview and then apply the claim from the `backend` directory:

```powershell
..\.venv\Scripts\python -m brand_platform.claim_legacy --email owner@example.com
..\.venv\Scripts\python -m brand_platform.claim_legacy --email owner@example.com --apply
```

The command assigns **all** unclaimed legacy audits to that registered account in one transaction. Review the database and intended owner before applying. There is no automatic first-user claim, because registration alone must not grant access to earlier local data.

No password-recovery email infrastructure is configured. Users can change passwords while signed in; an operator must handle a forgotten password through an independently secured administrative process. The app remains loopback-only. Public deployment needs TLS termination, hardened account recovery, distributed rate limiting, PostgreSQL migration, and a production security review.
