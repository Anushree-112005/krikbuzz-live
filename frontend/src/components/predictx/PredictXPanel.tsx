import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { CheckCircle2, Flame, Lock, Target, Trophy } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { api, extractApiError } from "../../lib/apiClient";
import type {
  BallRecord,
  LeaderboardResponse,
  MatchAnalyticsResponse,
  MatchSummary,
  PredictionBucket,
  PredictionRecord,
} from "../../types/api";

interface PredictXPanelProps {
  matchId: string;
  match?: MatchSummary | null;
  analytics: MatchAnalyticsResponse | null;
  balls: BallRecord[];
  scoringVersion: number;
}

const BUCKETS: Array<{ value: PredictionBucket; label: string; hint: string }> = [
  { value: "0-5", label: "0–5 Runs", hint: "Tight over" },
  { value: "6-10", label: "6–10 Runs", hint: "Par over" },
  { value: "11+", label: "11+ Runs", hint: "Big over" },
];

export function PredictXPanel({
  matchId,
  match = null,
  analytics,
  balls,
  scoringVersion,
}: PredictXPanelProps) {
  const { isAuthenticated, isFan } = useAuth();
  const [selectedBucket, setSelectedBucket] = useState<PredictionBucket>("6-10");
  const [leaderboard, setLeaderboard] = useState<LeaderboardResponse | null>(null);
  const [myPredictions, setMyPredictions] = useState<PredictionRecord[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState<{ kind: "ok" | "error"; text: string } | null>(null);

  const currentInnings = analytics?.innings ?? match?.current_innings ?? 1;
  const oversLimit = match?.overs_limit ?? null;
  const nextOpenOver = useMemo(() => {
    const legalBalls = analytics?.legal_balls ?? 0;
    const currentZeroOver = Math.floor(legalBalls / 6);
    const currentOverStarted =
      legalBalls > currentZeroOver * 6 ||
      balls.some((b) => b.innings === currentInnings && b.over_number === currentZeroOver);
    const candidate = currentOverStarted ? currentZeroOver + 2 : currentZeroOver + 1;
    return oversLimit !== null ? Math.min(oversLimit, candidate) : candidate;
  }, [analytics?.legal_balls, balls, currentInnings, oversLimit]);

  const isTargetLocked = useMemo(() => {
    if (!analytics || analytics.status === "completed") return true;
    const targetZero = nextOpenOver - 1;
    return (
      analytics.legal_balls >= targetZero * 6 + 1 ||
      balls.some((b) => b.innings === currentInnings && b.over_number === targetZero)
    );
  }, [analytics, balls, currentInnings, nextOpenOver]);

  const existingForTarget = useMemo(
    () => myPredictions.find((p) => p.innings === currentInnings && p.over === nextOpenOver),
    [myPredictions, currentInnings, nextOpenOver],
  );

  useEffect(() => {
    let active = true;
    api
      .getLeaderboard(matchId)
      .then((res) => {
        if (active) setLeaderboard(res);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [matchId, scoringVersion]);

  useEffect(() => {
    let active = true;
    if (!isAuthenticated) {
      setMyPredictions([]);
      return;
    }
    api
      .getMyPredictions(matchId)
      .then((res) => {
        if (active) setMyPredictions(res.predictions);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [matchId, isAuthenticated, scoringVersion]);

  const handleSubmit = async () => {
    setFeedback(null);
    setSubmitting(true);
    try {
      const created = await api.submitPrediction(matchId, {
        innings: currentInnings,
        over: nextOpenOver,
        bucket: selectedBucket,
      });
      setMyPredictions((prev) => [...prev, created]);
      setFeedback({
        kind: "ok",
        text: `Locked in "${created.bucket}" for Innings ${created.innings}, Over ${created.over}.`,
      });
    } catch (error) {
      const info = extractApiError(error);
      setFeedback({ kind: "error", text: info.message });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <section className="card-predictx p-5 sm:p-6" aria-label="PredictX Arena">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl border border-lime-300/45 bg-lime-400/15 text-lime-300 shadow-md shadow-lime-400/20">
            <Target className="h-5 w-5" />
          </span>
          <div>
            <h2 className="text-lg font-extrabold leading-tight text-[#f8faf4]">PredictX Arena</h2>
            <p className="text-[11px] font-medium text-lime-100/75">
              Exact <strong className="text-lime-300">+10 pts</strong> • Adjacent{" "}
              <strong className="text-cyan-300">+3 pts</strong>
            </p>
          </div>
        </div>
      </div>

      {/* Prediction selector card */}
      <div className="mt-4 rounded-xl border border-white/12 bg-[#09162d]/80 p-4 shadow-inner shadow-black/30">
        <div className="flex items-center justify-between gap-2">
          <p className="text-xs font-extrabold uppercase tracking-wider text-[#f8faf4]">
            Innings {currentInnings} • Over {nextOpenOver}
          </p>
          {existingForTarget ? (
            <span className="inline-flex items-center gap-1 rounded-full border border-lime-300/50 bg-lime-400/20 px-2.5 py-0.5 text-[10px] font-extrabold uppercase text-lime-200">
              <CheckCircle2 className="h-3 w-3" />
              Picked: {existingForTarget.bucket}
            </span>
          ) : isTargetLocked ? (
            <span className="inline-flex items-center gap-1 rounded-full border border-amber-300/45 bg-amber-400/20 px-2.5 py-0.5 text-[10px] font-extrabold uppercase text-amber-200">
              <Lock className="h-3 w-3" />
              Locked
            </span>
          ) : (
            <span className="rounded-full border border-cyan-300/45 bg-cyan-400/15 px-2.5 py-0.5 text-[10px] font-extrabold uppercase text-cyan-200">
              Open
            </span>
          )}
        </div>

        <div className="mt-3.5 grid grid-cols-3 gap-2.5" role="radiogroup" aria-label="Runs bucket prediction">
          {BUCKETS.map((b) => {
            const active = (existingForTarget?.bucket ?? selectedBucket) === b.value;
            const disabled = Boolean(existingForTarget) || isTargetLocked || !isFan || submitting;
            return (
              <button
                key={b.value}
                type="button"
                role="radio"
                aria-checked={active}
                disabled={disabled}
                onClick={() => setSelectedBucket(b.value)}
                className={`rounded-xl border px-2 py-3 text-center transition-all ${
                  active
                    ? "border-lime-300 bg-gradient-to-b from-lime-400/25 to-emerald-500/15 text-lime-100 shadow-lg shadow-lime-400/15 ring-1 ring-lime-300/40"
                    : "border-slate-600/70 bg-slate-900/70 text-slate-200 hover:border-cyan-300/60 hover:bg-white/[0.06]"
                } disabled:cursor-not-allowed disabled:opacity-65`}
              >
                <span className="block font-mono text-sm font-extrabold">{b.label}</span>
                <span className="mt-0.5 block text-[10px] font-medium text-slate-300/80">
                  {b.hint}
                </span>
              </button>
            );
          })}
        </div>

        <div className="mt-3.5">
          {!isAuthenticated ? (
            <p className="text-xs text-slate-300">
              <Link to="/login" className="font-bold text-lime-300 hover:underline">
                Sign in as a fan
              </Link>{" "}
              to lock in next-over predictions and climb the leaderboard.
            </p>
          ) : !isFan ? (
            <p className="text-xs font-medium text-amber-200">
              Predictions are restricted to fan accounts.
            </p>
          ) : existingForTarget ? (
            <p className="text-xs text-emerald-100/80">
              Prediction locked for this over. Points calculate automatically when the over ends.
            </p>
          ) : (
            <button
              type="button"
              disabled={isTargetLocked || submitting}
              onClick={handleSubmit}
              className="w-full rounded-xl bg-gradient-to-r from-lime-300 via-lime-400 to-emerald-400 px-4 py-2.5 text-sm font-extrabold text-[#061322] shadow-lg shadow-lime-400/20 transition hover:brightness-110 disabled:cursor-not-allowed disabled:bg-slate-800 disabled:bg-none disabled:text-slate-500 disabled:shadow-none"
            >
              {submitting ? "Submitting…" : `Lock Prediction (${selectedBucket})`}
            </button>
          )}
        </div>

        {feedback && (
          <p
            role="alert"
            className={`mt-3 rounded-lg border px-3 py-2 text-xs font-medium ${
              feedback.kind === "ok"
                ? "border-lime-300/45 bg-lime-400/15 text-lime-100"
                : "border-rose-400/45 bg-rose-500/15 text-rose-100"
            }`}
          >
            {feedback.text}
          </p>
        )}
      </div>

      {/* Personal picks */}
      {myPredictions.length > 0 && (
        <div className="mt-4">
          <p className="text-[11px] font-bold uppercase tracking-wider text-slate-300">
            Your Picks
          </p>
          <div className="mt-2 flex flex-wrap gap-2">
            {myPredictions.slice(-5).reverse().map((p) => (
              <span
                key={p.id}
                className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 font-mono text-[11px] font-bold ${
                  p.status === "scored"
                    ? p.points_awarded >= 10
                      ? "border-lime-300/50 bg-lime-400/15 text-lime-200"
                      : p.points_awarded > 0
                        ? "border-cyan-300/45 bg-cyan-400/15 text-cyan-200"
                        : "border-slate-600 bg-slate-800/80 text-slate-300"
                    : "border-amber-300/40 bg-amber-400/15 text-amber-200"
                }`}
              >
                I{p.innings} O{p.over}: {p.bucket}
                {p.status === "scored" ? ` (+${p.points_awarded})` : " (Pending)"}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Podium Leaderboard */}
      <div className="mt-5 border-t border-white/10 pt-4">
        <div className="flex items-center gap-2">
          <Trophy className="h-4 w-4 text-amber-300" />
          <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#f8faf4]">
            Match Leaderboard
          </h3>
        </div>

        {!leaderboard || leaderboard.leaderboard.length === 0 ? (
          <p className="mt-2.5 text-xs text-slate-400">
            No scored predictions yet. Be the first fan on the board!
          </p>
        ) : (
          <div className="mt-3 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-white/10 text-[10px] uppercase tracking-wider text-slate-300">
                <tr>
                  <th className="py-1.5 pr-2">#</th>
                  <th className="py-1.5 pr-2">Fan</th>
                  <th className="py-1.5 px-2 text-right">Pts</th>
                  <th className="py-1.5 px-2 text-right">Acc</th>
                  <th className="py-1.5 pl-2 text-right">Streak</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/[0.07]">
                {leaderboard.leaderboard.slice(0, 8).map((row) => (
                  <tr
                    key={row.user_id}
                    className={
                      row.rank === 1
                        ? "bg-amber-400/10"
                        : row.rank === 2
                          ? "bg-slate-300/[0.06]"
                          : row.rank === 3
                            ? "bg-orange-400/[0.06]"
                            : ""
                    }
                  >
                    <td className="py-2 pr-2 font-mono font-extrabold text-amber-200">
                      {row.rank}
                    </td>
                    <td className="py-2 pr-2 font-bold text-[#f8faf4]">{row.name}</td>
                    <td className="py-2 px-2 text-right font-mono font-extrabold text-lime-300 tabular-nums">
                      {row.total_points}
                    </td>
                    <td className="py-2 px-2 text-right font-mono text-cyan-200 tabular-nums">
                      {row.accuracy.toFixed(0)}%
                    </td>
                    <td className="py-2 pl-2 text-right font-mono text-amber-300 tabular-nums">
                      {row.current_streak > 0 ? (
                        <span className="inline-flex items-center gap-0.5 font-bold">
                          <Flame className="h-3 w-3" />
                          {row.current_streak}
                        </span>
                      ) : (
                        "0"
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}
