# Phase 4 frontend architecture and design system

The frontend keeps the existing React, TypeScript, Vite and React Router stack and all established API contracts. Phase 4 adds no runtime dependency. `App.tsx` lazy-loads workspace routes; the landing hero lazy-loads the canvas visualization. The shared `premium.css` layer sits after the original functional styles and defines the visual identity without changing backend output.

## Visual system

Dark mode is the default: deep navy surfaces, violet depth, cyan actions and off-white text. A header control switches to a light palette and stores the choice in local storage. The system uses local UI fonts, reusable panels, badges, fields, buttons, score gauges and accessible status colors. Semantic text accompanies color in severity, status and score views. The sidebar becomes a horizontal workspace navigation strip on narrower screens.

The landing hero projects 90 fixed points on a rotating sphere with a bounded connection set in 2D canvas. It is a visual metaphor, never a depiction of measured crawl activity. Drawing is capped near 30 frames per second, device pixel ratio is capped at 1.5, and drawing pauses when the canvas is off screen. Reduced-motion preference renders one static frame; a CSS sphere remains when canvas is unavailable. The canvas is decorative and hidden from assistive technology. All product claims and score values elsewhere come from the backend.

## Dashboard and assistant

The overview loads stored audit summaries and the latest report's intelligence categories. A score of zero is distinct from an unassessed score. The audit detail renders the backend readiness index, coverage-aware GEO/AEO/SEO/content/trust/accessibility diagnostics, severity chart, sortable findings table, agent statuses, roadmap, assistant, history comparison links and JSON/PDF exports. Agent execution labels come from `agent_status`; no fake progress is shown. Recommendation cards retain check IDs, evidence, source, severity, confidence, effort estimates and verification steps.

The assistant keeps a conversation transcript for the current page session only; the backend does not support persistent conversational memory. Responses are labelled deterministic because the assistant endpoint is currently deterministic even when optional model step enhancement is configured. `SafeMarkdown` supports paragraphs, lists, emphasis, inline code and fenced code with small client-side syntax highlighting. It never inserts HTML into the DOM. Copy controls report success or clipboard failure. Evidence references link to check details.

## Accessibility and performance

The UI preserves a skip link, semantic headings, keyboard-operable controls, labels and live status regions. Tooltips open on keyboard focus as well as hover. Motion is disabled under `prefers-reduced-motion`; the canvas has a static frame. At mobile widths the sidebar, forms, cards and findings table reflow without requiring a wide viewport. Skeletons mark loading states, and unavailable evidence remains explicit.

No third-party font, image, chart or 3D library is loaded. The production build does not need an external CDN. Screenshots for desktop, tablet and mobile landing/dashboard layouts are in `docs/screenshots/`; browser results and build sizes are in `TEST_REPORT.md`. The offline fixture audit shown in screenshots represents real local fixture output, not a public website result.
