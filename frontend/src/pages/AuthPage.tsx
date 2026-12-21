import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Lock, Mail, User as UserIcon, Zap } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { extractApiError } from "../lib/apiClient";
import { Navbar } from "../components/layout/Navbar";

interface AuthPageProps {
  mode: "login" | "register";
}

export function AuthPage({ mode }: AuthPageProps) {
  const { login, signup } = useAuth();
  const navigate = useNavigate();

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const isRegister = mode === "register";

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      if (isRegister) {
        await signup(name.trim(), email.trim(), password);
      } else {
        await login(email.trim(), password);
      }
      navigate("/");
    } catch (err) {
      setError(extractApiError(err).message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col">
      <Navbar />

      <main className="mx-auto flex w-full max-w-md flex-1 items-center justify-center px-4 py-12">
        <div className="stadium-card w-full p-6 sm:p-8">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-lime-400 to-cyan-400 text-[#060b14]">
              <Zap className="h-5 w-5 fill-[#060b14]" />
            </div>
            <div>
              <h1 className="text-xl font-extrabold text-white">
                {isRegister ? "Join the Arena" : "Welcome Back"}
              </h1>
              <p className="text-xs text-slate-400">
                {isRegister
                  ? "Create a fan account for PredictX & live chat"
                  : "Sign in to your Krikbuzz Live account"}
              </p>
            </div>
          </div>

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            {isRegister && (
              <div>
                <label htmlFor="auth-name" className="block text-xs font-semibold text-slate-300">
                  Display Name
                </label>
                <div className="relative mt-1.5">
                  <UserIcon className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
                  <input
                    id="auth-name"
                    type="text"
                    required
                    minLength={1}
                    maxLength={120}
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="Priya Sharma"
                    className="w-full rounded-xl border border-slate-700 bg-[#060b14] py-2 pl-9 pr-3 text-sm text-white placeholder-slate-500 focus:border-lime-400"
                  />
                </div>
              </div>
            )}

            <div>
              <label htmlFor="auth-email" className="block text-xs font-semibold text-slate-300">
                Email Address
              </label>
              <div className="relative mt-1.5">
                <Mail className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
                <input
                  id="auth-email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="fan@example.com"
                  className="w-full rounded-xl border border-slate-700 bg-[#060b14] py-2 pl-9 pr-3 text-sm text-white placeholder-slate-500 focus:border-lime-400"
                />
              </div>
            </div>

            <div>
              <label htmlFor="auth-password" className="block text-xs font-semibold text-slate-300">
                Password
              </label>
              <div className="relative mt-1.5">
                <Lock className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
                <input
                  id="auth-password"
                  type="password"
                  required
                  minLength={isRegister ? 8 : 1}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder={isRegister ? "At least 8 characters" : "Enter password"}
                  className="w-full rounded-xl border border-slate-700 bg-[#060b14] py-2 pl-9 pr-3 text-sm text-white placeholder-slate-500 focus:border-lime-400"
                />
              </div>
            </div>

            {error && (
              <p
                role="alert"
                className="rounded-lg border border-rose-500/35 bg-rose-500/10 px-3 py-2 text-xs text-rose-200"
              >
                {error}
              </p>
            )}

            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-xl bg-lime-400 py-2.5 text-sm font-bold text-[#060b14] transition hover:bg-lime-300 disabled:opacity-60"
            >
              {submitting
                ? "Please wait…"
                : isRegister
                  ? "Create Fan Account"
                  : "Sign In"}
            </button>
          </form>

          <p className="mt-5 text-center text-xs text-slate-400">
            {isRegister ? (
              <>
                Already have an account?{" "}
                <Link to="/login" className="font-semibold text-lime-300 hover:underline">
                  Sign In
                </Link>
              </>
            ) : (
              <>
                New to Krikbuzz Live?{" "}
                <Link to="/register" className="font-semibold text-lime-300 hover:underline">
                  Join Arena
                </Link>
              </>
            )}
          </p>
        </div>
      </main>
    </div>
  );
}
