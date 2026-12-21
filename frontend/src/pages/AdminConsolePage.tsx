import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Play, RefreshCw, ShieldAlert, ShieldCheck, Zap } from "lucide-react";
import { Navbar } from "../components/layout/Navbar";
import { useAuth } from "../context/AuthContext";
import { api, extractApiError } from "../lib/apiClient";
import { DEFAULT_MATCH_ID } from "../lib/config";
import type { ExtraType, MatchSummary, SimulateRequest } from "../types/api";

export function AdminConsolePage() {
  const { isAuthenticated, isAdmin, isLoading: authLoading } = useAuth();
  const [matches, setMatches] = useState<MatchSummary[]>([]);
  const [selectedMatchId, setSelectedMatchId] = useState<string>(DEFAULT_MATCH_ID);
  const [busy, setBusy] = useState(false);
  const [statusMsg, setStatusMsg] = useState<{ kind: "ok" | "error"; text: string } | null>(null);
  const [overrideRuns, setOverrideRuns] = useState<string>("4");
  const [overrideExtra, setOverrideExtra] = useState<ExtraType>("none");
  const [overrideWicket, setOverrideWicket] = useState(false);

  const loadMatches = useCallback(async () => {
    try {
      const res = await api.listMatches();
      setMatches(res.matches);
    } catch (err) {
      setStatusMsg({ kind: "error", text: extractApiError(err).message });
    }
  }, []);

  useEffect(() => {
    void loadMatches();
  }, [loadMatches]);

  const runSimulation = async (payload: SimulateRequest) => {
    setBusy(true);
    setStatusMsg(null);
    try {
      const res = await api.simulate(selectedMatchId, payload);
      setStatusMsg({
        kind: "ok",
        text: `Action "${res.action}" executed on "${res.matchId}" — status: ${res.status}, seq #${res.latest_seq}.`,
      });
      await loadMatches();
    } catch (err) {
      const info = extractApiError(err);
      setStatusMsg({ kind: "error", text: `HTTP ${info.status || "ERR"}: ${info.message}` });
    } finally {
      setBusy(false);
    }
  };

  if (authLoading) {
    return (
      <div className="min-h-screen flex flex-col">
        <Navbar />
        <main className="mx-auto max-w-4xl flex-1 px-4 py-12 text-center text-sm text-slate-400">
          Verifying session…
        </main>
      </div>
    );
  }

  if (!isAuthenticated || !isAdmin) {
    return (
      <div className="min-h-screen flex flex-col">
        <Navbar />
        <main className="mx-auto flex max-w-lg flex-1 items-center px-4 py-16">
          <div className="stadium-card w-full p-8 text-center">
            <ShieldAlert className="mx-auto h-10 w-10 text-rose-400" />
            <h1 className="mt-3 text-xl font-bold text-white">Admin Access Required</h1>
            <p className="mt-2 text-xs text-slate-400 sm:text-sm">
              Simulation controls are enforced strictly by the FastAPI backend (`POST /api/matches/:id/simulate`).
              Sign in with an administrator account to continue.
            </p>
            <div className="mt-5 flex justify-center gap-3">
              <Link
                to="/login"
                className="rounded-xl bg-lime-400 px-4 py-2 text-xs font-bold text-[#060b14] hover:bg-lime-300"
              >
                Sign In
              </Link>
              <Link
                to="/"
                className="rounded-xl border border-slate-700 px-4 py-2 text-xs font-semibold text-slate-200 hover:bg-slate-800"
              >
                Back to Match Centre
              </Link>
            </div>
          </div>
        </main>
      </div>
    );
  }

  const active = matches.find((m) => m.id === selectedMatchId) ?? null;

  return (
    <div className="min-h-screen flex flex-col">
      <Navbar />

      <main className="mx-auto w-full max-w-5xl flex-1 space-y-6 px-4 py-8 sm:px-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-lime-400/40 bg-lime-400/10 text-lime-300">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-xl font-extrabold text-white">Admin Simulation Console</h1>
              <p className="text-xs text-slate-400">
                Protected by backend RBAC (`require_admin` on `POST /api/matches/:id/simulate`)
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={() => void loadMatches()}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-xs font-semibold text-slate-200 hover:border-slate-500"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh Matches
          </button>
        </div>

        {/* Match selection & live telemetry */}
        <section className="stadium-card p-5 sm:p-6">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            <div>
              <label htmlFor="admin-match-select" className="block text-xs font-semibold text-slate-300">
                Target Match
              </label>
              <select
                id="admin-match-select"
                value={selectedMatchId}
                onChange={(e) => setSelectedMatchId(e.target.value)}
                className="mt-1.5 w-full rounded-xl border border-slate-700 bg-[#060b14] px-3 py-2 text-sm text-white focus:border-lime-400"
              >
                {matches.length === 0 && <option value={DEFAULT_MATCH_ID}>{DEFAULT_MATCH_ID}</option>}
                {matches.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.id} — {m.team_a_short} vs {m.team_b_short} ({m.status})
                  </option>
                ))}
              </select>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-3">
              <p className="text-[11px] uppercase tracking-wider text-slate-400">Status</p>
              <p className="mt-1 font-mono text-sm font-bold text-lime-300 uppercase">
                {active?.status ?? "unknown"}
              </p>
              {active?.score && (
                <p className="mt-0.5 font-mono text-xs text-slate-300 tabular-nums">
                  {active.score.runs}/{active.score.wickets} ({active.score.overs})
                </p>
              )}
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-3">
              <p className="text-[11px] uppercase tracking-wider text-slate-400">Sequence Cursor</p>
              <p className="mt-1 font-mono text-sm font-bold text-cyan-300 tabular-nums">
                #{active?.latest_seq ?? 0}
              </p>
              <p className="mt-0.5 text-[11px] text-slate-400">
                Note: Backend exposes no dedicated simulator-toggle endpoint yet.
              </p>
            </div>
          </div>
        </section>

        {/* Quick simulate controls */}
        <section className="stadium-card p-5 sm:p-6">
          <h2 className="flex items-center gap-2 text-sm font-bold uppercase tracking-wider text-slate-200">
            <Zap className="h-4 w-4 text-lime-400" />
            Trigger Deliveries
          </h2>

          <div className="mt-4 flex flex-wrap gap-3">
            <button
              type="button"
              disabled={busy}
              onClick={() => void runSimulation({ count: 1 })}
              className="inline-flex items-center gap-2 rounded-xl bg-lime-400 px-4 py-2.5 text-xs font-bold text-[#060b14] transition hover:bg-lime-300 disabled:opacity-60"
            >
              <Play className="h-3.5 w-3.5 fill-[#060b14]" />
              Simulate 1 Ball
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => void runSimulation({ count: 6 })}
              className="inline-flex items-center gap-2 rounded-xl border border-cyan-400/40 bg-cyan-400/10 px-4 py-2.5 text-xs font-bold text-cyan-200 transition hover:bg-cyan-400/20 disabled:opacity-60"
            >
              Simulate 6 Balls (Over)
            </button>
          </div>

          {/* Deterministic delivery override */}
          <div className="mt-6 border-t border-slate-800 pt-5">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400">
              Manual Delivery Override
            </h3>
            <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-4">
              <label className="text-xs text-slate-300">
                Runs off bat
                <select
                  value={overrideRuns}
                  onChange={(e) => setOverrideRuns(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-700 bg-[#060b14] px-2.5 py-2 text-xs text-white"
                >
                  {[0, 1, 2, 3, 4, 6].map((r) => (
                    <option key={r} value={r}>
                      {r}
                    </option>
                  ))}
                </select>
              </label>

              <label className="text-xs text-slate-300">
                Extra type
                <select
                  value={overrideExtra}
                  onChange={(e) => setOverrideExtra(e.target.value as ExtraType)}
                  className="mt-1 w-full rounded-lg border border-slate-700 bg-[#060b14] px-2.5 py-2 text-xs text-white"
                >
                  <option value="none">None</option>
                  <option value="wide">Wide</option>
                  <option value="noball">No-Ball</option>
                  <option value="bye">Bye</option>
                  <option value="legbye">Leg-Bye</option>
                </select>
              </label>

              <label className="flex items-center gap-2 pt-5 text-xs text-slate-200">
                <input
                  type="checkbox"
                  checked={overrideWicket}
                  onChange={(e) => setOverrideWicket(e.target.checked)}
                  className="h-4 w-4 rounded border-slate-600 accent-rose-500"
                />
                Wicket
              </label>

              <div className="flex items-end">
                <button
                  type="button"
                  disabled={busy}
                  onClick={() =>
                    void runSimulation({
                      count: 1,
                      runs_off_bat: overrideExtra === "wide" || overrideExtra === "bye" || overrideExtra === "legbye" ? 0 : Number(overrideRuns),
                      extra_type: overrideExtra,
                      extra_runs: overrideExtra === "none" ? 0 : 1,
                      is_wicket: overrideWicket,
                      dismissal_type: overrideWicket ? "caught" : undefined,
                    })
                  }
                  className="w-full rounded-xl border border-slate-700 bg-slate-800 px-3 py-2 text-xs font-bold text-white transition hover:border-lime-400/50 hover:text-lime-200 disabled:opacity-60"
                >
                  Record Override Ball
                </button>
              </div>
            </div>
          </div>

          {statusMsg && (
            <p
              role="alert"
              className={`mt-4 rounded-lg border px-3 py-2 text-xs ${
                statusMsg.kind === "ok"
                  ? "border-lime-400/35 bg-lime-400/10 text-lime-200"
                  : "border-rose-500/35 bg-rose-500/10 text-rose-200"
              }`}
            >
              {statusMsg.text}
            </p>
          )}
        </section>
      </main>
    </div>
  );
}
