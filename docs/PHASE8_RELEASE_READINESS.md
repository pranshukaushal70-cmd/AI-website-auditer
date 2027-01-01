# Phase 8 release readiness — 2027-01-01

**Decision: not production-ready; no release-candidate tag and no public deployment.** This checklist refers to actual local checks. It does not transfer test-stack results to an unreviewed public perimeter.

| Gate | Evidence | State |
| --- | --- | --- |
| Canonical source and history | D-drive `main`; Checkpoints A–E pushed with verified remote SHAs; final F SHA is recorded in `PHASE8_CONTINUATION.md` after push | Verified locally |
| SQLite and PostgreSQL storage | Schema 11, real PostgreSQL 17 integration and 14-table SQLite transfer/restore drills from Phase 6.5; Phase 8 current Docker stack healthy | Verified for tested local cases |
| Durable processing | Phase 6.5 multi-worker claim/interruption recovery and Phase 7 scheduler flow; current one-page actual-stack job completed | Verified at-least-once recovery, not exactly-once |
| Crawler network policy | Container firewall blocked controlled private/metadata destinations; injected DNS-switch and redirect tests; bounded Rust/Debian public crawls checked robots | Verified for tested paths; independent perimeter review open |
| Browser rendering | No separate credential-free browser process/network and no passing subresource-fixture test | **Blocked: keep disabled** |
| Production ingress | Local internal-CA TLS, secure-cookie and host/origin checks passed; no public proxy/client-IP chain or edge abuse test | **Blocked for public exposure** |
| Dependency and images | Full/runtime npm audit zero; pip-audit one Pillow advisory; Trivy API/worker/frontend/PostgreSQL findings include one critical PostgreSQL binary advisory | **Blocked: triage and remediate images** |
| Backup recovery | Local SQLite checksummed rotation/restore and separate PostgreSQL restore drill passed | **Blocked: no encrypted scheduled offsite restore** |
| Optional live AI | No Gemini key or Ollama model; deterministic path and mocked provider controls passed | Optional enhancement unverified |
| Website evaluation | One-page Rust/Debian and earlier public audits, one confirmed false positive fixed and rerun; frozen v1 F1 .92/103 and selected v3 F1 1.00/12 | Verified within stated scope; independent real-site labels open |
| Accessibility | Nine fresh public desktop/tablet/mobile axe scans: zero reported violations; contrast/name checks incomplete | Human assistive-technology and authenticated workflow review open |
| Full regression | 559 backend/engine/evaluation passed, two Windows skips; 42 frontend passed; TypeScript, build, Ruff, marketplace, frozen evaluation passed | Verified locally; hosted CI status separately recorded |
| Resource capacity | Single idle Docker memory sample and bounded Phase 7 latency sample; no sustained load or production RPO/RTO claim | Capacity planning open |

## Local startup and rollback

For lightweight mode, build the frontend and start `python -m brand_platform --port 8001` from `backend` with the repository venv; use SQLite under the configured data directory. For the integration profile, provide a private ignored environment file with a dedicated PostgreSQL password and run `docker compose --project-name brand-ai-phase7-stack --env-file <private-file> -f compose.phase65.yml up -d --build --wait`. Publish only localhost bindings defined in that file. The Phase 6.5 project defaults to localhost ports 18001/18443; the Phase 7 isolated project uses 18002/18444. See `DOCKER.md` for full instructions and `TLS_SECRETS.md` for local certificate handling.

For rollback, retain the prior immutable application image and a separately verified database backup. Stop only the named project services, restore into a **new** database, verify counts/digests and schema, then point the prior compatible image at it. Do not overwrite an existing database, delete a data volume, force-push or run global Docker cleanup. No offsite or public rollback drill was completed.

## Next decision

Phase 9 should close browser isolation, image advisories, public ingress/client-IP integrity and encrypted scheduled offsite recovery before considering a deployment request. The free-host comparison in `PHASE8_DEPLOYMENT_PLAN.md` is research only; no researched no-card option provides this full stack's always-on guarantees. An explicitly reduced sleeping prototype would need visible feature limitations and new verification.
