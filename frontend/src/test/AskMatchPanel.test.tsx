import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AskMatchPanel } from "../components/ai/AskMatchPanel";
import * as apiModule from "../lib/apiClient";

describe("AskMatchPanel", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("sends suggested question, displays honest fallback badge and grounded facts", async () => {
    const askSpy = vi.spyOn(apiModule.api, "askMatch").mockResolvedValue({
      answer: "The current run rate (CRR) is 12.00.",
      grounded_facts: { runs: 12, wickets: 0, overs: "1.0", crr: 12, status: "live", total_deliveries_recorded: 6 },
      provider: "fallback",
      used_fallback: true,
    });

    const user = userEvent.setup();
    render(<AskMatchPanel matchId="demo" />);

    await user.click(screen.getByRole("button", { name: /What is the current run rate\?/i }));

    await waitFor(() => {
      expect(askSpy).toHaveBeenCalledWith("demo", "What is the current run rate?");
    });
    expect(await screen.findByText(/12\.00/i)).toBeInTheDocument();
    expect(screen.getByText(/Fallback \(Grounded\)/i)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /View grounded facts/i }));
    expect(screen.getByText(/total_deliveries_recorded/i)).toBeInTheDocument();
  });
});
