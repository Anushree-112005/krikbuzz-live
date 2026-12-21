import { motion } from "framer-motion";
import { Flame, MapPin, Trophy, Zap } from "lucide-react";
import { badgeStyleClasses, momentumToneClass } from "../../lib/format";
import type { MatchAnalyticsResponse, MatchSummary } from "../../types/api";

interface ScoreHeroProps {
  match: MatchSummary | null;
  analytics: MatchAnalyticsResponse | null;
}

const STATUS_STYLES: Record<string, string> = {
  live: "bg-lime-400/20 text-lime-200 border-lime-300/60 shadow-sm shadow-lime-400/25",
  innings_break: "bg-amber-400/20 text-amber-200 border-amber-300/55",
  completed: "bg-cyan-400/20 text-cyan-100 border-cyan-300/55",
  scheduled: "bg-slate-700/60 text-slate-200 border-slate-500/60",
};

function shortCode(teamName: string, match: MatchSummary | null): string {
  if (match) {
    if (teamName === match.team_a_name) return match.team_a_short;
    if (teamName === match.team_b_name) return match.team_b_short;
  }
  return teamName
    .split(/\s+/)
    .map((w) => w[0] ?? "")
    .join("")
    .slice(0, 3)
    .toUpperCase();
}

export function ScoreHero({ match, analytics }: ScoreHeroProps) {
  if (!analytics && !match) {
    return (
      <section className="stadium-hero p-6 sm:p-8" aria-label="Loading scoreboard">
        <div className="animate-pulse space-y-4">
          <div className="h-4 w-52 rounded bg-emerald-900/60" />
          <div className="h-16 w-72 rounded bg-emerald-900/50" />
          <div className="h-4 w-80 rounded bg-slate-700/50" />
        </div>
      </section>
    );
  }

  const battingTeam = analytics?.batting_team ?? match?.score?.batting_team ?? match?.team_a_name ?? "—";
  const bowlingTeam = analytics?.bowling_team ?? match?.score?.bowling_team ?? match?.team_b_name ?? "—";
  const batCode = shortCode(battingTeam, match);
  const bowlCode = shortCode(bowlingTeam, match);
  const runs = analytics?.runs ?? match?.score?.runs ?? 0;
  const wickets = analytics?.wickets ?? match?.score?.wickets ?? 0;
  const overs = analytics?.overs ?? match?.score?.overs ?? "0.0";
  const crr = analytics?.crr ?? match?.score?.crr ?? 0;
  const rrr = analytics?.rrr ?? match?.score?.rrr ?? null;
  const target = analytics?.target ?? match?.target ?? null;
  const status = analytics?.status ?? match?.status ?? "scheduled";
  const innings = analytics?.innings ?? match?.current_innings ?? 1;
  const resultText = analytics?.result_text ?? match?.result_text ?? null;
  const recentBalls = analytics?.recent_balls ?? match?.score?.recent_balls ?? [];
  const oversLimit = match?.overs_limit ?? 20;
  const progressPct = Math.min(100, Math.round(((analytics?.legal_balls ?? 0) / Math.max(1, oversLimit * 6)) * 100));

  const activeBatters = analytics?.batting_card.filter((b) => b.is_batting) ?? [];
  const currentBowler =
    analytics && analytics.bowling_card.length > 0
      ? analytics.bowling_card[analytics.bowling_card.length - 1]
      : null;

  const pulse = analytics?.matchpulse;

  return (
    <section className="stadium-hero p-5 sm:p-7 lg:p-8" aria-label="Live scoreboard">
      {/* Decorative cricket stadium field arc (pure lightweight SVG) */}
      <svg
        aria-hidden="true"
        viewBox="0 0 600 220"
        className="pointer-events-none absolute -bottom-12 right-0 h-56 w-[520px] opacity-[0.14]"
        fill="none"
      >
        <ellipse cx="420" cy="210" rx="280" ry="155" stroke="#6ee7b7" strokeWidth="2" strokeDasharray="6 6" />
        <ellipse cx="420" cy="210" rx="185" ry="102" stroke="#22d3ee" strokeWidth="1.5" />
        <rect x="406" y="138" width="28" height="72" rx="4" stroke="#b4ff39" strokeWidth="1.5" />
      </svg>

      {/* Subtle stadium floodlight top beam */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-x-0 top-0 h-[2px] bg-gradient-to-r from-lime-400/0 via-emerald-300/80 to-cyan-400/0"
      />

      <div className="relative z-10 flex flex-col gap-6">
        {/* Top meta bar */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2.5">
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-0.5 text-[11px] font-extrabold uppercase tracking-wider ${
                STATUS_STYLES[status] ?? STATUS_STYLES.scheduled
              }`}
            >
              {status === "live" && (
                <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-lime-300" />
              )}
              {status.replace("_", " ")}
            </span>
            <span className="rounded-full border border-white/10 bg-white/5 px-2.5 py-0.5 text-xs font-medium text-emerald-100/90">
              Innings {innings} • {oversLimit} Overs
            </span>
            {match?.is_demo && (
              <span className="inline-flex items-center gap-1 rounded-full border border-lime-400/35 bg-lime-400/12 px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-lime-200">
                <Flame className="h-3 w-3" />
                Always-Live Demo
              </span>
            )}
          </div>
          {match?.venue && (
            <p className="inline-flex items-center gap-1.5 text-xs font-medium text-cyan-100/80">
              <MapPin className="h-3.5 w-3.5 text-lime-300" />
              {match.venue}
            </p>
          )}
        </div>

        {/* Main score centrepiece */}
        <div className="grid grid-cols-1 items-end gap-6 lg:grid-cols-12">
          <div className="lg:col-span-7">
            {/* Team matchup crests */}
            <div className="flex flex-wrap items-center gap-3">
              <div className="inline-flex items-center gap-2.5 rounded-full border border-lime-300/35 bg-emerald-950/60 py-1 pl-1 pr-3.5">
                <span className="flex h-8 w-8 items-center justify-center rounded-full bg-gradient-to-br from-lime-300 to-emerald-500 font-mono text-[11px] font-extrabold text-[#061322] shadow-md shadow-lime-400/20">
                  {batCode}
                </span>
                <span className="text-xs font-bold uppercase tracking-wider text-[#f8faf4] sm:text-sm">
                  {battingTeam}
                </span>
                <span className="text-[10px] font-bold uppercase text-lime-300">BAT</span>
              </div>

              <span className="text-xs font-bold uppercase tracking-widest text-slate-400">vs</span>

              <div className="inline-flex items-center gap-2.5 rounded-full border border-cyan-300/25 bg-[#0a1d35]/65 py-1 pl-1 pr-3.5">
                <span className="flex h-8 w-8 items-center justify-center rounded-full bg-gradient-to-br from-cyan-300 to-sky-500 font-mono text-[11px] font-extrabold text-[#061322]">
                  {bowlCode}
                </span>
                <span className="text-xs font-semibold text-cyan-100 sm:text-sm">
                  {bowlingTeam}
                </span>
              </div>
            </div>

            {/* Dramatic Score Typography */}
            <div className="mt-4 flex flex-wrap items-baseline gap-x-5 gap-y-1">
              <motion.span
                key={`${runs}-${wickets}`}
                initial={{ opacity: 0.72, scale: 0.985, y: 3 }}
                animate={{ opacity: 1, scale: 1, y: 0 }}
                transition={{ duration: 0.25, ease: "easeOut" }}
                className="score-glow font-mono text-6xl font-extrabold tracking-tight text-[#f8faf4] tabular-nums sm:text-7xl"
              >
                {runs}/{wickets}
              </motion.span>
              <div className="flex flex-col">
                <span className="font-mono text-2xl font-bold text-emerald-200 tabular-nums sm:text-3xl">
                  ({overs})
                </span>
                <span className="text-[11px] font-semibold uppercase tracking-wider text-emerald-300/75">
                  Overs bowled
                </span>
              </div>
            </div>

            {/* Innings progress pitch rail */}
            <div className="mt-3 max-w-md">
              <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/10">
                <div
                  className="h-full rounded-full bg-gradient-to-r from-emerald-400 via-lime-300 to-cyan-300 transition-all duration-500"
                  style={{ width: `${progressPct}%` }}
                />
              </div>
            </div>

            {resultText ? (
              <p className="mt-3 inline-flex items-center gap-2 rounded-xl border border-cyan-300/45 bg-cyan-400/15 px-3.5 py-2 text-sm font-bold text-cyan-100 shadow-lg shadow-cyan-500/10">
                <Trophy className="h-4 w-4 text-lime-300" />
                {resultText}
              </p>
            ) : target !== null ? (
              <p className="mt-3 inline-flex flex-wrap items-center gap-1.5 rounded-xl border border-amber-300/35 bg-amber-400/12 px-3 py-1.5 text-sm font-semibold text-amber-100">
                Target <span className="font-mono font-extrabold text-amber-200 tabular-nums">{target}</span>
                <span>• Need</span>
                <span className="font-mono font-extrabold text-lime-300 tabular-nums">
                  {Math.max(0, target - runs)}
                </span>
                <span>run{Math.max(0, target - runs) === 1 ? "" : "s"}</span>
              </p>
            ) : (
              <p className="mt-2.5 text-sm font-medium text-emerald-100/75">
                {match?.title ?? `${battingTeam} vs ${bowlingTeam}`}
              </p>
            )}
          </div>

          {/* Broadcast KPI tiles */}
          <div className="grid grid-cols-3 gap-3 lg:col-span-5">
            <div className="rounded-xl border border-emerald-400/25 bg-[#071a29]/75 p-3.5 shadow-inner shadow-emerald-400/10 backdrop-blur-sm">
              <p className="text-[10px] font-bold uppercase tracking-widest text-emerald-200/80">
                CRR
              </p>
              <p className="mt-1 font-mono text-2xl font-extrabold text-[#f8faf4] tabular-nums">
                {crr.toFixed(2)}
              </p>
            </div>
            <div className="rounded-xl border border-cyan-400/30 bg-[#071a29]/75 p-3.5 shadow-inner shadow-cyan-400/10 backdrop-blur-sm">
              <p className="text-[10px] font-bold uppercase tracking-widest text-cyan-200/85">
                {rrr !== null ? "RRR" : "Extras"}
              </p>
              <p className="mt-1 font-mono text-2xl font-extrabold text-cyan-300 tabular-nums">
                {rrr !== null ? rrr.toFixed(2) : analytics?.extras.total ?? "—"}
              </p>
            </div>
            <div className="rounded-xl border border-lime-400/30 bg-[#071a29]/75 p-3.5 shadow-inner shadow-lime-400/10 backdrop-blur-sm">
              <p className="inline-flex items-center gap-1 text-[10px] font-bold uppercase tracking-widest text-lime-200/85">
                <Zap className="h-3 w-3 text-lime-300" />
                Pulse
              </p>
              <p
                className={`mt-1 font-mono text-2xl font-extrabold tabular-nums ${momentumToneClass(
                  pulse?.current_momentum ?? 0,
                )}`}
              >
                {pulse
                  ? `${pulse.current_momentum >= 0 ? "+" : ""}${pulse.current_momentum.toFixed(0)}`
                  : "—"}
              </p>
            </div>
          </div>
        </div>

        {/* Active crease & recent balls strip */}
        <div className="grid grid-cols-1 gap-4 border-t border-emerald-400/20 pt-4 md:grid-cols-12">
          <div className="flex flex-wrap gap-3 md:col-span-7">
            {activeBatters.length > 0 ? (
              activeBatters.map((batter) => (
                <div
                  key={batter.player_id}
                  className={`min-w-[165px] flex-1 rounded-xl border px-3.5 py-2.5 transition ${
                    batter.on_strike
                      ? "border-lime-300/55 bg-lime-400/10 shadow-md shadow-lime-400/10"
                      : "border-white/10 bg-[#081729]/70"
                  }`}
                >
                  <p className="flex items-center justify-between text-xs font-bold text-[#f8faf4]">
                    <span className="truncate">{batter.name}</span>
                    {batter.on_strike && (
                      <span className="ml-2 rounded bg-lime-400/20 px-1.5 py-0.5 text-[10px] font-extrabold uppercase text-lime-200">
                        * Strike
                      </span>
                    )}
                  </p>
                  <p className="mt-1 font-mono text-xs text-slate-200 tabular-nums">
                    <strong className="text-sm text-[#f8faf4]">{batter.runs}</strong> ({batter.balls}) • SR{" "}
                    <span className="text-cyan-200">{batter.strike_rate.toFixed(1)}</span>
                  </p>
                </div>
              ))
            ) : (
              <p className="text-xs text-emerald-100/70">Waiting for first delivery…</p>
            )}

            {currentBowler && (
              <div className="min-w-[175px] flex-1 rounded-xl border border-cyan-300/35 bg-cyan-500/10 px-3.5 py-2.5">
                <p className="truncate text-xs font-bold text-cyan-100">
                  Bowling: {currentBowler.name}
                </p>
                <p className="mt-1 font-mono text-xs text-slate-200 tabular-nums">
                  <strong className="text-sm text-[#f8faf4]">
                    {currentBowler.wickets}/{currentBowler.runs_conceded}
                  </strong>{" "}
                  ({currentBowler.overs}) • Econ{" "}
                  <span className="text-lime-200">{currentBowler.economy.toFixed(2)}</span>
                </p>
              </div>
            )}
          </div>

          <div className="flex flex-col justify-center gap-1.5 md:col-span-5 md:items-end">
            <span className="text-[11px] font-bold uppercase tracking-widest text-emerald-200/80">
              Recent Deliveries
            </span>
            <div className="flex flex-wrap gap-1.5 md:justify-end">
              {recentBalls.length > 0 ? (
                recentBalls.slice(-10).map((badge, idx) => (
                  <span
                    key={`${idx}-${badge}`}
                    className={`inline-flex h-8 min-w-[2.1rem] items-center justify-center rounded-lg border px-1.5 font-mono text-xs font-extrabold tabular-nums shadow-sm transition-transform hover:-translate-y-0.5 ${badgeStyleClasses(
                      badge,
                    )}`}
                  >
                    {badge}
                  </span>
                ))
              ) : (
                <span className="text-xs text-slate-400">No balls bowled yet</span>
              )}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
