import { AnimatePresence, motion } from "framer-motion";
import { Radio, Sparkles } from "lucide-react";
import { badgeStyleClasses, ballBadgeLabel, extraTypeLabel } from "../../lib/format";
import type { BallRecord } from "../../types/api";

interface BallVisionFeedProps {
  balls: BallRecord[];
  isLoading: boolean;
}

export function BallVisionFeed({ balls, isLoading }: BallVisionFeedProps) {
  const ordered = [...balls].reverse().slice(0, 40);

  return (
    <section
      className="card-ballvision flex h-[490px] flex-col overflow-hidden"
      aria-label="BallVision delivery feed"
    >
      <div className="flex items-center justify-between border-b border-emerald-400/25 bg-emerald-950/35 px-4 py-3.5 sm:px-5">
        <div className="flex items-center gap-2.5">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-lime-400/40 bg-lime-400/15 text-lime-300">
            <Radio className="h-4 w-4" />
          </span>
          <div>
            <h2 className="text-base font-extrabold leading-tight text-[#f8faf4]">BallVision</h2>
            <p className="font-mono text-[10px] font-semibold text-emerald-200/75 tabular-nums">
              {balls.length} deliveries streamed
            </p>
          </div>
        </div>
        <div className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider">
          <span className="rounded border border-cyan-300/45 bg-cyan-400/15 px-1.5 py-0.5 text-cyan-200">
            AI
          </span>
          <span className="rounded border border-slate-500/50 bg-slate-800/80 px-1.5 py-0.5 text-slate-300">
            Fallback
          </span>
        </div>
      </div>

      <div className="stadium-scroll relative flex-1 overflow-y-auto px-4 py-3.5 sm:px-5">
        {isLoading && balls.length === 0 ? (
          <div className="space-y-3">
            {[0, 1, 2, 3].map((idx) => (
              <div key={idx} className="h-16 animate-pulse rounded-xl bg-emerald-900/35" />
            ))}
          </div>
        ) : ordered.length === 0 ? (
          <div className="flex h-full items-center justify-center text-center text-xs text-emerald-100/60">
            Waiting for the opening delivery. New balls will stream down the timeline automatically.
          </div>
        ) : (
          <div className="relative">
            {/* Vertical glowing timeline rail */}
            <div
              aria-hidden="true"
              className="pointer-events-none absolute bottom-2 left-[19px] top-2 w-[2px] bg-gradient-to-b from-lime-400/60 via-emerald-400/30 to-cyan-400/10"
            />

            <ul className="space-y-3" aria-live="polite" aria-relevant="additions">
              <AnimatePresence initial={false}>
                {ordered.map((ball) => {
                  const badge = ballBadgeLabel(ball);
                  const isAi = ball.commentary_source === "ai";
                  const extraNote = extraTypeLabel(ball.extra_type);
                  return (
                    <motion.li
                      key={ball.seq}
                      layout="position"
                      initial={{ opacity: 0, x: -8, scale: 0.985 }}
                      animate={{ opacity: 1, x: 0, scale: 1 }}
                      exit={{ opacity: 0 }}
                      transition={{ duration: 0.24, ease: "easeOut" }}
                      className={`relative flex items-start gap-3 rounded-xl border p-3 transition-colors ${
                        ball.is_wicket
                          ? "border-rose-400/45 bg-rose-500/[0.11] shadow-md shadow-rose-900/20"
                          : ball.runs_off_bat === 6
                            ? "border-lime-300/45 bg-lime-400/[0.09] shadow-md shadow-lime-900/20"
                            : ball.runs_off_bat === 4
                              ? "border-cyan-300/35 bg-cyan-400/[0.07]"
                              : "border-slate-700/60 bg-[#081928]/78 hover:border-emerald-400/35"
                      }`}
                    >
                      <div className="relative z-10 flex shrink-0 flex-col items-center gap-1">
                        <span
                          className={`inline-flex h-10 min-w-[2.45rem] items-center justify-center rounded-xl border px-1.5 font-mono text-xs font-extrabold tabular-nums shadow-sm ${badgeStyleClasses(
                            badge,
                          )}`}
                        >
                          {badge}
                        </span>
                        <span className="rounded bg-[#061322]/90 px-1 font-mono text-[10px] font-semibold text-emerald-200/80 tabular-nums">
                          {ball.over_label}
                        </span>
                      </div>

                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap items-center justify-between gap-1.5">
                          <p className="truncate text-xs font-bold text-[#f8faf4]">
                            {ball.bowler_name}{" "}
                            <span className="font-normal text-slate-400">to</span>{" "}
                            {ball.batter_name}
                          </p>
                          <div className="flex items-center gap-1.5">
                            {isAi ? (
                              <span className="inline-flex items-center gap-1 rounded border border-cyan-300/45 bg-cyan-400/15 px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-cyan-200">
                                <Sparkles className="h-2.5 w-2.5" />
                                AI
                              </span>
                            ) : (
                              <span className="rounded border border-slate-600/70 bg-slate-800/85 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-slate-300">
                                {ball.commentary_source === "admin" ? "Admin" : "Fallback"}
                              </span>
                            )}
                            <span className="font-mono text-[10px] text-slate-400">#{ball.seq}</span>
                          </div>
                        </div>

                        <p className="mt-1 text-xs leading-relaxed text-slate-200">
                          {ball.commentary || "Delivery recorded."}
                        </p>

                        <div className="mt-2 flex flex-wrap items-center gap-2 text-[10px]">
                          {extraNote && (
                            <span className="rounded-md border border-amber-300/35 bg-amber-400/15 px-1.5 py-0.5 font-semibold text-amber-200">
                              {extraNote} +{ball.extra_runs}
                            </span>
                          )}
                          <span className="rounded-md bg-white/[0.06] px-1.5 py-0.5 font-mono text-slate-300 tabular-nums">
                            Pulse{" "}
                            <strong
                              className={
                                ball.momentum_delta >= 0 ? "text-lime-300" : "text-rose-300"
                              }
                            >
                              {ball.momentum_delta >= 0 ? "+" : ""}
                              {ball.momentum_delta.toFixed(1)}
                            </strong>
                          </span>
                        </div>
                      </div>
                    </motion.li>
                  );
                })}
              </AnimatePresence>
            </ul>
          </div>
        )}
      </div>
    </section>
  );
}
