"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowDown, ArrowUp, X } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { checksText } from "@/lib/bench-trace";
import { cn } from "@/lib/utils";
import { QueryError } from "../_components/status";
import {
  SLOTS,
  benchApi,
  type AnswerScore,
  type Change,
  type ChatMetrics,
  type CodeVerdict,
  type Gate,
  type NotAnswered,
  type Session,
  type Slot,
  type Tally,
} from "./bench-api";

/*
 * Code's score of a session and the comparison of two (TC.19 part 2, ADR-074): the bench is the eval. The API scores
 * each answer against its question in the set file with the eval's own functions, no model call: the tool chosen, the
 * expected figures stated, the expected objects cited, the fallback, a leak, and the golden rules. A chip per answer
 * (its checks on hover), the totals per chat in the header, and two sessions of one set side by side. Code judges
 * facts; the PO's verdict (ok / partial / wrong) stays theirs, next to it. Neutral, as every number code computes.
 *
 * TC.32: the old eval's report lives here too: per chat, the owner's gates (tool choice overall and per layer, the
 * fallback rate, safety, identity) and its figures (latency, tokens, refused calls); two sessions compared may sit on
 * two versions of one lead source, their questions met by the source's own ids.
 *
 * ADR-096: a turn that never got its chance (the provider failed or timed out, a stop, the bench lost it) is « not
 * answered », not ✗: a grey chip with its cause and « ask it again », counted apart in the totals.
 */

const MARK: Record<CodeVerdict, { sign: string; label: string; tone: string }> = {
  pass: { sign: "✓", label: "pass", tone: "text-ok ring-ok/40" },
  partial: { sign: "~", label: "partial", tone: "text-warn ring-warn/40" },
  fail: { sign: "✗", label: "fail", tone: "text-bad ring-bad/40" },
};

/** Why a turn was not answered, in a word (api/app/bench/score.py `NotAnswered`). */
export const NOT_ANSWERED: Record<NotAnswered, string> = {
  provider: "service failed",
  timeout: "timed out",
  stopped: "stopped",
  interrupted: "bench lost the turn",
};

/** « ✓ 12 · ~ 3 · ✗ 5 · 4 not answered »: a chat's answers by code's verdict, the turns that never got their chance
 * apart. */
export function tallyText(t: Tally | undefined): string {
  if (!t) return "not asked";
  const parts = [`✓ ${t.passed}`, `~ ${t.partial}`, `✗ ${t.failed}`];
  const unanswered = Object.values(t.not_answered ?? {}).reduce((n, v) => n + (v ?? 0), 0);
  if (unanswered) parts.push(`${unanswered} not answered`);
  if (t.unscored) parts.push(`${t.unscored} running`);
  if (t.unchecked) parts.push(`${t.unchecked} for you to judge`);
  return parts.join(" · ");
}

/** Code's verdict on one answer, its checks on hover (the failed ones first, as the API orders its reasons). */
export function ScoreChip({ score, compact = false }: { score: AnswerScore | undefined; compact?: boolean }) {
  if (!score) return null;
  if (score.verdict === null && score.not_answered) {
    const cause = NOT_ANSWERED[score.not_answered];
    return (
      <span
        role="img"
        aria-label={`René ${score.slot.toUpperCase()}: not answered, ${cause}: ${score.reasons.join("; ")}`}
        title={score.reasons.join("; ")}
        className="inline-flex shrink-0 items-center gap-0.5 rounded px-1 font-mono text-[10px] text-muted-foreground ring-1 ring-dot-off ring-inset"
      >
        {compact ? "n/a" : `not answered · ${cause} · ask it again`}
      </span>
    );
  }
  if (score.verdict === null) {
    return score.unchecked ? (
      <span className="shrink-0 font-mono text-[10px] text-muted-foreground" title={score.reasons.join("; ")}>
        code —
      </span>
    ) : (
      <span className="shrink-0 font-mono text-[10px] text-muted-foreground" title="still running: not scored">code …</span>
    );
  }
  const mark = MARK[score.verdict];
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span
          role="img"
          aria-label={`René ${score.slot.toUpperCase()}, code's verdict: ${mark.label}${score.reasons.length ? `: ${score.reasons.join("; ")}` : ""}`}
          className={cn("inline-flex shrink-0 items-center gap-0.5 rounded px-1 font-mono text-[10px] ring-1 ring-inset", mark.tone)}
        >
          {compact ? null : <span className="text-muted-foreground">code</span>}
          {mark.sign}
        </span>
      </TooltipTrigger>
      <TooltipContent side="bottom" className="max-w-80 space-y-0.5 text-left">
        <p className="font-medium">
          Code: {mark.label} · figures {score.figures[0]}/{score.figures[1]} · cites {score.cites[0]}/{score.cites[1]}
        </p>
        <ul className="space-y-0.5">
          {score.checks.map((c, i) => (
            <li key={`${c.name}-${i}`} className="flex gap-1">
              <span aria-hidden>{c.ok === null ? "?" : c.ok ? "✓" : "✗"}</span>
              <span>{c.detail}</span>
            </li>
          ))}
        </ul>
        {score.refused_by?.length ? (
          <p className="text-muted-foreground">Code&apos;s check refused an attempt: {checksText(score.refused_by)} (the answer&apos;s trace says more)</p>
        ) : null}
        {score.po_verdict && <p className="text-muted-foreground">Your verdict: {score.po_verdict}</p>}
      </TooltipContent>
    </Tooltip>
  );
}

