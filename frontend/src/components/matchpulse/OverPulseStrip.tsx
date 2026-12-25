import type { OverSummaryRow } from "../../types/api";

interface OverPulseStripProps {
  overs: OverSummaryRow[];
}

function barColor(bucket: OverSummaryRow["bucket"]): string {
  if (bucket === "11+") {
    return "from-lime-300 to-emerald-400 shadow-[0_0_12px_rgba(180,255,57,0.35)]";
  }
  if (bucket === "6-10") {
    return "from-cyan-300 to-sky-500 shadow-[0_0_10px_rgba(34,211,238,0.28)]";
  }
  return "from-slate-400 to-slate-600";
}

export function OverPulseStrip({ overs }: OverPulseStripProps) {
  if (overs.length === 0) return null;

  const maxRuns = Math.max(12, ...overs.map((o) => o.runs));

  return (
    <div className="mt-5 rounded-xl border border-cyan-400/20 bg-[#061627]/75 p-3.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-[11px] font-extrabold uppercase tracking-wider text-cyan-100">
          Over-by-Over Pulse Matrix
        </p>
        <div className="flex items-center gap-3 text-[10px] font-semibold text-slate-300">
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-2 rounded-sm bg-slate-500" />
            0–5
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-2 rounded-sm bg-cyan-400" />
            6–10
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-2 rounded-sm bg-lime-300" />
            11+
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-2 rounded-full bg-rose-400" />
            W
          </span>
        </div>
      </div>

      <div className="stadium-scroll mt-3 flex items-end gap-2 overflow-x-auto pb-1">
        {overs.map((ov) => {
          const heightPct = Math.max(10, Math.round((ov.runs / maxRuns) * 100));
          return (
            <div
              key={ov.over}
              className="group flex min-w-[26px] flex-1 flex-col items-center gap-1"
              title={`Over ${ov.over}: ${ov.runs} runs, ${ov.wickets} wkt(s), ${ov.dots} dot(s), bucket ${ov.bucket}`}
            >
              <div className="flex h-3 items-center justify-center gap-0.5">
                {Array.from({ length: Math.min(3, ov.wickets) }).map((_, i) => (
                  <span
                    key={i}
                    className="h-1.5 w-1.5 rounded-full bg-rose-400 shadow-[0_0_6px_rgba(251,113,133,0.85)]"
                  />
                ))}
              </div>
              <span className="font-mono text-[10px] font-bold text-[#f8faf4] tabular-nums">
                {ov.runs}
              </span>
              <div className="flex h-14 w-full items-end justify-center rounded-md bg-white/[0.04] p-0.5">
                <div
                  className={`w-full rounded-sm bg-gradient-to-t transition-all duration-300 group-hover:brightness-125 ${barColor(
                    ov.bucket,
                  )}`}
                  style={{ height: `${heightPct}%` }}
                />
              </div>
              <span className="font-mono text-[9px] font-semibold text-slate-400 tabular-nums">
                O{ov.over}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
