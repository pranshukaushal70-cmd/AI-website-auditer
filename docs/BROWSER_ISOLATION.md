# Browser rendering release gate

Platform audits currently set `BRAND_AUDIT_DISABLE_RENDER=1` for every engine subprocess. This remains required. The engine's optional Playwright paths open page URLs in Chromium and do not enforce a complete policy on every subresource. A browser launched in the audit worker would share its network namespace, which has one deliberate private-network exception for PostgreSQL port 5432. Browser JavaScript must not be given that exception or the worker's database credentials/data volume.

## Required design before enablement

Run Chromium in a separate nonroot container with no database URL, application data volume, session cookies, cloud credentials or private-network attachment. Give it a dedicated outbound namespace policy that blocks IPv4 private, loopback, shared, link-local, metadata and reserved ranges, and blocks IPv6 until a reviewed IPv6 policy exists. Permit only public HTTP(S) ports and Docker DNS. Validate each top-level and subresource request and redirect against the same public-URL rule; refuse `file:`, `data:` navigation, custom protocols and unsafe downloads. Route all network requests, including workers/service workers and WebSockets, through a policy-enforced path, and prove that browser DNS changes cannot bypass the namespace firewall. Enforce per-page bytes, total bytes, page count, wall time, CPU and memory limits. Return only bounded text/geometry evidence to the worker over a narrow authenticated local channel, with no raw execution authority.

## Current evidence and blocker

The worker firewall was live-tested against a controlled internal HTTP container, loopback, metadata, shared and private IPv4, and local/private IPv6 targets. It has an exact PostgreSQL exception, so it is **not** sufficient for a browser. An injected DNS switch test protected three urllib crawler fetchers; it did not exercise Chromium's independent resolver. The existing disabled-render tests cover the platform flag and deterministic raw-HTML fallback. Malicious browser subresources have not passed an isolated-container integration test. Rendering remains disabled, and public exposure remains closed.

## Phase 8 review — 2027-01-01

Source review reconfirmed that the optional Playwright paths in the technical and engagement CLI scripts open pages in their own Chromium process without a complete destination policy for subresources. The running Docker worker has a PostgreSQL port exception and database credentials, so it cannot be used as a browser isolation boundary. No dedicated, credential-free browser container or malicious-subresource integration test was completed in this checkpoint. Platform subprocesses continue to force `BRAND_AUDIT_DISABLE_RENDER=1`; the release gate stays closed. A future service must provide a separate namespace and outbound policy with no database exception, a narrow authenticated request/response interface, request interception plus network-layer enforcement, and bounded memory, CPU, bytes and time before enablement.

## Phase 9 continuation

A controlled page advertised a private-path script and a cloud-metadata image. A platform audit with a parent-process `BRAND_AUDIT_DISABLE_RENDER=0` still forced its child value to `1`, fetched neither subresource and marked the render check unavailable. Focused exposure/DNS/browser-boundary tests passed. This verifies the **disabled** platform path only. The optional CLI Playwright code still lacks complete subresource and DNS-rebinding containment, and the worker's PostgreSQL exception makes its namespace unsuitable for browser execution. Docker was unavailable for a new malicious-browser network test; do not enable rendering in any release profile.
