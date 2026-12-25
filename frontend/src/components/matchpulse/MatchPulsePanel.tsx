import {
  Area,
  AreaChart,
  CartesianGrid,
  ReferenceDot,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Activity, Info, Sparkles } from "lucide-react";
import { momentumToneClass } from "../../lib/format";
import { OverPulseStrip } from "./OverPulseStrip";
import type { MatchAnalyticsResponse } from "../../types/api";

interface MatchPulsePanelProps {
  analytics: MatchAnalyticsResponse | null;
}

export function MatchPulsePanel({ analytics }: MatchPulsePanelProps) {
  const pulse = analytics?.matchpulse;

  if (!analytics || !pulse) {
    return (
      <section className="card-matchpulse p-5 sm:p-6" aria-label="MatchPulse analytics">
        <div className="animate-pulse space-y-4">
          <div className="h-5 w-48 rounded bg-cyan-900/50" />
          <div className="h-56 w-full rounded-xl bg-slate-800/50" />
        </div>
      </section>
    );
  }

  const series = pulse.series;
  const turningPoints = pulse.turning_points;
  const winBat = pulse.win_prob_batting;
  const winBowl = pulse.win_prob_bowling;

  return (
    <section className="card-matchpulse overflow-hidden p-5 sm:p-6" aria-label="MatchPulse analytics">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between sm:gap-4">
        <div className="min-w-0 flex-1">
          <div className="flex items-start gap-2.5">
            <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-cyan-300/45 bg-cyan-400/15 text-cyan-300 shadow-md shadow-cyan-400/20">
              <Activity className="h-5 w-5" />
            </span>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-lg font-extrabold tracking-tight text-[#f8faf4]">
                  MatchPulse Momentum
                </h2>
                <span className="rounded-full border border-cyan-300/45 bg-cyan-400/15 px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-cyan-200">
                  Unofficial Index
                </span>
              </div>
              <p className="mt-0.5 inline-flex items-start gap-1.5 text-xs text-cyan-100/75">
                <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-cyan-400/80" />
                <span>{pulse.disclaimer}</span>
              </p>
            </div>
          </div>
        </div>

        <div className="shrink-0 rounded-xl border border-cyan-400/35 bg-[#071a2d]/85 px-4 py-2 text-right shadow-inner shadow-cyan-400/10">
          <p className="text-[10px] font-bold uppercase tracking-widest text-cyan-200/80">
            Current Swing
          </p>
          <p
            className={`font-mono text-2xl font-extrabold tabular-nums ${momentumToneClass(
              pulse.current_momentum,
            )}`}
          >
            {pulse.current_momentum >= 0 ? "+" : ""}
            {pulse.current_momentum.toFixed(1)}
          </p>
          <p className="text-[11px] font-semibold text-slate-200">{pulse.momentum_label}</p>
        </div>
      </div>

      {/* Win probability estimate bar */}
      <div className="mt-5 rounded-xl border border-cyan-400/25 bg-[#061829]/80 p-3.5 shadow-inner shadow-black/30">
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-bold">
          <span className="text-lime-300">
            {analytics.batting_team}{" "}
            <span className="font-mono tabular-nums">{winBat.toFixed(1)}%</span>
          </span>
          <span className="text-[10px] uppercase tracking-widest text-cyan-200/75">
            Est. Win Probability (Unofficial)
          </span>
          <span className="text-cyan-300">
            <span className="font-mono tabular-nums">{winBowl.toFixed(1)}%</span>{" "}
            {analytics.bowling_team}
          </span>
        </div>
        <div className="mt-2.5 flex h-3 overflow-hidden rounded-full bg-slate-900/90 ring-1 ring-white/10">
          <div
            className="bg-gradient-to-r from-emerald-400 via-lime-300 to-lime-200 shadow-[0_0_16px_rgba(180,255,57,0.45)] transition-all duration-500"
            style={{ width: `${Math.max(2, Math.min(98, winBat))}%` }}
          />
          <div
            className="bg-gradient-to-r from-sky-500 via-cyan-400 to-cyan-200 shadow-[0_0_16px_rgba(34,211,238,0.45)] transition-all duration-500"
            style={{ width: `${Math.max(2, Math.min(98, winBowl))}%` }}
          />
        </div>
      </div>

      {/* Glowing Recharts momentum timeline */}
      <div className="mt-5 h-64 w-full rounded-xl border border-cyan-400/20 bg-[#061526]/70 p-2 sm:h-72 sm:p-3">
        {series.length === 0 ? (
          <div className="flex h-full items-center justify-center rounded-lg border border-dashed border-cyan-400/25 text-xs text-cyan-100/60">
            MatchPulse graph will plot live momentum once the first delivery is recorded.
          </div>
        ) : (
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={series} margin={{ top: 14, right: 14, left: -14, bottom: 2 }}>
              <defs>
                <linearGradient id="matchPulseFill" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#22d3ee" stopOpacity={0.5} />
                  <stop offset="52%" stopColor="#10b981" stopOpacity={0.14} />
                  <stop offset="100%" stopColor="#fb7185" stopOpacity={0.28} />
                </linearGradient>
                <filter id="cyanGlow" x="-10%" y="-30%" width="120%" height="160%">
                  <feDropShadow dx="0" dy="0" stdDeviation="3.5" floodColor="#22d3ee" floodOpacity="0.65" />
                </filter>
              </defs>
              <CartesianGrid stroke="rgba(148, 163, 184, 0.14)" strokeDasharray="3 4" vertical={false} />
              <XAxis
                dataKey="over_label"
                tick={{ fill: "#a5f3fc", fontSize: 11, fontWeight: 500 }}
                tickLine={false}
                axisLine={{ stroke: "rgba(34, 211, 238, 0.25)" }}
                minTickGap={18}
              />
              <YAxis
                domain={[-100, 100]}
                tick={{ fill: "#94a3b8", fontSize: 11 }}
                tickLine={false}
                axisLine={false}
              />
              <ReferenceLine y={0} stroke="rgba(148, 163, 184, 0.55)" strokeDasharray="5 5" />
              <Tooltip
                contentStyle={{
                  backgroundColor: "#08182b",
                  border: "1px solid rgba(34, 211, 238, 0.5)",
                  borderRadius: "0.75rem",
                  boxShadow: "0 12px 30px -10px rgba(0,0,0,0.8)",
                  color: "#f8faf4",
                  fontSize: "12px",
                }}
                formatter={(value: number) => [
                  `${value >= 0 ? "+" : ""}${value.toFixed(1)}`,
                  "Momentum",
                ]}
                labelFormatter={(label, payload) => {
                  const point = payload?.[0]?.payload as { explanation?: string } | undefined;
                  return point?.explanation ? `Over ${label} — ${point.explanation}` : `Over ${label}`;
                }}
              />
              <Area
                type="monotone"
                dataKey="momentum_score"
                stroke="#22d3ee"
                strokeWidth={3}
                fill="url(#matchPulseFill)"
                filter="url(#cyanGlow)"
                isAnimationActive={false}
              />
              {turningPoints.slice(0, 6).map((tp) => (
                <ReferenceDot
                  key={tp.seq}
                  x={tp.over_label}
                  y={tp.momentum_score}
                  r={5.5}
                  fill={tp.is_wicket ? "#fb7185" : "#b4ff39"}
                  stroke="#081426"
                  strokeWidth={2}
                />
              ))}
            </AreaChart>
          </ResponsiveContainer>
        )}
      </div>

      {/* Over-by-over real bucket heatmap linking MatchPulse to PredictX */}
      <OverPulseStrip overs={pulse.over_summary} />

      {/* Explainable Turning Points */}
      <div className="mt-5">
        <div className="flex items-center justify-between">
          <h3 className="inline-flex items-center gap-1.5 text-xs font-extrabold uppercase tracking-wider text-cyan-100">
            <Sparkles className="h-3.5 w-3.5 text-lime-300" />
            Key Turning Points
          </h3>
          <span className="rounded-full border border-cyan-400/25 bg-cyan-400/10 px-2.5 py-0.5 text-[11px] font-semibold text-cyan-200">
            {turningPoints.length} flagged
          </span>
        </div>

        {turningPoints.length === 0 ? (
          <p className="mt-2.5 text-xs text-slate-400">
            No sharp momentum swings flagged yet.
          </p>
        ) : (
          <div className="mt-3 grid grid-cols-1 gap-2.5 sm:grid-cols-2">
            {turningPoints.slice(0, 4).map((tp) => (
              <div
                key={tp.seq}
                className={`rounded-xl border border-l-4 p-3.5 text-xs transition-transform duration-200 hover:-translate-y-0.5 ${
                  tp.is_wicket
                    ? "border-rose-400/35 border-l-rose-400 bg-rose-500/10"
                    : "border-lime-300/30 border-l-lime-300 bg-emerald-500/10"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono font-extrabold text-[#f8faf4]">
                    Ov {tp.over_label}
                  </span>
                  <span
                    className={`rounded-md px-1.5 py-0.5 font-mono text-[11px] font-extrabold tabular-nums ${
                      tp.momentum_delta >= 0
                        ? "bg-lime-400/20 text-lime-200"
                        : "bg-rose-500/20 text-rose-200"
                    }`}
                  >
                    {tp.momentum_delta >= 0 ? "+" : ""}
                    {tp.momentum_delta.toFixed(1)}
                  </span>
                </div>
                <p className="mt-1.5 leading-relaxed text-slate-200">{tp.explanation}</p>
              </div>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}