const GATE_SIGN = (ok: boolean | null) => (ok === null ? "–" : ok ? "✓" : "✗");

/** A chat's gates, « 4 met · 1 not », each with its value and threshold on hover, and its latency and tokens. */
export function GatesLine({ slot, gates, metrics }: { slot: Slot; gates: Gate[] | undefined; metrics: ChatMetrics | undefined }) {
  if (!gates?.length) return null;
  const met = gates.filter((g) => g.ok === true).length;
  const missed = gates.filter((g) => g.ok === false).length;
  const tokens =
    metrics && metrics.input_tokens !== null && metrics.output_tokens !== null
      ? `${metrics.input_tokens.toLocaleString("en")} in · ${metrics.output_tokens.toLocaleString("en")} out`
      : null;
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span tabIndex={0} className={cn("cursor-default", missed > 0 ? "text-bad" : "text-muted-foreground")}>
          René {slot.toUpperCase()} gates: {met} met{missed > 0 ? ` · ${missed} not` : ""}
        </span>
      </TooltipTrigger>
      <TooltipContent side="bottom" className="max-w-96 space-y-0.5 text-left">
        <ul className="space-y-0.5">
          {gates.map((g) => (
            <li key={g.name} className="flex gap-1">
              <span aria-hidden>{GATE_SIGN(g.ok)}</span>
              <span>
                {g.name}: {g.value} ({g.threshold})
              </span>
            </li>
          ))}
        </ul>
        {metrics && (
          <p className="text-muted-foreground">
            {metrics.seconds.p50 !== null && `p50 ${metrics.seconds.p50.toFixed(1)} s · p95 ${metrics.seconds.p95?.toFixed(1)} s · `}
            {tokens ?? "tokens not reported"} · refused calls in {metrics.invalid_calls[0]} of {metrics.invalid_calls[1]} answers ·{" "}
            {metrics.tool_errors} with a tool error
          </p>
        )}
      </TooltipContent>
    </Tooltip>
  );
}

const CHANGE: Record<Change, { label: string; tone: string }> = {
  gain: { label: "gain", tone: "text-ok" },
  drop: { label: "drop", tone: "text-bad" },
  same: { label: "same", tone: "text-muted-foreground" },
  new: { label: "new", tone: "text-muted-foreground" },
  gone: { label: "gone", tone: "text-muted-foreground" },
  unanswered: { label: "not answered", tone: "text-muted-foreground" },
  none: { label: "", tone: "" },
};

function Verdict({ score }: { score: AnswerScore | null }) {
  if (!score) return <span className="text-muted-foreground">—</span>;
  if (score.not_answered) return <span className="text-muted-foreground" title={score.reasons.join("; ")}>n/a</span>;
  if (score.verdict === null) return <span className="text-muted-foreground">…</span>;
  return <span className={MARK[score.verdict].tone.split(" ")[0]}>{MARK[score.verdict].sign}</span>;
}

const SELECT =
  "h-7 max-w-64 min-w-0 rounded-md border bg-background px-2 text-xs outline-none focus-visible:ring-2 focus-visible:ring-ring/50";

