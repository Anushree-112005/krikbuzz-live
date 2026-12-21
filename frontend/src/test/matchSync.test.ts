import { describe, expect, it } from "vitest";
import { applyCommentaryUpdate, mergeBalls, mergeChatMessages, nextSeqFromBalls } from "../lib/matchSync";
import type { BallRecord, ChatMessage } from "../types/api";

function makeBall(seq: number, commentary = "Fallback line", source = "fallback"): BallRecord {
  return {
    type: "ball",
    seq,
    matchId: "demo",
    innings: 1,
    over: 1,
    over_number: 0,
    ball_in_over: seq,
    over_label: `0.${seq}`,
    batter_id: "b1",
    batter_name: "Aarav Sharma",
    non_striker_id: "b2",
    non_striker_name: "Rohan Kulkarni",
    bowler_id: "w1",
    bowler_name: "Samarth Rao",
    runs_off_bat: 1,
    extra_type: "none",
    extra_runs: 0,
    total_runs: 1,
    is_legal: true,
    is_wicket: false,
    dismissal_type: null,
    dismissed_player_id: null,
    dismissed_player_name: null,
    commentary,
    commentary_source: source,
    momentum_delta: 0.5,
    momentum_score: seq,
    win_prob_batting: 50,
    created_at: "2026-12-21T16:00:00Z",
  };
}

describe("matchSync helpers", () => {
  it("merges balls in ascending sequence order without duplicates", () => {
    const merged = mergeBalls([makeBall(2), makeBall(1)], [makeBall(2), makeBall(3)]);
    expect(merged.map((b) => b.seq)).toEqual([1, 2, 3]);
    expect(nextSeqFromBalls(1, merged)).toBe(3);
  });

  it("applies commentary_update events to matching ball sequence", () => {
    const initial = [makeBall(1), makeBall(2)];
    const updated = applyCommentaryUpdate(initial, {
      type: "commentary_update",
      seq: 3,
      matchId: "demo",
      delivery_id: "d2",
      ball_seq: 2,
      commentary: "Crisp drive through extra cover!",
      commentary_source: "ai",
    });
    expect(updated[0].commentary_source).toBe("fallback");
    expect(updated[1].commentary_source).toBe("ai");
    expect(updated[1].commentary).toBe("Crisp drive through extra cover!");
  });

  it("deduplicates chat messages by id and sorts chronologically", () => {
    const m1: ChatMessage = {
      id: "m1",
      match_id: "demo",
      user_id: "u1",
      user_name: "Aanya",
      text: "Hello!",
      moderation_source: "rule_fallback",
      created_at: "2026-12-21T16:00:01Z",
      seq: 1,
    };
    const m2: ChatMessage = {
      ...m1,
      id: "m2",
      text: "Six!",
      created_at: "2026-12-21T16:00:02Z",
      seq: 2,
    };
    const merged = mergeChatMessages([m2], [m1, m2]);
    expect(merged.map((m) => m.id)).toEqual(["m1", "m2"]);
  });
});
