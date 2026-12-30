# Phase 7 bounded website and evaluation results

On 2026-12-30 the isolated, firewalled Docker worker ran the deterministic audit engine with one page maximum, 20 seconds per stage and 70 seconds overall. No browser rendering or paid model was used. Public sites were accessed only through their normal website and robots endpoints.

| Site | Result | Robots | Pages fetched | Runtime | Evidence |
| --- | --- | --- | ---: | ---: | --- |
| `https://www.python.org/` | Complete, no execution errors | Checked | 1 | 16.586 s | 31 checks across technical/trust/engagement, 8 findings, 5 actions |
| `https://www.w3.org/` | Partial; page returned HTTP 403 | Checked | 0 | 11.415 s | Failed page recorded; technical/trust/engagement marked unavailable |

The Python.org report had an audited URL, stage provenance and check ID for all 31 checks, and evidence plus affected pages for all eight findings. Statuses were 20 passed, 4 unavailable, 4 failed and 3 inconclusive. Browser render status was unavailable. The displayed heuristic readiness score of 90.4 is not a measured search ranking or AI citation probability. A manual spot review identified sitemap declaration, schema completeness, FAQ markup, entity confidence and multiple H1 findings; whether the FAQ and H1 patterns are user-facing defects needs independent human review. W3C's partial report score must not be used for comparative evaluation. A host-process W3C attempt failed at robots retrieval with Windows socket access denied; the Docker worker reached robots but got HTTP 403 on the page. Existing Phase 6.5 one-page example.com and IANA checks are separate inherited evidence.

An additive `evaluation/fixtures/v3` dataset contains four original, independently prelabelled HTML/header cases covering viewport, noindex and H1 criteria (12 labels). The evaluator produced micro precision 1.00, recall 1.00 and F1 1.00, with zero errors and abstentions; `--check` reproduced the result. Labels were assigned by one AI-assisted annotator from the markup before execution, without independent human adjudication. The small selected fixture set cannot establish broad real-world detector accuracy. Frozen v1/v2 data and results remain unchanged.

No Gemini key or Ollama model was configured in the Phase 7 process. Provider parsing, timeout, error and fallback coverage is from controlled tests only. A real recommendation response and its evidence grounding remain unverified.
