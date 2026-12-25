import { useCallback, useEffect, useRef, useState } from "react";
import { useParams } from "react-router-dom";
import { AlertCircle, RefreshCw } from "lucide-react";
import { Navbar } from "../components/layout/Navbar";
import { LiveBroadcastTicker } from "../components/layout/LiveBroadcastTicker";
import { DeliveryStinger } from "../components/layout/DeliveryStinger";
import { TiltSurface } from "../components/layout/TiltSurface";
import { ScoreHero } from "../components/scoreboard/ScoreHero";
import { ScorecardTabs } from "../components/scoreboard/ScorecardTabs";
import { MatchPulsePanel } from "../components/matchpulse/MatchPulsePanel";
import { BallVisionFeed } from "../components/ballvision/BallVisionFeed";
import { PredictXPanel } from "../components/predictx/PredictXPanel";
import { StadiumChatPanel } from "../components/social/StadiumChatPanel";
import { AskMatchPanel } from "../components/ai/AskMatchPanel";
import { useMatchSocket } from "../hooks/useMatchSocket";
import { api, extractApiError } from "../lib/apiClient";
import { DEFAULT_MATCH_ID } from "../lib/config";
import {
  applyCommentaryUpdate,
  mergeBalls,
  mergeChatMessages,
  nextSeqFromBalls,
} from "../lib/matchSync";
import type {
  BallRecord,
  ChatMessage,
  MatchAnalyticsResponse,
  MatchSummary,
  WsEvent,
} from "../types/api";

