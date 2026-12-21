import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AxiosError, AxiosHeaders } from "axios";
import { StadiumChatPanel } from "../components/social/StadiumChatPanel";
import * as apiModule from "../lib/apiClient";

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({
    user: { id: "u1", name: "Priya", email: "priya@example.com", role: "fan", created_at: "" },
    isAuthenticated: true,
    isFan: true,
    isAdmin: false,
  }),
}));

describe("StadiumChatPanel", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("shows moderation feedback on HTTP 422 and never displays rejected message in feed", async () => {
    const err422 = new AxiosError(
      "Unprocessable",
      "ERR_BAD_REQUEST",
      undefined,
      undefined,
      {
        status: 422,
        statusText: "Unprocessable",
        headers: new AxiosHeaders(),
        config: { headers: new AxiosHeaders() },
        data: { detail: "Message blocked by moderation policy (harassment)." },
      },
    );
    vi.spyOn(apiModule.api, "sendChatMessage").mockRejectedValue(err422);
    const onSent = vi.fn();

    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <StadiumChatPanel matchId="demo" messages={[]} onSentMessage={onSent} />
      </MemoryRouter>,
    );

    await user.type(screen.getByRole("textbox", { name: /Chat message/i }), "You are an idiot");
    await user.click(screen.getByRole("button", { name: /Send chat message/i }));

    expect(await screen.findByText(/Moderation blocked/i)).toBeInTheDocument();
    expect(onSent).not.toHaveBeenCalled();
  });

  it("activates cooldown on HTTP 429 rate limit", async () => {
    const err429 = new AxiosError(
      "Too Many Requests",
      "ERR_BAD_REQUEST",
      undefined,
      undefined,
      {
        status: 429,
        statusText: "Too Many Requests",
        headers: new AxiosHeaders({ "retry-after": "6" }),
        config: { headers: new AxiosHeaders() },
        data: { detail: "Rate limit exceeded" },
      },
    );
    vi.spyOn(apiModule.api, "sendChatMessage").mockRejectedValue(err429);

    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <StadiumChatPanel matchId="demo" messages={[]} onSentMessage={vi.fn()} />
      </MemoryRouter>,
    );

    await user.type(screen.getByRole("textbox", { name: /Chat message/i }), "Spam");
    await user.click(screen.getByRole("button", { name: /Send chat message/i }));

    await waitFor(() => {
      expect(screen.getByText(/Cooldown: 6s/i)).toBeInTheDocument();
      expect(screen.getByRole("textbox", { name: /Chat message/i })).toBeDisabled();
    });
  });
});
