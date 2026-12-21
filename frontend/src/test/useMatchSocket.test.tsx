import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useMatchSocket } from "../hooks/useMatchSocket";
import type { WsEvent } from "../types/api";

class MockWebSocket {
  static OPEN = 1;
  static CONNECTING = 0;
  static CLOSED = 3;
  static instances: MockWebSocket[] = [];

  url: string;
  readyState = MockWebSocket.CONNECTING;
  onopen: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  onerror: (() => void) | null = null;
  onclose: (() => void) | null = null;
  sent: string[] = [];

  constructor(url: string) {
    this.url = url;
    MockWebSocket.instances.push(this);
  }

  send(data: string) {
    this.sent.push(data);
  }

  close() {
    this.readyState = MockWebSocket.CLOSED;
    this.onclose?.();
  }

  triggerOpen() {
    this.readyState = MockWebSocket.OPEN;
    this.onopen?.();
  }

  triggerMessage(payload: unknown) {
    this.onmessage?.({ data: JSON.stringify(payload) });
  }
}

describe("useMatchSocket", () => {
  beforeEach(() => {
    MockWebSocket.instances = [];
    vi.useFakeTimers();
    vi.stubGlobal("WebSocket", MockWebSocket);
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("deduplicates replayed events and reconnects with last received seq", () => {
    const received: WsEvent[] = [];
    const { result } = renderHook(() =>
      useMatchSocket({
        matchId: "demo",
        initialSeq: 0,
        onEvent: (ev) => received.push(ev),
      }),
    );

    expect(MockWebSocket.instances).toHaveLength(1);
    const ws1 = MockWebSocket.instances[0];
    expect(ws1.url).toContain("matchId=demo&since=0");

    act(() => {
      ws1.triggerOpen();
      ws1.triggerMessage({ type: "ball", seq: 1 });
      ws1.triggerMessage({ type: "ball", seq: 1 }); // duplicate must be ignored
      ws1.triggerMessage({ type: "ball", seq: 2 });
    });

    expect(result.current.lastSeq).toBe(2);
    expect(received).toHaveLength(2);

    // Simulate drop -> reconnect must request since=2
    act(() => {
      ws1.close();
      vi.advanceTimersByTime(1500);
    });

    expect(MockWebSocket.instances).toHaveLength(2);
    expect(MockWebSocket.instances[1].url).toContain("since=2");
  });
});
