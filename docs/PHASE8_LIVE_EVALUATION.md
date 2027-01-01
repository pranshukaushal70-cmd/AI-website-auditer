# Phase 8 bounded real-site evaluation

The Phase 7 firewalled Docker worker audited two additional public homepages on 2027-01-01. It honored robots checks and fetched at most one page per site. Each stage had a 20-second timeout and the full run a 70-second limit. Browser rendering and paid models were disabled. No uncontrolled crawl, competitor target, or external security probe was used.

| Site | Result | Robots | Pages | Checks | Findings | Actions | Runtime |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| `https://www.rust-lang.org/` | Complete, zero errors | Checked | 1 | 31 | 9 | 5 | 19.447 s |
| `https://www.debian.org/` | Complete, zero errors | Checked | 1 | 31 | 6 | 5 | 21.314 s |

Both reports retained the audited URL, stage and rule provenance, unavailable browser checks, findings and linked priority actions. All five priority actions in each report referenced a recorded finding. JSON reports were produced inside the worker; the Phase 7 authenticated stack separately verified JSON, CSV and PDF exports. This run did not repeat competitor comparison or export workflows.

The JSON evidence copies are kept in ignored D-drive project storage under `backend/var/phase65/phase8-scans/`. SHA-256: Rust `d2d4602bb90f0604012bb451451bc5d8233e9dc54fb7afe7003756d681b2b032`; Debian `ccd61684cbc736d344e5345376645af496fc54c2b7ba2633dffc202da7ae4d78`.

Manual spot review found a confirmed false positive in the **Rust report produced by the pre-fix worker image**: the page mentioned 2018, but the corroborated freshness check recorded recent 2026 activity and passed. The report composer incorrectly treated old year mentions alone as stale activity. The composer now requires a freshness warning as well; an offline regression test passed. The rebuilt, firewalled Phase 7 worker then reran the one-page Rust audit: 32.909 seconds, 31 checks, one page, robots checked, zero crawl errors, eight findings and **zero stale-activity findings**. The corrected report is in ignored D-drive test storage as `rust-fixed-audit.json` (SHA-256 `f896c166b4ca022e94572998e0d4ded34cca085fdb2852aabbd6432d5f9b505c`). H1, entity ambiguity, answerability and structured-data findings on both sites are heuristic diagnostics requiring independent editorial review. No independent real-site labels were assigned, so precision, recall and F1 are **not reported** for these sites. The frozen 103-label evaluation and selected 12-label fixture evaluation remain the separately measured baselines. Scores are not observed search ranking or AI citation probabilities.
