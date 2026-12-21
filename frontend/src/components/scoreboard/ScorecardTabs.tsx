import { useState } from "react";
import { ClipboardList } from "lucide-react";
import type { MatchAnalyticsResponse } from "../../types/api";

interface ScorecardTabsProps {
  analytics: MatchAnalyticsResponse | null;
}

type TabKey = "batting" | "bowling" | "fow";

export function ScorecardTabs({ analytics }: ScorecardTabsProps) {
  const [tab, setTab] = useState<TabKey>("batting");

  if (!analytics) return null;

  return (
    <section className="stadium-card overflow-hidden" aria-label="Detailed scorecard">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-700/60 bg-emerald-950/25 px-4 py-3.5 sm:px-5">
        <div className="flex items-center gap-3">
          <span className="hidden items-center gap-1.5 text-sm font-bold text-[#f8faf4] sm:inline-flex">
            <ClipboardList className="h-4 w-4 text-emerald-400" />
            Scorecard
          </span>
          <div className="flex gap-1" role="tablist" aria-label="Scorecard sections">
            {(
              [
                ["batting", "Batting"],
                ["bowling", "Bowling"],
                ["fow", "Fall of Wickets"],
              ] as const
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                role="tab"
                aria-selected={tab === key}
                onClick={() => setTab(key)}
                className={`rounded-lg px-3 py-1.5 text-xs font-bold transition ${
                  tab === key
                    ? "border border-emerald-400/50 bg-emerald-400/20 text-emerald-100 shadow-sm shadow-emerald-400/15"
                    : "border border-transparent text-slate-300 hover:bg-white/10 hover:text-white"
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>
        <span className="rounded-full border border-slate-600/60 bg-slate-900/60 px-2.5 py-0.5 text-[11px] font-medium text-slate-200">
          Extras: <strong className="font-mono text-amber-200">{analytics.extras.total}</strong>
        </span>
      </div>

      <div className="overflow-x-auto">
        {tab === "batting" && (
          <table className="w-full min-w-[440px] text-left text-xs sm:text-sm">
            <thead className="border-b border-slate-700/60 bg-[#081629]/80 text-[11px] uppercase tracking-wider text-emerald-200/80">
              <tr>
                <th className="px-4 py-2.5">Batter</th>
                <th className="px-3 py-2.5 text-right">R</th>
                <th className="px-3 py-2.5 text-right">B</th>
                <th className="px-3 py-2.5 text-right">4s</th>
                <th className="px-3 py-2.5 text-right">6s</th>
                <th className="px-4 py-2.5 text-right">SR</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-700/45">
              {analytics.batting_card.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-6 text-center text-slate-400">
                    No batting records yet.
                  </td>
                </tr>
              ) : (
                analytics.batting_card.map((row) => (
                  <tr
                    key={row.player_id}
                    className={`transition-colors hover:bg-white/[0.04] ${
                      row.on_strike ? "bg-lime-400/[0.07]" : ""
                    }`}
                  >
                    <td className="px-4 py-2.5">
                      <span className="font-semibold text-[#f8faf4]">
                        {row.name}
                        {row.on_strike && <span className="ml-1 text-lime-300">*</span>}
                      </span>
                      <p className="text-[11px] text-slate-300/80">
                        {row.is_out
                          ? (row.dismissal_type ?? "out").replace("_", " ")
                          : row.is_batting
                            ? "not out"
                            : "—"}
                      </p>
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono font-extrabold text-[#f8faf4] tabular-nums">
                      {row.runs}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono text-slate-200 tabular-nums">
                      {row.balls}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono text-cyan-300 tabular-nums">
                      {row.fours}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono text-lime-300 tabular-nums">
                      {row.sixes}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono text-slate-200 tabular-nums">
                      {row.strike_rate.toFixed(1)}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        )}

        {tab === "bowling" && (
          <table className="w-full min-w-[440px] text-left text-xs sm:text-sm">
            <thead className="border-b border-slate-700/60 bg-[#081629]/80 text-[11px] uppercase tracking-wider text-cyan-200/80">
              <tr>
                <th className="px-4 py-2.5">Bowler</th>
                <th className="px-3 py-2.5 text-right">O</th>
                <th className="px-3 py-2.5 text-right">M</th>
                <th className="px-3 py-2.5 text-right">R</th>
                <th className="px-3 py-2.5 text-right">W</th>
                <th className="px-4 py-2.5 text-right">Econ</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-700/45">
              {analytics.bowling_card.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-6 text-center text-slate-400">
                    No bowling records yet.
                  </td>
                </tr>
              ) : (
                analytics.bowling_card.map((row) => (
                  <tr key={row.player_id} className="transition-colors hover:bg-white/[0.04]">
                    <td className="px-4 py-2.5 font-semibold text-[#f8faf4]">{row.name}</td>
                    <td className="px-3 py-2.5 text-right font-mono text-slate-200 tabular-nums">
                      {row.overs}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono text-slate-300 tabular-nums">
                      {row.maidens}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono text-slate-100 tabular-nums">
                      {row.runs_conceded}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono font-extrabold text-rose-300 tabular-nums">
                      {row.wickets}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono text-cyan-300 tabular-nums">
                      {row.economy.toFixed(2)}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        )}

        {tab === "fow" && (
          <div className="p-4 sm:p-5">
            {analytics.fall_of_wickets.length === 0 ? (
              <p className="py-4 text-center text-xs text-slate-400">No wickets have fallen yet.</p>
            ) : (
              <div className="flex flex-wrap gap-2.5">
                {analytics.fall_of_wickets.map((fow) => (
                  <div
                    key={fow.wicket}
                    className="rounded-xl border border-rose-400/35 bg-rose-500/10 px-3.5 py-2 text-xs shadow-sm"
                  >
                    <span className="font-mono font-extrabold text-rose-200">
                      {fow.runs}-{fow.wicket}
                    </span>{" "}
                    <span className="font-semibold text-[#f8faf4]">{fow.name}</span>{" "}
                    <span className="font-mono text-slate-300">({fow.overs})</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </section>
  );
}
