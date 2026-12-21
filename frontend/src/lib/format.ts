import type { BallRecord, ExtraType } from "../types/api";

export function ballBadgeLabel(ball: Pick<BallRecord, "is_wicket" | "extra_type" | "extra_runs" | "runs_off_bat">): string {
  if (ball.is_wicket) return "W";
  if (ball.extra_type === "wide") return ball.extra_runs > 1 ? `${ball.extra_runs}Wd` : "Wd";
  if (ball.extra_type === "noball") return `${ball.runs_off_bat + ball.extra_runs}Nb`;
  if (ball.extra_type === "bye") return `${ball.extra_runs}B`;
  if (ball.extra_type === "legbye") return `${ball.extra_runs}Lb`;
  return String(ball.runs_off_bat);
}

export function badgeStyleClasses(label: string): string {
  if (label === "W") {
    return "bg-rose-500/25 text-rose-200 border-rose-400/60 shadow-rose-500/20";
  }
  if (label === "6") {
    return "bg-lime-400/25 text-lime-200 border-lime-300/70 shadow-lime-400/25";
  }
  if (label === "4") {
    return "bg-cyan-400/25 text-cyan-100 border-cyan-300/65 shadow-cyan-400/20";
  }
  if (label.endsWith("Wd") || label.endsWith("Nb")) {
    return "bg-amber-400/20 text-amber-200 border-amber-300/55";
  }
  if (label === "0") {
    return "bg-slate-800/85 text-slate-300 border-slate-600/70";
  }
  return "bg-emerald-950/70 text-[#f8faf4] border-emerald-400/35";
}

export function formatShortTime(iso: string | null): string {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

export function extraTypeLabel(extraType: ExtraType): string {
  switch (extraType) {
    case "wide":
      return "Wide";
    case "noball":
      return "No-Ball";
    case "bye":
      return "Bye";
    case "legbye":
      return "Leg-Bye";
    default:
      return "";
  }
}

export function momentumToneClass(score: number): string {
  if (score >= 12) return "text-lime-300";
  if (score <= -12) return "text-rose-300";
  return "text-cyan-300";
}