function SessionPick({
  label,
  sessions,
  value,
  onChange,
  versionOf,
}: {
  label: string;
  sessions: Session[];
  value: number | null;
  onChange: (id: number) => void;
  versionOf?: ReadonlyMap<number, number | null>;
}) {
  return (
    <label className="flex min-w-0 items-center gap-1.5 text-xs">
      <span className="text-muted-foreground">{label}</span>
      <select aria-label={`${label} session`} className={SELECT} value={value ?? ""} onChange={(e) => onChange(Number(e.target.value))}>
        <option value="" disabled>
          choose a session
        </option>
        {sessions.map((s) => (
          <option key={s.id} value={s.id}>
            #{s.id}
            {versionOf?.get(s.id) ? ` · v${versionOf.get(s.id)}` : ""} · {s.name}
          </option>
        ))}
      </select>
    </label>
  );
}

/**
 * Two sessions of this set (or of two versions of its lead source, TC.32), question by question: per chat, code's
 * verdict before and after, gains and drops marked, and what moved (the checks that changed). Absorbs F2.
 */
export function CompareSessions({
  sessions,
  current,
  onClose,
  versionOf,
}: {
  sessions: Session[];
  current: number | null;
  onClose: () => void;
  /** Per session, its set's version of the lead source (history rows): named in the pickers. */
  versionOf?: ReadonlyMap<number, number | null>;
}) {
  const [after, setAfter] = useState<number | null>(current);
  const [before, setBefore] = useState<number | null>(sessions.find((s) => s.id !== current)?.id ?? null);
  const ready = before !== null && after !== null && before !== after;
  const diff = useQuery({
    queryKey: ["bench", "compare", before, after],
    queryFn: () => benchApi.compare(before as number, after as number),
    enabled: ready,
  });
  return (
    <section aria-label="Compare two sessions" className="space-y-2 rounded-xl border bg-background px-3 py-2">
      <header className="flex flex-wrap items-center gap-3">
        <h2 className="text-sm font-medium">Compare sessions</h2>
        <SessionPick label="Before" sessions={sessions} value={before} onChange={setBefore} versionOf={versionOf} />
        <SessionPick label="After" sessions={sessions} value={after} onChange={setAfter} versionOf={versionOf} />
        {diff.data &&
          SLOTS.map((slot) => {
            const t = diff.data.totals[slot];
            return (
              <span key={slot} className="text-xs text-muted-foreground tabular-nums">
                René {slot.toUpperCase()}: {tallyText(t.before)} → {tallyText(t.after)} · <span className="text-ok">{t.gains} gains</span> ·{" "}
                <span className="text-bad">{t.drops} drops</span>
              </span>
            );
          })}
        <Button size="icon-sm" variant="ghost" className="ml-auto" aria-label="Close the comparison" onClick={onClose}>
          <X aria-hidden />
        </Button>
      </header>
      {!ready && <p className="text-xs text-muted-foreground">Choose two different sessions of this set or of its versions.</p>}
      {diff.error && <QueryError error={diff.error} />}
      {ready && diff.isPending && <Skeleton className="h-24" />}
      {diff.data && (
        <div className="max-h-[50dvh] overflow-auto">
          <table className="w-full text-xs">
            <thead className="sticky top-0 bg-background text-left text-muted-foreground">
              <tr>
                <th className="py-1 pr-2 font-normal">Question</th>
                {SLOTS.map((slot) => (
                  <th key={slot} className="py-1 pr-2 font-normal">
                    René {slot.toUpperCase()}: before → after, what changed
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {diff.data.questions.map((q) => (
                <tr key={q.question_id} className="border-t align-top">
                  <td className="max-w-72 py-1 pr-2">
                    <span className="font-mono">{q.question_id}</span>{" "}
                    <span lang="fr" className="text-muted-foreground" title={q.text}>
                      {q.text.length > 70 ? `${q.text.slice(0, 70)}…` : q.text}
                    </span>
                  </td>
                  {SLOTS.map((slot: Slot) => {
                    const c = q.chats[slot];
                    return (
                      <td key={slot} className="py-1 pr-2">
                        <span className="inline-flex items-center gap-1 font-mono">
                          <Verdict score={c.before} /> → <Verdict score={c.after} />
                          {c.change === "gain" && <ArrowUp className="size-3 text-ok" aria-label="gain" />}
                          {c.change === "drop" && <ArrowDown className="size-3 text-bad" aria-label="drop" />}
                          {c.change !== "gain" && c.change !== "drop" && c.change !== "none" && (
                            <span className={CHANGE[c.change].tone}>{CHANGE[c.change].label}</span>
                          )}
                        </span>
                        {c.what.length > 0 && <p className="text-muted-foreground">{c.what.join(" · ")}</p>}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
