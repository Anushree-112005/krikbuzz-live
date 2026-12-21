import { Activity, RefreshCw, WifiOff, AlertTriangle } from "lucide-react";
import type { SocketConnectionState } from "../../hooks/useMatchSocket";

interface StatusBadgeProps {
  status: SocketConnectionState;
  lastSeq: number;
  isStale?: boolean;
}

export function StatusBadge({ status, lastSeq, isStale = false }: StatusBadgeProps) {
  if (status === "live" && !isStale) {
    return (
      <span
        className="inline-flex items-center gap-2 rounded-full border border-lime-400/40 bg-lime-400/10 px-3 py-1 text-xs font-semibold text-lime-300"
        role="status"
        aria-live="polite"
      >
        <span className="relative flex h-2 w-2">
          <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-lime-400 opacity-75" />
          <span className="relative inline-flex h-2 w-2 rounded-full bg-lime-400" />
        </span>
        LIVE
        <span className="font-mono text-[11px] text-lime-200/80">#{lastSeq}</span>
      </span>
    );
  }

  if (status === "live" && isStale) {
    return (
      <span
        className="inline-flex items-center gap-1.5 rounded-full border border-amber-400/40 bg-amber-400/10 px-3 py-1 text-xs font-semibold text-amber-300"
        role="status"
      >
        <AlertTriangle className="h-3.5 w-3.5" />
        Stale
        <span className="font-mono text-[11px]">#{lastSeq}</span>
      </span>
    );
  }

  if (status === "connecting" || status === "reconnecting") {
    return (
      <span
        className="inline-flex items-center gap-1.5 rounded-full border border-cyan-400/40 bg-cyan-400/10 px-3 py-1 text-xs font-semibold text-cyan-200"
        role="status"
      >
        <RefreshCw className="h-3.5 w-3.5 animate-spin" />
        {status === "connecting" ? "Syncing" : "Reconnecting"}
      </span>
    );
  }

  if (status === "error") {
    return (
      <span
        className="inline-flex items-center gap-1.5 rounded-full border border-rose-500/40 bg-rose-500/10 px-3 py-1 text-xs font-semibold text-rose-300"
        role="status"
      >
        <Activity className="h-3.5 w-3.5" />
        Stream Error
      </span>
    );
  }

  return (
    <span
      className="inline-flex items-center gap-1.5 rounded-full border border-slate-700 bg-slate-800/80 px-3 py-1 text-xs font-semibold text-slate-300"
      role="status"
    >
      <WifiOff className="h-3.5 w-3.5" />
      Offline
    </span>
  );
}
