import { render, screen } from "@testing-library/react";
import { vi } from "vitest";
import { AgentPanel } from "./AgentPanel";

vi.mock("../api", () => ({ api: { recommendations: vi.fn(async () => ({
  model: "agents-v1", provider: "deterministic", agent_status: { technical_seo: "completed" },
  progress: { completed: 1, total: 1 }, evidence_note: "Only verified evidence.",
  recommendations: [], action_plan: { groups: { critical_fixes: [], quick_wins: [], short_term: [], long_term: [] },
    note: "Effort is estimated." },
})) } }));

test("shows agent completion and honest empty evidence state", async () => {
  render(<AgentPanel auditId="a" />);
  expect(await screen.findByText("1/1 agents complete")).toBeInTheDocument();
  expect(screen.getByText(/No verified failed checks/)).toBeInTheDocument();
  expect(screen.getByLabelText("Question")).toBeInTheDocument();
});
