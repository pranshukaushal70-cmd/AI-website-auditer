import { render, screen } from "@testing-library/react";
import { IntelligencePanel } from "./IntelligencePanel";
import type { EngineReport, Intelligence } from "../api";

test("shows unassessed scores and unavailable evidence without inventing a pass", () => {
  const intelligence = {
    model: "intelligence-v1", overall: null,
    method: "Heuristic diagnostic only.",
    evidence_coverage: { observed: 0, unavailable: 1, inconclusive: 0, mean_confidence: null },
    categories: { geo: { score: null, assessed: false, checks_assessed: 0, checks_expected: 8,
      coverage: 0, unavailable: ["technical.crawler_block"], inconclusive: [], penalties: [] } },
  } satisfies Intelligence;
  const report = { checks: [{ id: "technical.crawler_block", category: "technical", check: "crawler_block",
    status: "unavailable", raw_status: "unavailable", severity: null, confidence: null,
    source_urls: [], recorded_at: "2026-01-01T00:00:00Z",
    provenance: { stage: "technical", method: "rule_based" }, evidence: "robots.txt could not be retrieved" }] } as unknown as EngineReport;
  render(<IntelligencePanel intelligence={intelligence} report={report} />);
  expect(screen.getAllByText("Not assessed").length).toBeGreaterThan(0);
  expect(screen.getByText(/technical.crawler_block — unavailable/)).toBeInTheDocument();
  expect(screen.getByText(/Unavailable: technical.crawler_block/)).toBeInTheDocument();
});
