import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { vi } from "vitest";
import { SafeMarkdown } from "./components/SafeMarkdown";
import { ScoreGauge } from "./components/ScoreGauge";
import { sortFindings } from "./components/FindingsExplorer";
import { Landing } from "./pages/Landing";
import type { Finding } from "./api";
import { App } from "./App";

vi.mock("./components/IntelligenceOrb", () => ({ IntelligenceOrb: () => <div>visual fallback</div> }));

function Destination() { const location = useLocation(); return <p>{location.search}</p>; }

test("landing validates a URL and hands it to the existing audit form", async () => {
  render(<MemoryRouter><Routes><Route path="/" element={<Landing />} /><Route path="/audits/new" element={<Destination />} /></Routes></MemoryRouter>);
  await userEvent.click(screen.getByRole("button", { name: /Analyze site/ }));
  expect(screen.getByRole("alert")).toHaveTextContent("Enter a website address");
  await userEvent.type(screen.getByLabelText("Website URL"), "example.com");
  await userEvent.click(screen.getByRole("button", { name: /Analyze site/ }));
  expect(await screen.findByText(/url=https%3A%2F%2Fexample.com%2F/)).toBeInTheDocument();
});

test("gauge distinguishes unavailable data from a zero score", () => {
  const { rerender } = render(<ScoreGauge value={null} label="GEO" />);
  expect(screen.getByRole("img", { name: "GEO: not assessed" })).toBeInTheDocument();
  rerender(<ScoreGauge value={0} label="GEO" />);
  expect(screen.getByRole("img", { name: "GEO: 0 of 100" })).toBeInTheDocument();
});

test("safe Markdown renders code without interpreting HTML", () => {
  const { container } = render(<SafeMarkdown text={'**Fix**\n```js\nconst x = 1;\n```\n<img src=x onerror=alert(1)>'} />);
  expect(screen.getByText("Fix").tagName).toBe("STRONG");
  expect(container.querySelector("pre")?.textContent).toContain("const x = 1;");
  expect(document.querySelector("img")).toBeNull();
  expect(screen.getByText(/<img src=x/)).toBeInTheDocument();
});

test("finding sorting uses real priority and confidence values", () => {
  const one = { id: 1, severity: "high", confidence: .6, priority: { rank: 2 } } as Finding;
  const two = { id: 2, severity: "medium", confidence: .9, priority: { rank: 1 } } as Finding;
  expect(sortFindings([one, two], "priority").map((f) => f.id)).toEqual([2, 1]);
  expect(sortFindings([one, two], "confidence").map((f) => f.id)).toEqual([2, 1]);
  expect(sortFindings([one, two], "severity").map((f) => f.id)).toEqual([1, 2]);
});

test("theme toggle switches to light mode with an accessible name", async () => {
  localStorage.setItem("brand-theme", "dark");
  render(<MemoryRouter initialEntries={["/missing"]}><App /></MemoryRouter>);
  await userEvent.click(screen.getByRole("button", { name: "Switch to light mode" }));
  expect(document.documentElement.dataset.theme).toBe("light");
  expect(screen.getByRole("button", { name: "Switch to dark mode" })).toBeInTheDocument();
  localStorage.setItem("brand-theme", "dark");
  document.documentElement.dataset.theme = "dark";
});
