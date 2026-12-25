import { useState, type FormEvent } from "react";
import { Bot, ChevronDown, ChevronUp, Database, Send, Sparkles } from "lucide-react";
import { api, extractApiError } from "../../lib/apiClient";
import type { AskMatchResponse } from "../../types/api";

interface AskMatchPanelProps {
  matchId: string;
  target?: number | null;
  battingTeam?: string | null;
}

interface QaItem {
  question: string;
  response: AskMatchResponse;
}

export function AskMatchPanel({ matchId, target = null, battingTeam = null }: AskMatchPanelProps) {
  const suggestedQuestions = [
    target !== null ? "What is the required run rate?" : "What is the current run rate?",
    battingTeam ? `Who is the top scorer for ${battingTeam}?` : "Who is the top scorer so far?",
    "What does MatchPulse momentum show?",
    "How many extras have been conceded?",
  ];
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [items, setItems] = useState<QaItem[]>([]);
  const [expandedFactsIdx, setExpandedFactsIdx] = useState<number | null>(null);

  const ask = async (qText: string) => {
    const cleaned = qText.trim();
    if (cleaned.length < 2 || loading) return;
    setError(null);
    setLoading(true);
    try {
      const response = await api.askMatch(matchId, cleaned);
      setItems((prev) => [{ question: cleaned, response }, ...prev].slice(0, 6));
      setQuestion("");
    } catch (err) {
      setError(extractApiError(err).message);
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    void ask(question);
  };

  return (
    <section className="card-askai p-5 sm:p-6" aria-label="Ask the Match AI">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-cyan-300 via-teal-400 to-emerald-400 text-[#061322] shadow-lg shadow-cyan-400/25">
            <Bot className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-lg font-extrabold leading-tight text-[#f8faf4]">Ask the Match</h2>
            <p className="text-xs text-teal-100/75">
              Tactical Q&amp;A strictly grounded in stored PostgreSQL match records
            </p>
          </div>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded-full border border-teal-300/40 bg-teal-400/15 px-3 py-1 text-[10px] font-bold uppercase tracking-wider text-teal-100">
          <Database className="h-3 w-3 text-cyan-300" />
          Grounded AI
        </span>
      </div>

      {/* Suggested prompts */}
      <div className="mt-4 flex flex-wrap gap-2">
        {suggestedQuestions.map((q) => (
          <button
            key={q}
            type="button"
            disabled={loading}
            onClick={() => void ask(q)}
            className="rounded-full border border-cyan-300/30 bg-[#071c2e]/85 px-3.5 py-1.5 text-xs font-semibold text-cyan-100 transition hover:border-lime-300/60 hover:bg-emerald-500/15 hover:text-lime-200 disabled:opacity-50"
          >
            {q}
          </button>
        ))}
      </div>

      {/* Input */}
      <form onSubmit={handleSubmit} className="mt-3.5 flex gap-2">
        <label htmlFor="ask-match-input" className="sr-only">
          Ask a question about this match
        </label>
        <input
          id="ask-match-input"
          type="text"
          maxLength={400}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask about score, CRR, top scorer, extras, MatchPulse…"
          className="flex-1 rounded-xl border border-teal-300/35 bg-[#061524] px-3.5 py-2.5 text-xs text-[#f8faf4] placeholder-slate-400 focus:border-cyan-300 sm:text-sm"
        />
        <button
          type="submit"
          disabled={loading || question.trim().length < 2}
          className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-cyan-300 to-teal-400 px-4 py-2.5 text-xs font-extrabold text-[#061322] shadow-lg shadow-cyan-400/20 transition hover:brightness-110 disabled:cursor-not-allowed disabled:bg-slate-800 disabled:bg-none disabled:text-slate-500 disabled:shadow-none sm:text-sm"
        >
          <Send className="h-3.5 w-3.5" />
          {loading ? "Thinking…" : "Ask"}
        </button>
      </form>

      {error && (
        <p
          role="alert"
          className="mt-3 rounded-lg border border-rose-400/45 bg-rose-500/15 px-3 py-2 text-xs text-rose-100"
        >
          {error}
        </p>
      )}

      {/* Answers */}
      <div className="mt-4 space-y-3">
        {items.length === 0 ? (
          <p className="rounded-xl border border-dashed border-teal-400/30 bg-[#061828]/50 py-5 text-center text-xs text-teal-100/60">
            Select a prompt or ask anything above to inspect grounded match answers with cited facts.
          </p>
        ) : (
          items.map((item, idx) => {
            const facts = item.response.grounded_facts;
            const isExpanded = expandedFactsIdx === idx;
            return (
              <div
                key={`${idx}-${item.question}`}
                className="rounded-xl border border-cyan-300/25 bg-[#071829]/85 p-4 text-xs shadow-md"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="font-bold text-[#f8faf4]">{item.question}</p>
                  <span
                    className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider ${
                      item.response.used_fallback
                        ? "border-slate-500/60 bg-slate-800/90 text-slate-200"
                        : "border-cyan-300/50 bg-cyan-400/15 text-cyan-100"
                    }`}
                  >
                    <Sparkles className="h-2.5 w-2.5" />
                    {item.response.used_fallback
                      ? "Fallback (Grounded)"
                      : `${item.response.provider} AI`}
                  </span>
                </div>
                <p className="mt-2 text-sm leading-relaxed text-slate-100">
                  {item.response.answer}
                </p>

                <button
                  type="button"
                  onClick={() => setExpandedFactsIdx(isExpanded ? null : idx)}
                  className="mt-2.5 inline-flex items-center gap-1 text-[11px] font-bold text-cyan-300 hover:text-lime-200"
                >
                  {isExpanded ? (
                    <ChevronUp className="h-3.5 w-3.5" />
                  ) : (
                    <ChevronDown className="h-3.5 w-3.5" />
                  )}
                  {isExpanded ? "Hide grounded facts" : "View grounded facts"}
                </button>

                {isExpanded && (
                  <pre className="stadium-scroll mt-2 max-h-40 overflow-auto rounded-lg border border-teal-400/25 bg-[#05111e] p-3 font-mono text-[10px] text-cyan-100">
                    {JSON.stringify(
                      {
                        score: `${String(facts.runs ?? 0)}/${String(facts.wickets ?? 0)} (${String(facts.overs ?? "0.0")})`,
                        crr: facts.crr,
                        rrr: facts.rrr,
                        target: facts.target,
                        status: facts.status,
                        total_deliveries_recorded: facts.total_deliveries_recorded,
                      },
                      null,
                      2,
                    )}
                  </pre>
                )}
              </div>
            );
          })
        )}
      </div>
    </section>
  );
}
