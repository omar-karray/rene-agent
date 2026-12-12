"use client";

import { useQuery } from "@tanstack/react-query";
import { UserRound } from "lucide-react";
import { useLocale } from "@/components/locale";
import { api } from "@/lib/api";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatDate } from "@/lib/i18n/locale";
import { severityMark } from "@/lib/bug-rows";
import type { BugItem } from "@/lib/plan";
import type { BugTriage } from "@/lib/product";
import { FeedbackRefs } from "./feedback-sheet";
import { SIGNAL_TEXT, SignalBadge } from "./status";

/**
 * Bug triage (TT.4, signal #9, ADR-042), shown where a bug request appears: the theme card on Analyse and the bugs
 * tab of Priorisation. `GET /triage` is the only source of a severity: both screens read it through this hook and
 * join it by `request_id`.
 */
export function useTriage(): Map<number, BugTriage> | undefined {
  const triage = useQuery({ queryKey: ["triage"], queryFn: api.triage });
  return triage.data && new Map(triage.data.map((b) => [b.request_id, b]));
}

/**
 * The kit's one severity mark (« Bug · S1 », or « S1 » alone where a column says it is a severity): S1 solid red, S2
 * red outline, S3 neutral outline (status.tsx maps the colours). When the PO set their own, it shows theirs with a
 * person glyph, and its tooltip says both levels (« Gravité du code : S2 · La vôtre : S1 »); `/triage`'s rows, code's
 * alone, carry no override.
 */
export function SeverityBadge({
  bug,
  short = false,
  t,
}: {
  bug: Pick<BugItem, "severity" | "code_severity" | "severity_override">;
  /** The level alone (« S1 »): the plan's bugs view, under its « Gravité » column. */
  short?: boolean;
  t: Dictionary;
}) {
  const mark = severityMark(bug);
  const card = t.chat.bug.card;
  const title =
    mark.byPo && mark.code !== null
      ? `${card.severityCode(mark.code)} · ${card.severityPo(mark.severity)}`
      : t.triage.levels[mark.severity];
  return (
    <SignalBadge signal={mark.severity} title={title}>
      {short ? mark.severity : t.triage.badge(mark.severity)}
      {mark.byPo && <UserRound className="size-3 shrink-0" aria-hidden />}
      <span className="sr-only">{title}</span>
    </SignalBadge>
  );
}

/** Why this severity, in facts: the two criteria with their counts, then how old and how recent the reports are. */
export function TriageFacts({ bug, t }: { bug: BugTriage; t: Dictionary }) {
  const locale = useLocale();
  const first = formatDate(bug.first_report, locale);
  const last = formatDate(bug.last_report, locale);
  return (
    <div className="flex flex-col gap-1 text-xs text-muted-foreground">
      <p title={t.triage.rule(bug.blocking.threshold, bug.large.threshold)}>
        <span className="font-medium text-foreground">{t.triage.levels[bug.severity]}</span>
        {" · "}
        <span className={bug.blocking.met ? "text-destructive" : undefined}>
          {t.triage.blocking(bug.blocking.accounts)}
        </span>
        {" · "}
        <span className={bug.large.met ? "text-destructive" : undefined}>
          {t.triage.accounts(bug.large.accounts, bug.large.enterprise)}
        </span>
      </p>
      {first && last && (
        <p>
          {t.triage.reported(first, last)} · {t.triage.recent(bug.trend.recent)}
        </p>
      )}
      {bug.suspicious_excluded.length > 0 && (
        <p className={SIGNAL_TEXT.attention}>{t.triage.suspicious(bug.suspicious_excluded)}</p>
      )}
      {bug.reports.length > 0 && (
        <details>
          <summary className="cursor-pointer">{t.triage.evidence(bug.reports.length)}</summary>
          <FeedbackRefs ids={bug.reports} className="mt-1" />
        </details>
      )}
    </div>
  );
}
