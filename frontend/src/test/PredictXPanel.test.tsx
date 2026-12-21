import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { PredictXPanel } from "../components/predictx/PredictXPanel";
import * as apiModule from "../lib/apiClient";
import type { MatchAnalyticsResponse } from "../types/api";

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({
    user: { id: "u1", name: "Priya", email: "priya@example.com", role: "fan", created_at: "" },
    isAuthenticated: true,
    isFan: true,
    isAdmin: false,
  }),
}));

const mockAnalytics: MatchAnalyticsResponse = {
  match_id: "demo",
  title: "Demo Match",
  status: "live",
  innings: 1,
  batting_team: "Mumbai Strikers",
  bowling_team: "Bengaluru Blaze",
  runs: 12,
  wickets: 0,
  legal_balls: 6,
  overs: "1.0",
  extras: { wides: 0, noballs: 0, byes: 0, legbyes: 0, total: 0 },
  crr: 12,
  rrr: null,
  target: null,
  result_text: null,
  recent_balls: ["2"],
  batting_card: [],
  bowling_card: [],
  fall_of_wickets: [],
  latest_seq: 6,
  total_deliveries_recorded: 6,
  matchpulse: {
    is_official_stat: false,
    disclaimer: "Unofficial index",
    innings: 1,
    current_momentum: 10,
    momentum_label: "Balanced",
    win_prob_batting: 55,
    win_prob_bowling: 45,
    series: [],
    turning_points: [],
    over_summary: [],
  },
};

describe("PredictXPanel", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(apiModule.api, "getLeaderboard").mockResolvedValue({
      match_id: "demo",
      scoring_rules: { exact: 10, adjacent: 3, miss: 0 },
      leaderboard: [
        {
          rank: 1,
          user_id: "u1",
          name: "Priya",
          total_points: 20,
          correct_predictions: 2,
          total_predictions: 2,
          accuracy: 100,
          current_streak: 2,
        },
      ],
    });
    vi.spyOn(apiModule.api, "getMyPredictions").mockResolvedValue({
      match_id: "demo",
      predictions: [],
    });
  });

  it("renders exactly 3 buckets, submits pick, and locks after submission", async () => {
    const submitSpy = vi.spyOn(apiModule.api, "submitPrediction").mockResolvedValue({
      id: "p1",
      match_id: "demo",
      user_id: "u1",
      innings: 1,
      over: 2,
      bucket: "11+",
      actual_runs: null,
      is_correct: null,
      points_awarded: 0,
      status: "pending",
      created_at: null,
      scored_at: null,
    });

    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <PredictXPanel matchId="demo" analytics={mockAnalytics} balls={[]} scoringVersion={0} />
      </MemoryRouter>,
    );

    const radios = screen.getAllByRole("radio");
    expect(radios).toHaveLength(3);
    expect(screen.getByRole("radio", { name: /0–5 Runs/i })).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: /6–10 Runs/i })).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: /11\+ Runs/i })).toBeInTheDocument();

    await user.click(screen.getByRole("radio", { name: /11\+ Runs/i }));
    await user.click(screen.getByRole("button", { name: /Lock Prediction/i }));

    await waitFor(() => {
      expect(submitSpy).toHaveBeenCalledWith("demo", { innings: 1, over: 2, bucket: "11+" });
    });
    expect(await screen.findByText(/Picked: 11\+/i)).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: /0–5 Runs/i })).toBeDisabled();
    expect(await screen.findByText("100%")).toBeInTheDocument();
  });
});
