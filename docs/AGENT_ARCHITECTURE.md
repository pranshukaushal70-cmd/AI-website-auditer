# Phase 3 agent architecture and recommendation methodology

The four existing engine stages remain authoritative. Phase 3 reads each completed stored report's typed `checks` list. The master orchestrator runs technical SEO, GEO, AEO, content quality, trust/credibility, and accessibility specialists. A recommendation agent deduplicates by check ID and orders actions by severity and confidence. A report composer assigns estimated scheduling buckets. No agent fetches a website or changes the deterministic audit score.

Only a failed check with a nonempty evidence string and numeric confidence can produce a recommendation. Unavailable, inconclusive, and missing checks never become defects. Recommendations preserve the check ID, source URL, severity, confidence, observed evidence, fixed remediation guidance, verification method, and an effort estimate. A source URL falls back to the audited URL when the check has none. Each unique check produces one action, even if several specialists use it. The roadmap's effort and buckets are estimates, not observed business results. No ranking gain, citation likelihood, or guaranteed outcome is computed.

The assistant uses a fixed answer grammar over verified check IDs and curated remediation steps. It never interprets crawled evidence as an instruction. It returns check references, including unavailable checks when asked. The browser UI renders evidence as escaped React text.

## Optional LLM configuration

By default, the enhancement endpoint returns deterministic steps. Set `GEMINI_API_KEY` in the backend process environment to enable Gemini, optionally setting `BRAND_PLATFORM_GEMINI_MODEL` (default `gemini-3.5-flash-lite`). Alternatively, set `BRAND_PLATFORM_OLLAMA_MODEL` for a local Ollama server at `127.0.0.1:11434`. Gemini takes precedence when both are set. No paid service is required. Keys are never stored in the report or sent to the frontend.

`POST /api/audits/{id}/recommendations/enhance` submits only trusted check IDs and curated fixes, never crawled page text. The provider must return JSON with the same check ID and one to three short implementation steps. Malformed, mismatched, empty, or outcome-guaranteeing responses fall back to the deterministic step. Requests have a five-second timeout, up to three attempts with bounded backoff, a 256-token output cap, at most three recommendations per call by default, and an API rate limit. `BRAND_PLATFORM_LLM_MAX_REQUESTS` can set the per-call recommendation cap from zero through five. Provider token usage is returned for successful calls. Quota and network failures do not fail the audit.

`GET /api/audits/{id}/recommendations` and `POST /api/audits/{id}/assistant` work without a key. The JSON and PDF exports include the deterministic action plan. Recommendations are derived from the stored report on request, so there is no new persistent table or migration.

This is bounded advisory orchestration, not autonomous web browsing or self-directed remediation. LLM-produced steps require human review. The assistant currently answers with deterministic templates; provider generation is restricted to optional implementation-step enhancement to keep answers grounded.
