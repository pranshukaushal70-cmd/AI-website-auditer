# Browser rendering release gate

Platform audits currently set `BRAND_AUDIT_DISABLE_RENDER=1` for every engine subprocess. This remains required. The engine's optional Playwright paths open page URLs in Chromium and do not enforce a complete policy on every subresource. A browser launched in the audit worker would share its network namespace, which has one deliberate private-network exception for PostgreSQL port 5432. Browser JavaScript must not be given that exception or the worker's database credentials/data volume.

## Required design before enablement

Run Chromium in a separate nonroot container with no database URL, application data volume, session cookies, cloud credentials or private-network attachment. Give it a dedicated outbound namespace policy that blocks IPv4 private, loopback, shared, link-local, metadata and reserved ranges, and blocks IPv6 until a reviewed IPv6 policy exists. Permit only public HTTP(S) ports and Docker DNS. Validate each top-level and subresource request and redirect against the same public-URL rule; refuse `file:`, `data:` navigation, custom protocols and unsafe downloads. Route all network requests, including workers/service workers and WebSockets, through a policy-enforced path, and prove that browser DNS changes cannot bypass the namespace firewall. Enforce per-page bytes, total bytes, page count, wall time, CPU and memory limits. Return only bounded text/geometry evidence to the worker over a narrow authenticated local channel, with no raw execution authority.

## Current evidence and blocker

The worker firewall was live-tested against a controlled internal HTTP container, loopback, metadata, shared and private IPv4, and local/private IPv6 targets. It has an exact PostgreSQL exception, so it is **not** sufficient for a browser. An injected DNS switch test protected three urllib crawler fetchers; it did not exercise Chromium's independent resolver. The existing disabled-render tests cover the platform flag and deterministic raw-HTML fallback. Malicious browser subresources have not passed an isolated-container integration test. Rendering remains disabled, and public exposure remains closed.
