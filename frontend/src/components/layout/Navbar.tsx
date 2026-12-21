import { Link, useLocation } from "react-router-dom";
import { LogOut, ShieldCheck, User as UserIcon, Zap } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import type { SocketConnectionState } from "../../hooks/useMatchSocket";
import { StatusBadge } from "./StatusBadge";

interface NavbarProps {
  wsStatus?: SocketConnectionState;
  lastSeq?: number;
  isStale?: boolean;
}

export function Navbar({ wsStatus, lastSeq = 0, isStale = false }: NavbarProps) {
  const { user, isAuthenticated, isAdmin, logout } = useAuth();
  const location = useLocation();

  return (
    <header className="sticky top-0 z-40 border-b border-emerald-400/25 bg-[#071527]/68 shadow-lg shadow-black/30 backdrop-blur-md">
      {/* Subtle stadium light rim along top edge */}
      <div
        aria-hidden="true"
        className="h-[2px] w-full bg-gradient-to-r from-cyan-400/0 via-lime-400/70 to-emerald-400/0"
      />
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
        <Link to="/" className="flex items-center gap-3 group">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-lime-300 via-emerald-400 to-cyan-400 text-[#061322] shadow-lg shadow-emerald-400/25 ring-1 ring-white/25 transition-transform duration-200 group-hover:scale-105">
            <Zap className="h-5 w-5 fill-[#061322]" />
          </div>
          <div className="leading-tight">
            <div className="flex items-baseline gap-2">
              <span className="text-base font-extrabold tracking-tight text-[#f8faf4] sm:text-lg">
                Krikbuzz <span className="text-lime-300">Live</span>
              </span>
              <span className="hidden rounded-full border border-cyan-400/40 bg-cyan-400/15 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-cyan-200 sm:inline">
                MatchPulse
              </span>
            </div>
            <p className="text-[11px] font-medium text-emerald-200/75">
              Beyond the Score. Inside the Game.
            </p>
          </div>
        </Link>

        <nav className="flex items-center gap-2 sm:gap-3" aria-label="Primary navigation">
          {wsStatus && <StatusBadge status={wsStatus} lastSeq={lastSeq} isStale={isStale} />}

          <Link
            to="/"
            className={`whitespace-nowrap rounded-lg px-2.5 py-1 text-[11px] font-semibold transition-all sm:px-3 sm:py-1.5 sm:text-sm ${
              location.pathname === "/" || location.pathname.startsWith("/matches/")
                ? "border border-emerald-400/35 bg-emerald-500/15 text-[#f8faf4] shadow-inner shadow-emerald-400/10"
                : "border border-transparent text-slate-300 hover:bg-white/10 hover:text-white"
            }`}
          >
            Match Centre
          </Link>

          {isAdmin && (
            <Link
              to="/admin"
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-all sm:text-sm ${
                location.pathname === "/admin"
                  ? "border border-lime-400/50 bg-lime-400/20 text-lime-200 shadow-md shadow-lime-400/15"
                  : "border border-transparent text-lime-300 hover:bg-lime-400/12"
              }`}
            >
              <ShieldCheck className="h-4 w-4" />
              Admin Console
            </Link>
          )}

          {isAuthenticated && user ? (
            <div className="flex items-center gap-2 border-l border-slate-600/50 pl-2 sm:pl-3">
              <div className="hidden text-right sm:block">
                <p className="text-xs font-semibold leading-none text-[#f8faf4]">{user.name}</p>
                <p className="mt-0.5 text-[10px] font-semibold uppercase tracking-wider text-cyan-300">
                  {user.role}
                </p>
              </div>
              <span
                className="flex h-8 w-8 items-center justify-center rounded-full border border-emerald-400/40 bg-emerald-900/50 text-emerald-100 sm:hidden"
                aria-label={user.name}
              >
                <UserIcon className="h-4 w-4" />
              </span>
              <button
                type="button"
                onClick={logout}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-600/70 bg-slate-900/70 px-2.5 py-1.5 text-xs font-semibold text-slate-200 transition hover:border-rose-400/60 hover:bg-rose-500/15 hover:text-rose-200"
                aria-label="Log out"
              >
                <LogOut className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Logout</span>
              </button>
            </div>
          ) : (
            <div className="flex items-center gap-2 border-l border-slate-600/50 pl-2 sm:pl-3">
              <Link
                to="/login"
                className="rounded-lg border border-slate-600/60 px-3 py-1.5 text-xs font-semibold text-[#f8faf4] transition hover:border-cyan-400/50 hover:bg-white/10 sm:text-sm"
              >
                Sign In
              </Link>
              <Link
                to="/register"
                className="rounded-lg bg-gradient-to-r from-lime-300 to-emerald-400 px-3.5 py-1.5 text-xs font-extrabold text-[#061322] shadow-md shadow-lime-400/20 transition hover:brightness-110 sm:text-sm"
              >
                Join Arena
              </Link>
            </div>
          )}
        </nav>
      </div>
    </header>
  );
}
