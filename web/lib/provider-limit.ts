/**
 * The provider's rate limit or quota (rev 3), as René's chat reads it: the `limit` a failed turn's `error` event and
 * its thread entry carry (api/app/core/llm/limits.py `limit_view`), and the rules of the notice docked on top of the
 * composer (chat/limit-notice.tsx). Pure: no React, no fetch, no runtime import, so `provider-limit.test.ts` runs it
 * under Node.
 *
 * The notice is read again from the thread: the thread's last turn ended on an error with a limit (no message sent
 * since, no turn closed after it), and its `until` is ahead, or just passed. No storage of its own: a reload finds it
 * where the stream left it. A minute's limit counts down, then offers « Réessayer » for a short while and goes by
 * itself; a day's lasts until the provider resets (midnight Pacific, said in the PO's own time); an unnamed one says
 * « in a moment », offers « Réessayer » at once and goes after its minute. A busy provider (`busy`: its capacity, a
 * 503 « high demand », not the PO's quota) is said apart, offers « Réessayer » at once and goes after its minute or on
 * the next turn. Send waits only for a day's limit on the very model the chat would answer on: switching model is the
 * way out.
 */

/** `busy`: the provider out of capacity (a 503 « high demand »), not the PO's quota. */
export type LimitKind = "minute" | "day" | "unknown" | "busy";

/** `limit_view`: who, which model, which kind, the wait it named (seconds) and until when (ISO, absolute). */
export type ProviderLimitView = {
  provider: string;
  label: string;
  model: string;
  kind: LimitKind;
  retry_after: number | null;
  until: string;
};

/** What the thread's entries are to these rules: their kind, their turn, and an error's limit. */
type Entry = { kind: string; turn: number; limit?: unknown; question?: string | null };

/** The notice now: the limit, the seconds left, whether « Réessayer » shows, and its question to send again. */
export type LimitNotice = {
  limit: ProviderLimitView;
  /** Whole seconds until `until`, never below 0. */
  left: number;
  /** The wait is over (a minute's countdown ended), unknown, or the provider was only busy: the PO may try again now. */
  canRetry: boolean;
  /** The error entry's turn: what the PO's × hides. */
  turn: number;
  /** The failed turn's question, sent again by « Réessayer »; null when the thread did not keep it. */
  question: string | null;
};

const KINDS: readonly string[] = ["minute", "day", "unknown", "busy"];
/** Once its wait is over, the notice offers « Réessayer » this long, then goes by itself. */
export const READY_GRACE_S = 60;

/** A limit read defensively: an older API sends none, a newer one may send a kind this UI does not know yet. */
export function parseLimit(raw: unknown): ProviderLimitView | null {
  if (typeof raw !== "object" || raw === null) return null;
  const r = raw as Record<string, unknown>;
  if (typeof r.until !== "string" || Number.isNaN(Date.parse(r.until))) return null;
  const str = (v: unknown) => (typeof v === "string" ? v : "");
  return {
    provider: str(r.provider),
    label: str(r.label) || str(r.provider),
    model: str(r.model),
    kind: KINDS.includes(r.kind as string) ? (r.kind as LimitKind) : "unknown",
    retry_after: typeof r.retry_after === "number" && Number.isFinite(r.retry_after) ? r.retry_after : null,
    until: r.until,
  };
}

/** Whole seconds from `now` to the limit's `until` (0 once passed). */
export function secondsLeft(limit: ProviderLimitView, now: number): number {
  return Math.max(0, Math.ceil((Date.parse(limit.until) - now) / 1000));
}

/**
 * The notice the composer shows now, or null: the thread's last turn ended on a limit, its wait is not long over
 * (`READY_GRACE_S`), and the PO did not close it. A message sent since, or a turn closed after it, takes it away.
 */
export function limitNotice(entries: readonly Entry[], now: number, dismissed: ReadonlySet<number> = new Set()): LimitNotice | null {
  const last = entries.findLast((e) => e.kind === "user" || e.kind === "answer" || e.kind === "stopped" || e.kind === "error");
  const limit = last?.kind === "error" ? parseLimit(last.limit) : null; // a thread read back: its entries as stored
  if (last === undefined || limit === null || dismissed.has(last.turn)) return null;
  const atOnce = waitsNot(limit.kind);
  const grace = atOnce ? 0 : READY_GRACE_S; // an unnamed limit or a busy provider offers « Réessayer » all along
  if (now >= Date.parse(limit.until) + grace * 1000) return null;
  const left = secondsLeft(limit, now);
  return { limit, left, canRetry: left === 0 || atOnce, turn: last.turn, question: last.question ?? null };
}

/** A kind the PO may try again at once: no countdown (an unnamed limit, a busy provider). */
export function waitsNot(kind: LimitKind): boolean {
  return kind === "unknown" || kind === "busy";
}

/** « 0:42 », « 1:05 »: a countdown as a clock. */
export function countdown(seconds: number): string {
  const whole = Math.max(0, Math.round(seconds));
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, "0")}`;
}

/** The model the chat answers on now, as the health and the PO's choice resolve it; null while unknown. */
export type AnsweringModel = { provider: string; model: string | null } | null;

/**
 * Whether « Envoyer » waits on the limit: only a day's quota, still running, on the very model the chat would answer
 * on (unknown counts as the same: nothing says the PO switched). Any other limit leaves Send open.
 */
export function limitBlocksSend(notice: LimitNotice | null, answering: AnsweringModel): boolean {
  if (notice === null || notice.limit.kind !== "day" || notice.left === 0) return false;
  if (answering === null) return true;
  return answering.provider === notice.limit.provider && (answering.model === null || answering.model === notice.limit.model);
}

/** Whether `until` falls on the PO's own today (« aujourd'hui à 09:00 ») or later (« demain à 09:00 »), in their zone. */
export function sameLocalDay(until: string, now: number): boolean {
  const a = new Date(until);
  const b = new Date(now);
  return a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate();
}
