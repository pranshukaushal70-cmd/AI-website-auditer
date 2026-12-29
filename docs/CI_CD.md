# CI and release gates

`.github/workflows/ci.yml` runs pinned Python dependency installation, Ruff, backend pytest, engine regressions, marketplace verification, evaluation reproduction, frontend Vitest, TypeScript, and production build on GitHub-hosted runners. `.github/workflows/security.yml` scans checked-out source for secrets on pushes and pull requests; pull requests also run GitHub dependency review. Both workflows request read-only repository permissions and create no deployments or paid resources.

The `ci` and `security scans` hosted runs for commit `564d825a764e6c37c0370395239a998e156b84c5` both completed successfully on 2026-12-29. A source scan is not a full Git-history scan and cannot prove that a secret has never been committed. Dependency review checks changed dependencies in pull requests; it is not a complete vulnerability audit of all installed packages. Docker builds, PostgreSQL integration, and browser smoke tests are not yet CI jobs. Add them only after container and database integration can be run repeatably within the runner budget.

Checkpoint merges require the relevant local tests, Ruff, `git diff --check`, a changed-file credential review, a clean `.gitignore` check, a non-force push, and an exact remote SHA check. Public deployment is deliberately absent from CI.
