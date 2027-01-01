# Phase 8 accessibility and resource review

On 2027-01-01, Playwright launched isolated headless Microsoft Edge against the localhost Phase 7 Docker frontend. Axe-core 4.14.1 scanned `/`, `/login` and `/register` at 1440×900, 768×1024 and 390×844. All nine pages returned HTTP 200 with zero page exceptions, zero reported axe violations and no horizontal overflow. Every scan marked `color-contrast` and `label-content-name-mismatch` incomplete; those rules were **not** verified. Nine full-page screenshots are under ignored `backend/var/phase65/phase8-screenshots/`, with the public desktop/mobile landing images copied to `docs/screenshots/`. The browser context emulated reduced motion; this run did not verify all animations, dialog focus, authenticated tablet/mobile routes or a screen reader. Automated results alone do not establish WCAG conformance.

One idle Docker sample measured the existing Phase 7 stack; it is not peak memory under concurrent audits:

| Service | Memory | CPU at sample |
| --- | ---: | ---: |
| API | 88.23 MiB | 0.29% |
| Worker | 30.07 MiB | 0.54% |
| Scheduler | 27.5 MiB | 0.00% |
| PostgreSQL | 60.38 MiB | 0.00% |
| Frontend | 25.51 MiB | 0.00% |

The separately tagged Phase 8 API image was 290 MB; the frontend image was 92.7 MB. Vite 6 produced 64 modules, with primary JavaScript at 207.70 kB (67.97 kB gzip) and CSS at 41.16 kB (9.85 kB gzip). The previous Phase 7 bounded readiness-latency measurements remain the only load samples. No connection-pool, worker-concurrency, crawler-budget or Docker memory limit was reduced without a measured bottleneck. A free prototype would need explicit feature/availability limits, particularly for workers and scheduled monitoring; the full local Docker mode retains those services.
