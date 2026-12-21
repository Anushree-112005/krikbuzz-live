import type { BallRecord, ChatMessage, WsCommentaryUpdateEvent } from "../types/api";

/**
 * Pure sequence-aware helpers to merge REST snapshots and WebSocket events
 * without duplicates or out-of-order regressions.
 */
export function mergeBalls(existing: BallRecord[], incoming: BallRecord[]): BallRecord[] {
  const bySeq = new Map<number, BallRecord>();
  for (const ball of existing) {
    bySeq.set(ball.seq, ball);
  }
  for (const ball of incoming) {
    bySeq.set(ball.seq, ball);
  }
  return Array.from(bySeq.values()).sort((a, b) => a.seq - b.seq);
}

export function applyCommentaryUpdate(
  existing: BallRecord[],
  update: WsCommentaryUpdateEvent,
): BallRecord[] {
  let changed = false;
  const next = existing.map((ball) => {
    if (ball.seq === update.ball_seq) {
      changed = true;
      return {
        ...ball,
        commentary: update.commentary,
        commentary_source: update.commentary_source,
      };
    }
    return ball;
  });
  return changed ? next : existing;
}

export function mergeChatMessages(existing: ChatMessage[], incoming: ChatMessage[]): ChatMessage[] {
  const byId = new Map<string, ChatMessage>();
  for (const msg of existing) {
    byId.set(msg.id, msg);
  }
  for (const msg of incoming) {
    byId.set(msg.id, msg);
  }
  return Array.from(byId.values()).sort((a, b) => {
    if (a.seq != null && b.seq != null && a.seq !== b.seq) {
      return a.seq - b.seq;
    }
    const ta = a.created_at ? new Date(a.created_at).getTime() : 0;
    const tb = b.created_at ? new Date(b.created_at).getTime() : 0;
    return ta - tb;
  });
}

export function nextSeqFromBalls(currentSeq: number, balls: BallRecord[]): number {
  let highest = currentSeq;
  for (const ball of balls) {
    if (ball.seq > highest) {
      highest = ball.seq;
    }
  }
  return highest;
}
