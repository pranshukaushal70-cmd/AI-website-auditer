# Phase 8 dependency and image scan

All scans here used the local image bytes, with no registry deployment. Reports and cache are under ignored `backend/var/phase65/phase8-scans/` and `phase8-trivy-cache/`. Trivy 0.77.0 used its 2026-12-31 advisory database. Image counts are findings, not unique exploitable defects.

A separate local CycloneDX 1.7 SBOM for the rebuilt API image contained 129 components. It was generated without vulnerability enrichment, so the JSON CVE report remains the advisory evidence. The 246,466-byte SBOM stays in ignored project storage.

| Image | OS findings | Language/binary findings | Critical | High | Fix status |
| --- | ---: | ---: | ---: | ---: | --- |
| Phase 7 API before update | 255 Debian | 13 Python | 0 | 54 | Pillow lacked a published fix; 12 Python matches named fixes |
| Phase 8 API check build | 255 Debian | 4 Python | 0 | 55 | One Pillow and three setuptools matches; source runtime import of setuptools failed |
| Phase 7 frontend | 43 Alpine | 38 Caddy binary | 0 | 22 | 78 of 81 findings named fixes in the scanner |
| Phase 8 frontend check build | 43 Alpine | 38 Caddy binary | 0 | 22 | Base tag resolved to the same Caddy digest; no reduction |

The API image's OS result had zero `FixedVersion` values in this Trivy feed; the frontend's OS result had 43 and Caddy binary result had 35. A result with no fix version is not a waiver. The frontend application is static in the final Caddy image; its audited development dependencies are not shipped as Node packages in that image. The `npm` full and runtime audits both found zero after the lockfile update. `pip-audit` still found Pillow CVE-2026-137940; ReportLab brings Pillow in, and the application's code does not invoke ImageMath. Do not suppress either finding.

Additional local scans of the **rebuilt Phase 7 stack** used the same Trivy version and cached database. The API image reported 255 Debian plus four Python findings (zero critical, 55 high); the worker reported 259 Debian plus four Python (zero critical, 55 high). The existing `postgres:17-alpine` image reported 92 Alpine plus 67 Go-binary findings (**one critical**, 73 high). All 159 PostgreSQL matches named fix versions in this feed; upgrades require a controlled compatibility and restore test. The worker's four additional Debian findings compared with the API are image-content differences, not proof of worker-only exploitability. The raw JSON files `api-final.json`, `worker-final.json` and `postgres-final.json` are ignored D-drive artifacts. No finding was suppressed.

Next steps: inspect advisory provenance and fixed versions, test refreshed immutable base digests and PostgreSQL compatibility, check whether setuptools findings originate from build attestation rather than the final filesystem, and rescan the scheduler and actual frontend image before any release. Preserve the raw scan reports for local review; they are generated data and are not committed. **The image-security release gate is open.**

## Fresh recovered-Docker scans — 2027-01-02

Official Trivy 0.77.0 Windows binary was checksum-verified against its GitHub release asset and downloaded to ignored D-drive storage. A refreshed vulnerability database scanned the then-running local API, worker, scheduler, frontend and PostgreSQL image bytes; reports are `backend/var/phase65/phase9-trivy/{api,worker,scheduler,frontend,postgres}.json`.

| Image | Total | High | Critical | Reported fixed-version coverage |
| --- | ---: | ---: | ---: | --- |
| API | 259 | 55 | 0 | Debian OS 0/255; Python 3/4 |
| Worker, then running image | 272 | 54 | 0 | Debian OS 0/259; Python 12/13 |
| Scheduler | 268 | 54 | 0 | Debian OS 0/255; Python 12/13 |
| Frontend | 81 | 22 | 0 | Alpine OS 43/43; Caddy binary 35/38 |
| PostgreSQL | 159 | 73 | 1 | Alpine OS 92/92; `gosu` Go binary 67/67 |

The PostgreSQL critical is CVE-2025-68121 in Go TLS resumption inside `gosu`; this privilege-drop executable has no expected TLS use, but the scanner finding remains open. Pillow 13.0.0/CVE-2026-137940 remains an unfixed Python match and the app does not call the affected ImageMath operation. Debian 13.8 OS findings had no fixed version in this feed. A new worker image was built from current source after the scan, but approval review blocked its recreation and rescan. A proposed frontend Alpine update was reverted because it could not be built and tested. PostgreSQL was not upgraded without a controlled compatibility and rollback check. **The image-security release gate remains open.**

### Verified update after approval recovery

The worker and scheduler were deployed from current source and rescanned: worker **263** (55 high, zero critical), scheduler **259** (55 high, zero critical). Each now has four Python findings rather than 13; their Debian findings remain 259 and 255, with no fixed versions in this feed. The frontend runtime's `apk upgrade --no-cache` updated 11 Alpine packages and eliminated all **43** OS matches. Its final scan is **38** Caddy Go-binary findings (nine high, zero critical), with 35 naming fixed component versions not yet present in the current compatible base image. All three updated services passed health and integration tests. The API and PostgreSQL images were unchanged and retain **259** and **159** matches respectively, including PostgreSQL's one critical `gosu` finding. No scanner output was suppressed. A PostgreSQL image swap was deferred because existing application data and rollback require a separately validated compatible image and protected recovery point. The release gate remains open.
