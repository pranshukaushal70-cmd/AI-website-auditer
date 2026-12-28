import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, vi } from "vitest";
import { api, type Audit, type Timeline } from "./api";
import { Analytics } from "./pages/Analytics";
import { Competitors } from "./pages/Competitors";
import { Monitoring } from "./pages/Monitoring";
import { Notifications } from "./pages/Notifications";

afterEach(() => vi.restoreAllMocks());

test("competitor page runs only a registered site audit", async () => {
  vi.spyOn(api, "competitors").mockResolvedValue({ items: [{ id: "rival", owner_id: "u", url: "https://rival.example/", host: "rival.example", label: "Rival", created_at: "2026-01-01" }] });
  vi.spyOn(api, "listAudits").mockResolvedValue({ items: [], total: 0, limit: 100, offset: 0 });
  const run = vi.spyOn(api, "auditCompetitor").mockResolvedValue({} as Audit);
  render(<MemoryRouter><Competitors /></MemoryRouter>);
  await screen.findByText("Rival");
  await userEvent.click(screen.getByRole("button", { name: "Run comparable audit" }));
  await waitFor(() => expect(run).toHaveBeenCalledWith("rival"));
});

test("analytics shows an incompatible method break instead of a delta", async () => {
  vi.spyOn(api, "listAudits").mockResolvedValue({ items: [{ id: "a", host: "site.example", report_version: 1, status: "completed" } as Audit], total: 1, limit: 100, offset: 0 });
  vi.spyOn(api, "timeline").mockResolvedValue({ host: "site.example", from: null, to: null, count: 1, note: "Diagnostic only", points: [{
    audit_id: "a", at: "2026-01-01T00:00:00Z", status: "completed", readiness: 80, engine_version: "v2",
    scoring_model: "intelligence-v1", readiness_method: "v2", pages_checked: 2,
    categories: { geo: 80 }, coverage: { observed: 10, unavailable: 1, inconclusive: 0 },
    change: { new: 1, resolved: 0, recurring: 2, inconclusive: 0, readiness_delta: null },
    comparable_to_previous: false, caveats: ["Scoring changed"] }] } as Timeline);
  render(<MemoryRouter><Analytics /></MemoryRouter>);
  expect(await screen.findByText("Method/scope break")).toBeInTheDocument();
  expect(screen.getByText(/Scoring changed/)).toBeInTheDocument();
});

test("monitoring controls use stored watchlist state", async () => {
  vi.spyOn(api, "watchlist").mockResolvedValue({ items: [{ id: "watch", owner_id: "u", url: "https://site.example/", host: "site.example",
    frequency: "weekly", enabled: 1, next_due_at: "2026-01-08T00:00:00Z", last_audit_id: null, notified_audit_id: null,
    retry_count: 0, last_error: null, created_at: "2026-01-01" }] });
  vi.spyOn(api, "listAudits").mockResolvedValue({ items: [], total: 0, limit: 100, offset: 0 });
  const update = vi.spyOn(api, "updateWatch").mockResolvedValue({} as never);
  render(<MemoryRouter><Monitoring /></MemoryRouter>);
  await screen.findByText("site.example");
  await userEvent.click(screen.getByRole("button", { name: "Pause" }));
  await waitFor(() => expect(update).toHaveBeenCalledWith("watch", "weekly", false));
});

test("notification center marks the owner's alert read", async () => {
  vi.spyOn(api, "notifications").mockResolvedValue({ items: [{ id: "n", kind: "monitor_change", message: "One new issue", audit_id: null,
    created_at: "2026-01-01T00:00:00Z", read_at: null }] });
  const read = vi.spyOn(api, "readNotification").mockResolvedValue({ status: "read" });
  render(<MemoryRouter><Notifications /></MemoryRouter>);
  await screen.findByText("One new issue");
  await userEvent.click(screen.getByRole("button", { name: "Mark read" }));
  await waitFor(() => expect(read).toHaveBeenCalledWith("n"));
});
