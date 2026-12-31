# Phase 8 continuation

## Baseline — 2027-01-01

Canonical D-drive `main` started clean at `76dd6517e5d156bbc611e8045ce2899faaa0da72`; `origin/main` matched. Docker 29.8.2 and Compose v5.5.1 were available. The two five-service Brand AI stacks and the dedicated Phase 6.5 PostgreSQL test container were healthy. The second five-service stack is redundant test infrastructure, but its database, containers and volumes were preserved. C: had 5.23 GiB free and D: 59.08 GiB free. Docker reported four CPUs and 4,041,793,536 bytes of RAM. Python was 3.12.3 and Node was 24.21.0. The Phase 7 release checklist remains the gate authority until updated here. No public deployment was authorized.

## Checkpoint A — dependency and image security

The published Pillow advisory GHSA-rr9w-vmjp-9cg9 affects 13.0.0 and older and named no fixed release at this check. `pip-audit -r backend/requirements.txt` found that one advisory. Pillow is transitive through ReportLab; project source has no ImageMath call. This limits known exposure but does not close the advisory.

The previous eight npm findings were in development packages. Exact, mutually compatible upgrades to Vite 6.4.6, Vitest 5.1.2 and jsdom 31.3.0 preserved the existing React plugin. `npm audit` and `npm audit --omit=dev` both reported zero findings. Vitest passed 42 tests. TypeScript and a 64-module production Vite build passed locally; `npm ci` and the production build also passed in a separately tagged Docker frontend build. Vitest 5 required importing `defineConfig` from `vitest/config` in the shared config file.

Docker Scout required a Docker ID login, so no Scout finding was claimed. Free Trivy 0.77.0 scanned local images using a cache and reports under ignored `backend/var/phase65/`. The prior API image showed 255 Debian findings (54 high) and 13 Python package findings. The prior frontend image showed 43 Alpine findings (13 high) and 38 Caddy Go-binary findings (9 high). A separately tagged rebuilt API image with pip 26.3.1 in its build venv and unused system pip/setuptools removed passed core runtime imports with networking disabled. Its Trivy report still listed 255 Debian findings (54 high) and four Python findings: one unfixed Pillow advisory and three setuptools advisories. A runtime import of setuptools failed, so the setuptools matches may reflect image-layer or SBOM metadata; they remain visible in the scanner report and require investigation. The rebuilt frontend image still showed the same 43 Alpine and 38 Caddy Go-binary findings even with `--pull`, so base-image remediation is open. Trivy's zero reported fix versions for the Debian findings does not establish that they are harmless. These are point-in-time scanner counts, may contain duplicates or disputed severities, and do not prove exploitability.

The rebuilt images were separately tagged `brand-ai-phase8-*:check`. Running stacks and their data volumes were not replaced. Checkpoint A commit, push, remote SHA and hosted CI status are to be recorded after verification. No release-candidate tag is justified while image and ingress gates remain open.

## Remaining Phase 8 work

Browser rendering remains disabled until a credential-free browser namespace and network/subresource controls pass malicious-fixture integration. Public ingress, client-aware abuse limits, encrypted scheduled/offsite backups, independent accessibility and security reviews, and live Gemini verification remain open. Continue with bounded local checks and preserve all existing databases and unrelated Docker resources.
