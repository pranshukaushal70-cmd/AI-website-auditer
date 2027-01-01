# Architecture — verified source map

## Current Phase 8 operating modes

Lightweight loopback development uses FastAPI, the React build and SQLite. The full localhost Compose profile has Caddy, FastAPI, PostgreSQL 17, a bounded database-backed worker and a scheduler. Caddy and API communicate over a permission-restricted Unix socket on separate networks; the worker has a container egress firewall and still validates crawl destinations. Jobs use leases and idempotent recovery, so interrupted work can be attempted again. Browser rendering remains off because there is no credential-free browser namespace with verified subresource controls. The historical component table and flow below describe the original lightweight mode; `PHASE6_CONTINUATION.md`, `PHASE7_CONTINUATION.md` and `PHASE8_CONTINUATION.md` describe subsequent infrastructure.

No public ingress exists in this architecture. A future limited-resource prototype would need an explicit reduced feature mode; a sleeping API cannot provide continuous workers or scheduled monitoring.

## Components

| Layer | Implementation | Role |
|---|---|---|
| Frontend | React 18, TypeScript 5, Vite 5, React Router | Audit submission and results, progress, history, comparisons |
| API | FastAPI, Pydantic, Uvicorn | Validation, local-only HTTP boundary, job control, reads and exports |
| Runner | `backend/brand_platform/runner.py` | Bounded subprocess jobs, progress, cancellation, child environment |
| Audit engine | Four skills in `skills/` | Technical crawl, trust/freshness, engagement, report composition |
| Storage | SQLite in `backend/brand_platform/db.py` | Audits, findings, reports, retention log |
| Scoring/export | `readiness.py`, `prioritization.py`, `compare.py`, `pdf_report.py` | Explainable diagnostic scores, run comparison, PDF |
| Evaluation | `evaluation/` fixtures and harness | Offline detector labels and metrics |

## Request and data flow

```mermaid
flowchart LR
  UI[React UI] -->|JSON /api| API[FastAPI]
  API --> Guard[Exposure and URL guards]
  Guard --> Jobs[Job manager]
  Jobs -->|subprocess| Orch[Audit orchestrator]
  Orch --> Tech[Technical crawl]
  Tech --> Trust[Trust and freshness]
  Tech --> Engage[Engagement]
  Trust --> Compose[Report composer]
  Engage --> Compose
  Compose --> Jobs
  Jobs --> DB[(SQLite)]
  DB --> API
  API --> UI
```

The technical stage selects representative pages. Trust and engagement use that shared scope. The orchestrator applies per-stage and total time limits and produces a partial report when collection fails. The runner stores the result, normalizes findings, computes `priority-v1` and `readiness-v2`, and exposes JSON/PDF. Wikipedia/Wikidata corroboration is a per-audit opt-in in the platform. Rendering is off for the platform.

## Boundaries and scale

The service binds loopback and refuses remote clients and non-loopback Host headers. Local accounts, opaque revocable sessions and owner-scoped audit queries protect stored reports; this remains a single-node local architecture. URL admission checks scheme, host, port and public DNS answers; the engine repeats checks on each request/redirect and filters DNS at connect time. A page limit of six, response/time caps, host spacing, queue/concurrency limits, and subprocess isolation bound work. SQLite and the in-process queue are single-node components. Browser rendering and HTTP proxy use remain unsupported for secure server audits. Evidence and readiness scores are diagnostics rather than validated search-engine outcomes.

See `SECURITY.md`, `API_REFERENCE.md`, and the four `skills/*/SKILL.md` files for the detailed contracts.

## Phase 2 additive path

The report composer now records typed stage checks next to the legacy finding list. The backend computes `intelligence-v1` from those checks on read and export, so no SQLite schema migration is required and older reports remain readable with unassessed scores. React displays the six category diagnostics, evidence coverage, confidence, unavailable checks and expandable check explanations. The technical stage adds sampled link, exact duplicate, Open Graph and opt-in experimental `llms.txt` signals using its existing bounded/robots/URL-safe fetch path. See `PHASE2_SCORING.md` for scoring and evidence limits.
# Phase 3 addition

`backend/brand_platform/agents.py` reads stored typed checks without changing the four-stage deterministic engine. Six evidence specialists, a master orchestrator, a recommendation agent, and a report composer produce an on-demand action plan. `llm.py` optionally enhances curated remediation steps through Gemini or loopback Ollama with structured JSON validation and deterministic fallback. The assistant is a fixed evidence-referencing response path. The frontend `AgentPanel` displays the action plan and assistant. See `AGENT_ARCHITECTURE.md`.
# Phase 4 frontend

The visual layer is organized around route-level React code splitting, reusable report components and `premium.css` design tokens. The decorative projected sphere is isolated in `IntelligenceOrb.tsx`; `ScoreGauge.tsx` handles measured scores and unassessed values; `SafeMarkdown.tsx` renders assistant responses without HTML injection. See `FRONTEND_DESIGN.md`.
# Phase 5 architecture update (2026-12-28)

The local FastAPI service now places session authentication and CSRF checks before owner-scoped audit, report, comparison, export, recommendation, conversation, history, watchlist and notification operations. SQLite migrations 4–8 add users/sessions/nullable audit ownership, competitor registrations, monitoring state, notifications and persisted assistant conversations. The deterministic crawler and score engine remain the source of measured evidence. Competitor comparison and historical analytics read stored reports, preserve their provenance and suppress incompatible deltas. A single in-process scheduler revalidates URLs before bounded audit jobs; it runs only while the application is open. The React router lazy-loads the new competitor, analytics, monitoring and notification pages, preserving the Phase 4 visual system. See `PHASE5_SAAS.md` for detailed boundaries.
