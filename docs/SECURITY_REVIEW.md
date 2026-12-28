# Security review — 2026-12-27

## Confirmed controls

Source inspection and the passing backend suite confirm local-only binding/Host checks, JSON body and size limits, Origin/Fetch Metadata checks, bounded jobs, child-process environment minimization, robots fail-closed behavior, same-site redirect checks, URL/DNS/private-IP validation and connect-time DNS filtering. Platform browser rendering is disabled. `.gitignore` excludes env files, private keys, databases, virtual environments, frontend dependencies and generated output. A targeted source search found references to test credentials and credential-handling code, but no apparent live secret; this was not a full secret-history scan.

The live API rejected a loopback audit URL with 422. The `example.com` attempt became partial when robots.txt was unreachable, and the JSON report labelled technical, trust and engagement evidence unavailable. No content findings were invented.

## Open risks

- At the time of this 2026-12-27 review the service had no authentication. Phase 5 adds local accounts and tenant checks; public/LAN/reverse-proxy deployment remains unsupported.
- CLI Playwright rendering can issue browser subrequests outside the urllib SSRF controls. Use `BRAND_AUDIT_DISABLE_RENDER=1` for untrusted targets; the platform already does this. A secure isolated render worker with network egress policy is needed before enabling server rendering.
- HTTP(S) proxy use changes the DNS trust boundary and is unsupported for audits. See `SECURITY.md`.
- Rate limits and queue state are in memory, and SQLite is single-node. These are capacity and abuse-control limits for local operation, not a multi-tenant security boundary.
- Dependency versions are pinned but old enough to require a current advisory review and controlled upgrade. No claim of vulnerability-free dependencies is made. The existing security documentation calls out Vite development-server advisories.
- An unhandled 500 response is documented as missing the normal request-ID/security-header wrapper. This should be fixed before external exposure; external exposure itself requires authentication first.

No new source-level vulnerability was confirmed in this review, so no security code change was made. Tests and inspection do not prove the absence of vulnerabilities. The D: source was read-only in this sandbox, and no deployment configuration was changed.

## Phase 2 delta

The new sampled link, duplicate and metadata checks use pages already fetched by the bounded technical stage. Optional `llms.txt` discovery uses that stage's guarded fetcher, same-host redirect rule and robots gate, and remains off in the platform unless the operator sets `BRAND_PLATFORM_EXPERIMENTAL_LLMS_TXT=1`. A missing file is inconclusive, not a defect. No LLM or paid API dependency was added. The new intelligence endpoint reads persisted reports and makes no network requests. Scores continue to require real evidence and do not override SSRF or local-only controls. Public deployment remains unsupported without authentication, tenant isolation and safe browser-rendering egress.
# Phase 2.5 security review — 2026-12-27

The consolidated changes were scanned for credential assignment patterns; no apparent live secret was found. `.gitignore` excludes environments, dependency folders, caches, runtime databases, local report output, and generated frontend assets. The existing URL/DNS/private-address protections, same-site redirects, robots fail-closed behavior, bounded execution, and local API Origin/Fetch Metadata checks remain covered by the passing regression suite. `git diff --check` passed. A full secret-history scan and a live public-site security assessment were not performed.
# Phase 3 security review

The advisory agents read bounded stored checks and cannot execute crawled instructions. Optional LLM prompts include only trusted check IDs and fixed remediation text. Provider endpoints are fixed to Google or loopback Ollama; the Gemini key comes from process environment and is sent only as a request header. Model JSON is schema validated, bounded, and checked against the requested ID. Provider failures fall back to deterministic output. Assistant and enhancement endpoints validate input and use a per-client sliding-window rate limit. Existing SSRF and URL restrictions remain in the crawl engine. No new database migration or secret file was introduced.
# Phase 4 frontend review

The frontend adds no third-party runtime dependency or external asset origin. The canvas visualization is decorative and does not represent measured activity. Assistant Markdown is rendered as escaped React text and never uses `dangerouslySetInnerHTML`. Report links continue to use the existing `safeHref` guard. The landing URL is prechecked for user feedback and still passes through the backend's authoritative URL and SSRF validation. The local-only exposure guard, API contracts and crawl controls remain unchanged. Generated assets and local fixture data remain excluded by `.gitignore`. A changed-file scan found no apparent live credential, and `git diff --check` passed after whitespace cleanup.

## Phase 5 authentication foundation — 2026-12-28

Accounts use salted scrypt password hashes and opaque session cookies, with only token hashes in SQLite. Seven-day expiry, logout, password-change revocation, CSRF headers, SameSite cookies and login/registration rate limits are implemented. Audit creation, listing, detail, findings, reports, exports, recommendations, assistant and comparison enforce owner checks at the API. Cross-user IDs return 404. Legacy audits remain unclaimed until an operator assigns them through the preview-first CLI; there is no first-user auto-claim. The browser route guard is additional UI protection. This remains a loopback-only single-node design: in-memory abuse limits, no password-recovery infrastructure, no TLS termination, and no independent penetration test. See `AUTHENTICATION.md`.
