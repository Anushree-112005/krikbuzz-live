import { useEffect, useRef, useState } from "react";
import { WS_BASE_URL } from "../lib/config";
import type { WsEvent } from "../types/api";

export type SocketConnectionState = "connecting" | "live" | "reconnecting" | "offline" | "error";

interface UseMatchSocketOptions {
  matchId: string;
  enabled?: boolean;
  initialSeq?: number;
  onEvent: (event: WsEvent) => void;
}

interface UseMatchSocketResult {
  status: SocketConnectionState;
  lastSeq: number;
  lastMessageAt: number | null;
  reconnectAttempt: number;
  isStale: boolean;
}

const HEARTBEAT_INTERVAL_MS = 20000;
const STALE_THRESHOLD_MS = 45000;

export function useMatchSocket({
  matchId,
  enabled = true,
  initialSeq = 0,
  onEvent,
}: UseMatchSocketOptions): UseMatchSocketResult {
  const [status, setStatus] = useState<SocketConnectionState>(enabled ? "connecting" : "offline");
  const [lastSeq, setLastSeq] = useState<number>(initialSeq);
  const [lastMessageAt, setLastMessageAt] = useState<number | null>(null);
  const [reconnectAttempt, setReconnectAttempt] = useState<number>(0);
  const [isStale, setIsStale] = useState<boolean>(false);

  const onEventRef = useRef(onEvent);
  const lastSeqRef = useRef<number>(initialSeq);
  onEventRef.current = onEvent;

  useEffect(() => {
    if (initialSeq > lastSeqRef.current) {
      lastSeqRef.current = initialSeq;
      setLastSeq(initialSeq);
    }
  }, [initialSeq]);

  // Reset cursor when switching matches.
  useEffect(() => {
    lastSeqRef.current = initialSeq;
    setLastSeq(initialSeq);
    setLastMessageAt(null);
    setIsStale(false);
    setReconnectAttempt(0);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [matchId]);

  useEffect(() => {
    if (!enabled || !matchId) {
      setStatus("offline");
      return;
    }

    let disposed = false;
    let socket: WebSocket | null = null;
    let reconnectTimer: number | null = null;
    let heartbeatTimer: number | null = null;
    let staleTimer: number | null = null;
    let attempt = 0;

    const clearTimers = () => {
      if (reconnectTimer !== null) {
        window.clearTimeout(reconnectTimer);
        reconnectTimer = null;
      }
      if (heartbeatTimer !== null) {
        window.clearInterval(heartbeatTimer);
        heartbeatTimer = null;
      }
      if (staleTimer !== null) {
        window.clearInterval(staleTimer);
        staleTimer = null;
      }
    };

    const connect = () => {
      if (disposed) return;
      setStatus(attempt === 0 ? "connecting" : "reconnecting");

      const url = `${WS_BASE_URL}/ws?matchId=${encodeURIComponent(matchId)}&since=${lastSeqRef.current}`;
      try {
        socket = new WebSocket(url);
      } catch {
        setStatus("error");
        scheduleReconnect();
        return;
      }

      socket.onopen = () => {
        if (disposed) {
          socket?.close();
          return;
        }
        attempt = 0;
        setReconnectAttempt(0);
        setStatus("live");
        setIsStale(false);
        setLastMessageAt(Date.now());

        heartbeatTimer = window.setInterval(() => {
          if (socket && socket.readyState === WebSocket.OPEN) {
            socket.send(JSON.stringify({ type: "ping" }));
          }
        }, HEARTBEAT_INTERVAL_MS);

        staleTimer = window.setInterval(() => {
          setLastMessageAt((prev) => {
            if (prev !== null && Date.now() - prev > STALE_THRESHOLD_MS) {
              setIsStale(true);
            }
            return prev;
          });
        }, 5000);
      };

      socket.onmessage = (msgEvent) => {
        if (disposed) return;
        setLastMessageAt(Date.now());
        setIsStale(false);

        let parsed: WsEvent;
        try {
          parsed = JSON.parse(String(msgEvent.data)) as WsEvent;
        } catch {
          return;
        }

        if (parsed.type === "pong") return;
        if (parsed.type === "error") {
          setStatus("error");
          return;
        }

        // Strict sequence deduplication on reconnect/replay.
        if ("seq" in parsed && typeof parsed.seq === "number") {
          if (parsed.seq <= lastSeqRef.current) {
            return;
          }
          lastSeqRef.current = parsed.seq;
          setLastSeq(parsed.seq);
        }

        onEventRef.current(parsed);
      };

      socket.onerror = () => {
        if (!disposed) {
          setStatus("reconnecting");
        }
      };

      socket.onclose = () => {
        clearTimers();
        if (disposed) return;
        scheduleReconnect();
      };
    };

    const scheduleReconnect = () => {
      if (disposed) return;
      attempt += 1;
      setReconnectAttempt(attempt);
      setStatus("reconnecting");
      const baseDelay = Math.min(12000, 800 * Math.pow(1.65, attempt - 1));
      const jitter = Math.floor(Math.random() * 400);
      reconnectTimer = window.setTimeout(connect, baseDelay + jitter);
    };

    connect();

    return () => {
      disposed = true;
      clearTimers();
      if (socket && (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING)) {
        socket.close();
      }
    };
  }, [matchId, enabled]);

  return { status, lastSeq, lastMessageAt, reconnectAttempt, isStale };
}
