import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { AdminConsolePage } from "../pages/AdminConsolePage";
import { Navbar } from "../components/layout/Navbar";
import * as apiModule from "../lib/apiClient";

const authState = {
  user: { id: "u1", name: "Fan User", email: "fan@example.com", role: "fan" as "fan" | "admin", created_at: "" },
  token: "tok",
  isLoading: false,
  isAuthenticated: true,
  isAdmin: false,
  isFan: true,
  login: vi.fn(),
  signup: vi.fn(),
  logout: vi.fn(),
};

vi.mock("../context/AuthContext", () => ({
  useAuth: () => authState,
}));

describe("Role-based navigation & AdminConsolePage", () => {
  it("hides admin link and blocks simulation console for fan users", () => {
    vi.spyOn(apiModule.api, "listMatches").mockResolvedValue({ matches: [] });
    authState.isAdmin = false;
    authState.isFan = true;
    authState.user.role = "fan";

    render(
      <MemoryRouter initialEntries={["/admin"]}>
        <AdminConsolePage />
      </MemoryRouter>,
    );

    expect(screen.queryByRole("link", { name: /Admin Console/i })).not.toBeInTheDocument();
    expect(screen.getByText(/Admin Access Required/i)).toBeInTheDocument();
  });

  it("shows admin console link and controls for admin users", async () => {
    vi.spyOn(apiModule.api, "listMatches").mockResolvedValue({ matches: [] });
    authState.isAdmin = true;
    authState.isFan = false;
    authState.user.role = "admin";

    render(
      <MemoryRouter>
        <Navbar />
        <AdminConsolePage />
      </MemoryRouter>,
    );

    expect(screen.getAllByText(/Admin Console/i).length).toBeGreaterThanOrEqual(1);
    expect(await screen.findByRole("button", { name: /Simulate 1 Ball/i })).toBeInTheDocument();
  });
});
