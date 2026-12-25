import { Flame, Shield, Sparkles, Timer } from "lucide-react";
import type { BallRecord, MatchAnalyticsResponse, MatchSummary } from "../../types/api";

interface LiveBroadcastTickerProps {
  match: MatchSummary | null;
  analytics: MatchAnalyticsResponse | null;
  balls: BallRecord[];
}

function getPhaseLabel(legalBalls: number, oversLimit: number | null): string | null {
  if (!oversLimit || oversLimit <= 0) return null;
  const progress = legalBalls / (oversLimit * 6);
  if (progress < 0.3) return "Powerplay";
  if (progress < 0.75) return "Middle Overs";
  return "Death Overs";
}

export function LiveBroadcastTicker({ match, analytics, balls }: LiveBroadcastTickerProps) {
  if (!analytics) return null;

  const oversLimit = match?.overs_limit ?? null;
  const phase = getPhaseLabel(analytics.legal_balls, oversLimit);
  const currentInningsBalls = balls.filter((b) => b.innings === analytics.innings);
  const lastSixRuns = currentInningsBalls.slice(-6).reduce((acc, b) => acc + b.total_runs, 0);

  const totalFours = analytics.batting_card.reduce((acc, b) => acc + b.fours, 0);
  const totalSixes = analytics.batting_card.reduce((acc, b) => acc + b.sixes, 0);
  const totalDots = analytics.matchpulse.over_summary.reduce((acc, ov) => acc + ov.dots, 0);

  const ballsRemaining =
    oversLimit && oversLimit > 0 ? Math.max(0, oversLimit * 6 - analytics.legal_balls) : null;
  const projectedScore =
    analytics.innings === 1 && oversLimit && analytics.legal_balls >= 6
      ? Math.round(analytics.crr * oversLimit)
      : null;

  return (
    <div
      className="overflow-hidden rounded-xl border border-cyan-300/25 bg-[#061628]/72 shadow-lg shadow-black/35 backdrop-blur-md"
      aria-label="Live broadcast telemetry bar"
    >
      <div className="stadium-scroll flex items-center gap-0 overflow-x-auto divide-x divide-white/10 text-[11px] font-semibold">
        {phase && (
          <div className="flex shrink-0 items-center gap-2 px-3.5 py-2">
            <span className="inline-flex h-2 w-2 rounded-full bg-lime-300 shadow-[0_0_8px_rgba(180,255,57,0.8)]" />
            <span className="text-[10px] uppercase tracking-widest text-slate-400">Phase</span>
            <span className="font-bold uppercase tracking-wider text-lime-200">{phase}</span>
          </div>
        )}

        <div className="flex shrink-0 items-center gap-2 px-3.5 py-2">
          <Sparkles className="h-3.5 w-3.5 text-cyan-300" />
          <span className="text-[10px] uppercase tracking-widest text-slate-400">Boundaries</span>
          <span className="font-mono font-extrabold text-[#f8faf4] tabular-nums">
            <span className="text-cyan-300">{totalFours}×4</span>
            <span className="mx-1 text-slate-500">•</span>
            <span className="text-lime-300">{totalSixes}×6</span>
          </span>
        </div>

        <div className="flex shrink-0 items-center gap-2 px-3.5 py-2">
          <Flame className="h-3.5 w-3.5 text-amber-300" />
          <span className="text-[10px] uppercase tracking-widest text-slate-400">Last 6</span>
          <span className="font-mono font-extrabold text-[#f8faf4] tabular-nums">
            {currentInningsBalls.length > 0 ? `${lastSixRuns} runs` : "—"}
          </span>
        </div>

        <div className="flex shrink-0 items-center gap-2 px-3.5 py-2">
          <Shield className="h-3.5 w-3.5 text-emerald-300" />
          <span className="text-[10px] uppercase tracking-widest text-slate-400">Dots</span>
          <span className="font-mono font-extrabold text-slate-100 tabular-nums">{totalDots}</span>
        </div>

        <div className="flex shrink-0 items-center gap-2 px-3.5 py-2">
          <span className="text-[10px] uppercase tracking-widest text-slate-400">Extras</span>
          <span className="font-mono font-extrabold text-amber-200 tabular-nums">
            {analytics.extras.total}
          </span>
        </div>

        {analytics.innings === 2 && ballsRemaining !== null ? (
          <div className="flex shrink-0 items-center gap-2 px-3.5 py-2">
            <Timer className="h-3.5 w-3.5 text-cyan-300" />
            <span className="text-[10px] uppercase tracking-widest text-slate-400">Balls Left</span>
            <span className="font-mono font-extrabold text-cyan-200 tabular-nums">
              {ballsRemaining}
            </span>
          </div>
        ) : projectedScore !== null ? (
          <div className="flex shrink-0 items-center gap-2 px-3.5 py-2">
            <Timer className="h-3.5 w-3.5 text-lime-300" />
            <span className="text-[10px] uppercase tracking-widest text-slate-400">
              Projected (CRR)
            </span>
            <span className="font-mono font-extrabold text-lime-200 tabular-nums">
              ~{projectedScore}
            </span>
          </div>
        ) : null}

        <div className="ml-auto flex shrink-0 items-center gap-2 px-3.5 py-2">
          <span className="text-[10px] uppercase tracking-widest text-slate-400">Recorded</span>
          <span className="font-mono font-bold text-slate-200 tabular-nums">
            {analytics.total_deliveries_recorded} balls
          </span>
        </div>
      </div>
    </div>
  );
}
