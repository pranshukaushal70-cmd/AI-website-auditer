# Deployment preparation — no deployment performed


For the current provider comparison, credential-free template, gated reduced profile and full-service target, use [Phase 10 deployment preparation](PHASE10_DEPLOYMENT_PREPARATION.md). The following material records earlier release requirements and is not an executable public deployment recipe.

## Required before public service

Place the built React assets and FastAPI API behind an HTTPS reverse proxy that terminates TLS, enforces a fixed host allowlist, caps request sizes, and forwards only trusted proxy metadata. Run migrations before accepting traffic and require readiness checks for API, database, worker, and scheduler. Configure the PostgreSQL URL, `BRAND_PLATFORM_JOB_MODE=durable`, worker concurrency and job limits, session cookie security, and CORS origins from a protected environment. Run the separate worker and scheduler described in `BACKGROUND_WORKERS.md`. Give crawler workers a separate account and constrained outbound network; keep browser rendering off until subresource isolation has been verified. Back up PostgreSQL to protected offsite storage and rehearse restore to an empty database. Rollback requires stopping writes, selecting the preserved prior database, and reverting the application image after schema compatibility review.

These are deployment requirements, not a claim that the current code meets them. Set `BRAND_PLATFORM_ENV=production` to reject SQLite, local jobs, disabled authentication, local fixture targets and non-web crawl ports; it also forces secure session cookies and disables self-registration. Provision known accounts on an operator console with `python -m brand_platform.users_cli create EMAIL DISPLAY_NAME`; the password is prompted and never passed as a shell argument. No email-based recovery exists. The launcher and exposure guard still enforce loopback access. Do not remove that gate until worker durability, account verification, crawler egress, HTTPS proxy handling, and public security tests are complete.

## Free prototype options checked 2026-12-29

- [Render's free web service and datastore documentation](https://render.com/docs/free) describes a free prototype path, while explicitly warning against production use. Its free web service spins down when idle and has an ephemeral filesystem; its free PostgreSQL database expires after 30 days and has no managed backup. [Render's first-deploy guide](https://render.com/docs/your-first-deploy) says the tutorial needs no payment. It cannot provide reliable continuous monitoring with the present in-process scheduler.
- [Cloudflare Pages free limits](https://developers.cloudflare.com/pages/platform/limits/) can support the static React frontend, but Pages is not a host for the Python crawler and worker services in this architecture.
- [Fly.io's sign-up guidance](https://docs.fly.io/getting-started/sign-up-sign-in) says a new account can start with a small welcome credit without a card; its ongoing monthly free allowance requires a card. It is not a no-card reliable production option.

No account, resource, deployment, payment method, or automatic deployment workflow was created.
