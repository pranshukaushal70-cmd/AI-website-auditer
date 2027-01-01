import { render, screen } from "@testing-library/react";
import { vi } from "vitest";
import userEvent from "@testing-library/user-event";
import { api } from "../api";
import { AgentPanel } from "./AgentPanel";

vi.mock("../api", () => ({ api: { recommendations: vi.fn(async () => ({
  model: "agents-v1", provider: "deterministic", agent_status: { technical_seo: "completed" },
  progress: { completed: 1, total: 1 }, evidence_note: "Only verified evidence.",
  recommendations: [], action_plan: { groups: { critical_fixes: [], quick_wins: [], short_term: [], long_term: [] },
    note: "Effort is estimated." },
  })), conversation: vi.fn(async () => ({ items: [] })), askAssistant: vi.fn(async () => ({ answer: "Review `technical.viewport_check` first.", citations: ["technical.viewport_check"], provider: "deterministic" })) } }));

test("shows agent completion and honest empty evidence state", async () => {
  render(<AgentPanel auditId="a" />);
  expect(await screen.findByText("1/1 agents complete")).toBeInTheDocument();
  expect(screen.getByText(/No verified failed checks/)).toBeInTheDocument();
  expect(screen.getByLabelText("Question")).toBeInTheDocument();
});

test("assistant keeps a cited deterministic conversation", async () => {
  render(<AgentPanel auditId="a" />);
  await screen.findByText("1/1 agents complete");
  await userEvent.click(screen.getByRole("button", { name: "Which issues should I fix first?" }));
  expect(await screen.findByText("ASTRA / DETERMINISTIC")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "technical.viewport_check" })).toHaveAttribute("href", "#check-technical.viewport_check");
});

test("assistant labels a validated Gemini suggestion by its actual provider", async () => {
  vi.mocked(api.askAssistant).mockResolvedValueOnce({ answer: "Add a viewport tag.", citations: ["technical.viewport_check"], provider: "gemini" });
  render(<AgentPanel auditId="a" />);
  await screen.findByText("1/1 agents complete");
  await userEvent.click(screen.getByRole("button", { name: "Which issues should I fix first?" }));
  expect(await screen.findByText("ASTRA / GEMINI")).toBeInTheDocument();
  expect(screen.getByText("Gemini-assisted · evidence-grounded")).toBeInTheDocument();
});
