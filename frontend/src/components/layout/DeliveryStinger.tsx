import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { Flame, Skull, Zap } from "lucide-react";
import type { BallRecord } from "../../types/api";

interface DeliveryStingerProps {
  ball: BallRecord | null;
}

/**
 * Broadcast-style live event flash triggered ONLY by real incoming WebSocket deliveries
 * (FOUR, SIX, or WICKET). Automatically dismissed by parent after ~2.6s.
 */
export function DeliveryStinger({ ball }: DeliveryStingerProps) {
  const prefersReducedMotion = useReducedMotion();

  const isWicket = Boolean(ball?.is_wicket);
  const isSix = Boolean(ball && !ball.is_wicket && ball.runs_off_bat === 6);
  const isFour = Boolean(ball && !ball.is_wicket && ball.runs_off_bat === 4);
  const visible = Boolean(ball && (isWicket || isSix || isFour));

  return (
    <div
      className="pointer-events-none fixed inset-x-0 bottom-6 z-50 flex justify-center px-4"
      aria-live="assertive"
      aria-atomic="true"
    >
      <AnimatePresence mode="wait">
        {visible && ball && (
          <motion.div
            key={ball.seq}
            initial={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, y: 24, scale: 0.94 }}
            animate={prefersReducedMotion ? { opacity: 1 } : { opacity: 1, y: 0, scale: 1 }}
            exit={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, y: 16, scale: 0.96 }}
            transition={{ type: "spring", stiffness: 360, damping: 24 }}
            className={`flex max-w-xl items-center gap-3.5 overflow-hidden rounded-2xl border-2 px-5 py-3 shadow-2xl backdrop-blur-xl ${
              isWicket
                ? "border-rose-400 bg-[#250b16]/95 shadow-rose-500/45"
                : isSix
                  ? "border-lime-300 bg-[#0d2415]/95 shadow-lime-400/40"
                  : "border-cyan-300 bg-[#061c2e]/95 shadow-cyan-400/40"
            }`}
          >
            <span
              className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl font-mono text-lg font-black ${
                isWicket
                  ? "bg-rose-500 text-white"
                  : isSix
                    ? "bg-lime-300 text-[#061322]"
                    : "bg-cyan-300 text-[#061322]"
              }`}
            >
              {isWicket ? (
                <Skull className="h-5 w-5" />
              ) : isSix ? (
                <Flame className="h-5 w-5" />
              ) : (
                <Zap className="h-5 w-5" />
              )}
            </span>

            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <span
                  className={`font-mono text-sm font-black uppercase tracking-[0.14em] ${
                    isWicket ? "text-rose-200" : isSix ? "text-lime-200" : "text-cyan-200"
                  }`}
                >
                  {isWicket
                    ? `WICKET • ${(ball.dismissal_type ?? "OUT").replace("_", " ")}`
                    : isSix
                      ? "MAXIMUM • 6"
                      : "BOUNDARY • 4"}
                </span>
                <span className="rounded bg-white/10 px-1.5 py-0.5 font-mono text-[10px] font-bold text-white/80">
                  Ov {ball.over_label}
                </span>
              </div>
              <p className="truncate text-xs font-medium text-white/90">
                {isWicket
                  ? `${ball.dismissed_player_name ?? ball.batter_name} dismissed by ${ball.bowler_name}`
                  : `${ball.batter_name} off ${ball.bowler_name}`}
              </p>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
