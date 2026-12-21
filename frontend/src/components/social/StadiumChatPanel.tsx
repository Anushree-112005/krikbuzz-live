import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { MessageSquare, Send, ShieldAlert, Timer } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { api, extractApiError } from "../../lib/apiClient";
import { formatShortTime } from "../../lib/format";
import type { ChatMessage } from "../../types/api";

interface StadiumChatPanelProps {
  matchId: string;
  messages: ChatMessage[];
  onSentMessage: (message: ChatMessage) => void;
}

const AVATAR_TONES = [
  "from-cyan-400 to-sky-500",
  "from-emerald-400 to-teal-500",
  "from-lime-300 to-emerald-400",
  "from-amber-300 to-orange-400",
  "from-sky-400 to-indigo-500",
];

function avatarToneFor(name: string): string {
  let sum = 0;
  for (let i = 0; i < name.length; i += 1) {
    sum += name.charCodeAt(i);
  }
  return AVATAR_TONES[sum % AVATAR_TONES.length];
}

export function StadiumChatPanel({ matchId, messages, onSentMessage }: StadiumChatPanelProps) {
  const { user, isAuthenticated } = useAuth();
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [cooldown, setCooldown] = useState(0);
  const [notice, setNotice] = useState<string | null>(null);
  const scrollEndRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (cooldown <= 0) return;
    const timer = window.setTimeout(() => setCooldown((c) => Math.max(0, c - 1)), 1000);
    return () => window.clearTimeout(timer);
  }, [cooldown]);

  useEffect(() => {
    scrollEndRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages.length]);

  const handleSend = async (event: FormEvent) => {
    event.preventDefault();
    const cleaned = text.trim();
    if (!cleaned || sending || cooldown > 0) return;

    setNotice(null);
    setSending(true);
    try {
      const sent = await api.sendChatMessage(matchId, cleaned);
      onSentMessage(sent);
      setText("");
    } catch (error) {
      const info = extractApiError(error);
      if (info.status === 429) {
        const wait = info.retryAfterSeconds ?? 5;
        setCooldown(wait);
        setNotice(`Rate limit reached (5 msgs / 10s). Cooldown: ${wait}s.`);
      } else if (info.status === 422) {
        setNotice(`Moderation blocked: ${info.message}`);
      } else {
        setNotice(info.message);
      }
    } finally {
      setSending(false);
    }
  };

  return (
    <section
      className="card-social flex h-[480px] flex-col overflow-hidden"
      aria-label="Stadium Social fan chat"
    >
      <div className="flex items-center justify-between border-b border-sky-400/25 bg-[#0a2138]/65 px-4 py-3.5 sm:px-5">
        <div className="flex items-center gap-2.5">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-cyan-300/45 bg-cyan-400/15 text-cyan-200">
            <MessageSquare className="h-4 w-4" />
          </span>
          <div>
            <h2 className="text-base font-extrabold leading-tight text-[#f8faf4]">Stadium Social</h2>
            <p className="text-[10px] font-semibold uppercase tracking-wider text-cyan-200/75">
              5 msgs / 10s • Live Moderated
            </p>
          </div>
        </div>
      </div>

      <div className="stadium-scroll flex-1 space-y-2.5 overflow-y-auto px-4 py-3.5 sm:px-5">
        {messages.length === 0 ? (
          <p className="flex h-full items-center justify-center text-center text-xs text-cyan-100/60">
            Quiet stands so far — drop the first cheer for the match!
          </p>
        ) : (
          messages.map((msg) => {
            const isMine = user?.id === msg.user_id;
            const initial = (msg.user_name.trim()[0] ?? "F").toUpperCase();
            return (
              <div
                key={msg.id}
                className={`flex items-start gap-2.5 ${isMine ? "flex-row-reverse" : ""}`}
              >
                <span
                  aria-hidden="true"
                  className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-gradient-to-br text-[11px] font-extrabold text-[#061322] shadow-sm ${avatarToneFor(
                    msg.user_name,
                  )}`}
                >
                  {initial}
                </span>
                <div
                  className={`max-w-[82%] rounded-2xl border px-3 py-2 text-xs shadow-sm ${
                    isMine
                      ? "rounded-tr-sm border-lime-300/40 bg-lime-400/15 text-[#f8faf4]"
                      : "rounded-tl-sm border-sky-300/25 bg-[#081c31]/90 text-slate-100"
                  }`}
                >
                  <div className="flex items-center justify-between gap-3">
                    <span className={`font-bold ${isMine ? "text-lime-200" : "text-cyan-200"}`}>
                      {msg.user_name}
                    </span>
                    <span className="font-mono text-[10px] text-slate-400">
                      {formatShortTime(msg.created_at)}
                    </span>
                  </div>
                  <p className="mt-0.5 break-words leading-relaxed">{msg.text}</p>
                </div>
              </div>
            );
          })
        )}
        <div ref={scrollEndRef} />
      </div>

      <div className="border-t border-sky-400/25 bg-[#07182b]/85 p-3 sm:px-4">
        {notice && (
          <div
            role="alert"
            className="mb-2 flex items-start gap-2 rounded-lg border border-rose-400/45 bg-rose-500/15 px-3 py-2 text-xs font-medium text-rose-100"
          >
            {cooldown > 0 ? (
              <Timer className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-300" />
            ) : (
              <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-rose-300" />
            )}
            <span>{notice}</span>
          </div>
        )}

        {!isAuthenticated ? (
          <p className="py-1.5 text-center text-xs text-slate-300">
            <Link to="/login" className="font-bold text-lime-300 hover:underline">
              Sign in
            </Link>{" "}
            to join live moderated fan chat.
          </p>
        ) : (
          <form onSubmit={handleSend} className="flex items-center gap-2">
            <label htmlFor="stadium-chat-input" className="sr-only">
              Chat message
            </label>
            <input
              id="stadium-chat-input"
              type="text"
              maxLength={500}
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder={cooldown > 0 ? `Cooldown (${cooldown}s)…` : `Chat as ${user?.name}…`}
              disabled={cooldown > 0}
              className="flex-1 rounded-xl border border-slate-600/80 bg-[#061322] px-3.5 py-2 text-xs text-[#f8faf4] placeholder-slate-400 focus:border-lime-300 disabled:opacity-60 sm:text-sm"
            />
            <button
              type="submit"
              disabled={sending || cooldown > 0 || !text.trim()}
              aria-label="Send chat message"
              className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-lime-300 to-emerald-400 text-[#061322] shadow-md shadow-lime-400/20 transition hover:brightness-110 disabled:cursor-not-allowed disabled:bg-slate-800 disabled:bg-none disabled:text-slate-500 disabled:shadow-none"
            >
              {cooldown > 0 ? (
                <span className="font-mono text-xs font-extrabold">{cooldown}</span>
              ) : (
                <Send className="h-4 w-4" />
              )}
            </button>
          </form>
        )}
      </div>
    </section>
  );
}