export function MatchCentrePage() {
  const { matchId: routeMatchId } = useParams();
  const matchId = routeMatchId || DEFAULT_MATCH_ID;

  const [matches, setMatches] = useState<MatchSummary[]>([]);
  const [analytics, setAnalytics] = useState<MatchAnalyticsResponse | null>(null);
  const [balls, setBalls] = useState<BallRecord[]>([]);
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([]);
  const [initialSeq, setInitialSeq] = useState<number>(0);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [scoringVersion, setScoringVersion] = useState<number>(0);
  const [lifecycleBanner, setLifecycleBanner] = useState<string | null>(null);
  const [stingerBall, setStingerBall] = useState<BallRecord | null>(null);

  const analyticsRefreshTimer = useRef<number | null>(null);
  const stingerTimer = useRef<number | null>(null);
  const bootstrapSeqRef = useRef<number>(0);

  const loadBootstrap = useCallback(async () => {
    setError(null);
    setLoading(true);
    try {
      const [matchesRes, analyticsRes, ballsRes, chatRes] = await Promise.all([
        api.listMatches(),
        api.getMatchAnalytics(matchId),
        api.getMatchBalls(matchId, 0),
        api.getChatHistory(matchId, 60),
      ]);
      setMatches(matchesRes.matches);
      setAnalytics(analyticsRes);
      const sortedBalls = mergeBalls([], ballsRes.balls);
      setBalls(sortedBalls);
      setChatMessages(mergeChatMessages([], chatRes.messages));
      const highest = Math.max(analyticsRes.latest_seq, nextSeqFromBalls(0, sortedBalls));
      bootstrapSeqRef.current = highest;
      setInitialSeq(highest);
    } catch (err) {
      setError(extractApiError(err).message);
    } finally {
      setLoading(false);
    }
  }, [matchId]);

  useEffect(() => {
    void loadBootstrap();
    return () => {
      if (analyticsRefreshTimer.current !== null) {
        window.clearTimeout(analyticsRefreshTimer.current);
      }
      if (stingerTimer.current !== null) {
        window.clearTimeout(stingerTimer.current);
      }
    };
  }, [loadBootstrap]);

  const scheduleAnalyticsRefresh = useCallback(() => {
    if (analyticsRefreshTimer.current !== null) {
      window.clearTimeout(analyticsRefreshTimer.current);
    }
    analyticsRefreshTimer.current = window.setTimeout(() => {
      api
        .getMatchAnalytics(matchId)
        .then((fresh) => setAnalytics(fresh))
        .catch(() => {
          // Retain current state on transient failure.
        });
    }, 250);
  }, [matchId]);

  const handleWsEvent = useCallback(
    (event: WsEvent) => {
      if (event.type === "ball") {
        setBalls((prev) => mergeBalls(prev, [event]));
        scheduleAnalyticsRefresh();
        // Trigger broadcast stinger ONLY for real live balls arriving after initial bootstrap
        if (
          event.seq > bootstrapSeqRef.current &&
          (event.is_wicket || event.runs_off_bat === 6 || event.runs_off_bat === 4)
        ) {
          setStingerBall(event);
          if (stingerTimer.current !== null) {
            window.clearTimeout(stingerTimer.current);
          }
          stingerTimer.current = window.setTimeout(() => setStingerBall(null), 2600);
        }
        return;
      }
      if (event.type === "commentary_update") {
        setBalls((prev) => applyCommentaryUpdate(prev, event));
        return;
      }
      if (event.type === "chat") {
        const msg: ChatMessage = {
          id: event.id,
          match_id: event.match_id,
          user_id: event.user_id,
          user_name: event.user_name,
          text: event.text,
          moderation_source: event.moderation_source,
          created_at: event.created_at,
          seq: event.seq,
        };
        setChatMessages((prev) => mergeChatMessages(prev, [msg]));
        return;
      }
      if (event.type === "prediction_scored") {
        setScoringVersion((v) => v + 1);
        setLifecycleBanner(`Over ${event.over} scored (${event.actual_runs} runs) — leaderboard updated.`);
        window.setTimeout(() => setLifecycleBanner(null), 5000);
        return;
      }
      if (event.type === "match_status") {
        if (event.message) {
          setLifecycleBanner(event.message);
        }
        scheduleAnalyticsRefresh();
        api.listMatches().then((res) => setMatches(res.matches)).catch(() => {});
        return;
      }
      if (event.type === "match_reset") {
        setBalls([]);
        setLifecycleBanner(event.message || "New live demo cycle started.");
        scheduleAnalyticsRefresh();
        api.listMatches().then((res) => setMatches(res.matches)).catch(() => {});
        window.setTimeout(() => setLifecycleBanner(null), 5000);
      }
    },
    [scheduleAnalyticsRefresh],
  );

  const socket = useMatchSocket({
    matchId,
    enabled: !error,
    initialSeq,
    onEvent: handleWsEvent,
  });

  const activeMatch = matches.find((m) => m.id === matchId) ?? null;

  return (
    <div className="min-h-screen flex flex-col">
      <Navbar wsStatus={socket.status} lastSeq={socket.lastSeq} isStale={socket.isStale} />
      <DeliveryStinger ball={stingerBall} />

      <main className="mx-auto w-full max-w-7xl flex-1 space-y-5 px-4 py-5 sm:px-6">
        {lifecycleBanner && (
          <div
            role="status"
            aria-live="polite"
            className="rounded-xl border border-lime-300/45 bg-gradient-to-r from-lime-400/15 via-emerald-500/12 to-cyan-400/12 px-4 py-3 text-xs font-bold text-lime-100 shadow-lg shadow-emerald-900/20 sm:text-sm"
          >
            {lifecycleBanner}
          </div>
        )}

        {error ? (
          <div className="stadium-card flex flex-col items-center justify-center gap-3 p-10 text-center">
            <AlertCircle className="h-8 w-8 text-rose-400" />
            <h1 className="text-lg font-bold text-white">Could not load match centre</h1>
            <p className="max-w-md text-xs text-slate-400 sm:text-sm">{error}</p>
            <button
              type="button"
              onClick={() => void loadBootstrap()}
              className="mt-2 inline-flex items-center gap-1.5 rounded-xl bg-lime-400 px-4 py-2 text-xs font-bold text-[#060b14] transition hover:bg-lime-300"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Retry Connection
            </button>
          </div>
        ) : (
          <>
            <LiveBroadcastTicker match={activeMatch} analytics={analytics} balls={balls} />
            <TiltSurface maxTilt={4.5} className="rounded-[1.25rem]">
              <ScoreHero match={activeMatch} analytics={analytics} />
            </TiltSurface>

            {/* Main 12-column responsive stadium workspace */}
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
              <div className="space-y-6 lg:col-span-8">
                <TiltSurface maxTilt={3.2} className="rounded-2xl">
                  <MatchPulsePanel analytics={analytics} />
                </TiltSurface>
                <TiltSurface maxTilt={2.6} className="rounded-2xl">
                  <AskMatchPanel
                    matchId={matchId}
                    target={analytics?.target ?? activeMatch?.target ?? null}
                    battingTeam={analytics?.batting_team ?? null}
                  />
                </TiltSurface>
                <ScorecardTabs analytics={analytics} />
              </div>

              <div className="space-y-6 lg:col-span-4">
                <BallVisionFeed balls={balls} isLoading={loading} />
                <TiltSurface maxTilt={2.8} className="rounded-2xl">
                  <PredictXPanel
                    matchId={matchId}
                    match={activeMatch}
                    analytics={analytics}
                    balls={balls}
                    scoringVersion={scoringVersion}
                  />
                </TiltSurface>
                <StadiumChatPanel
                  matchId={matchId}
                  messages={chatMessages}
                  onSentMessage={(msg) => setChatMessages((prev) => mergeChatMessages(prev, [msg]))}
                />
              </div>
            </div>
          </>
        )}
      </main>

      <footer className="mt-10 border-t border-emerald-400/25 bg-[#061322]/55 py-6 text-center text-xs text-emerald-100/80 backdrop-blur-sm">
        <span className="font-bold text-[#f8faf4]">Krikbuzz Live</span> — The MatchPulse Experience •{" "}
        <span className="text-cyan-300/80">Beyond the Score. Inside the Game.</span>
      </footer>
    </div>
  );
}
