"use client";

import { useState, type ReactNode } from "react";
import { Info } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatNumber, type Locale } from "@/lib/i18n/locale";
import { MOSCOW, type Moscow, type RankingItem, type ScorePatch } from "@/lib/product";
import { useOverride, type Scope } from "../priorisation/use-ranking";
import { AiBlock, AiChip, AiText, Computed } from "./ai";
import { ErrorNote } from "./error-note";
import { FeedbackRefs } from "./feedback-sheet";
import { SIGNAL_TEXT } from "./status";
import { SectionLabel } from "./text";

/*
 * « Pourquoi ce rang ? », the pieces of a ranked request's explanation, in the request's side panel
 * (request-detail.tsx): the formula with the API's own values, each factor and what it was counted from, the model's
 * explanation (violet: what the model judged or wrote, Impact and the rationale; neutral « calculé »: what code
 * counted, Reach, Confidence, RICE), the evidence the model cited as « #id » chips that open each feedback in the
 * same panel, then what the PO can still decide there: the MoSCoW ceiling, a note, a reset. Impact and Effort are
 * edited inline in the Priorisation table: one edit path each.
 */

const MODEL = "model"; // the select's "the model's ceiling" (Radix needs a non-empty value)
const NOTE_MAX = 500; // the API's bound

export function Formula({ item, locale, t }: { item: RankingItem; locale: Locale; t: Dictionary }) {
  const n = (value: number, digits = 2) => formatNumber(value, locale, digits);
  const c = t.ranking.columns;
  return (
    <div className="flex flex-col gap-1 rounded-lg border bg-muted/30 p-4">
      <p className="text-xs text-muted-foreground">{t.ranking.formulaRice}</p>
      <p className="flex flex-wrap items-baseline gap-x-1.5 font-mono text-sm tabular-nums">
        <Term label={c.reach} value={n(item.reach.value)} />×
        <Term label={c.impact} value={n(item.impact.value)} ai={!item.overrides?.impact_level} />×
        <Term label={c.confidence} value={n(item.confidence.value)} />÷
        <Term label={c.effort} value={n(item.effort.points, 1)} />=
        <span className="text-base font-semibold">{n(item.rice)}</span>
        <Computed className="ml-1 self-center" />
      </p>
    </div>
  );
}

/** One factor of the formula; `ai`: the model judged it (Impact's level), shown in the model's ink. */
function Term({ label, value, ai = false }: { label: string; value: string; ai?: boolean }) {
  return (
    <span className="inline-flex flex-col items-center">
      <span className={ai ? "text-ai" : undefined}>{value}</span>
      <span className={`font-sans text-[0.65rem] ${ai ? "text-ai" : "text-muted-foreground"}`}>{label}</span>
    </span>
  );
}

function Factor({ label, children }: { label: ReactNode; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-0.5">
      <dt className="text-xs font-medium text-muted-foreground">{label}</dt>
      <dd className="text-sm">{children}</dd>
    </div>
  );
}

function FactorLabel({ text, computed }: { text: string; computed?: boolean }) {
  return (
    <span className="flex items-center gap-1.5">
      {text}
      {computed && <Computed />}
    </span>
  );
}

export function Factors({ item, locale, t }: { item: RankingItem; locale: Locale; t: Dictionary }) {
  const f = t.ranking.factors;
  const segments = Object.entries(item.reach.by_segment).filter(([, count]) => count);
  return (
    <section aria-labelledby="why-factors" className="flex flex-col gap-2">
      <SectionLabel id="why-factors">{t.ranking.factorsTitle}</SectionLabel>
      <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-2">
        <Factor label={<FactorLabel text={t.ranking.columns.reach} computed />}>
          {f.reach(item.reach.accounts)}
          {item.reach.weighted && `, ${f.weighted}`}
          {segments.length > 0 && (
            <span className="block text-xs text-muted-foreground">
              {segments.map(([s, count]) => `${t.common.segments[s as keyof typeof t.common.segments] ?? s} ${count}`).join(" · ")}
            </span>
          )}
          {item.relayed_by_staff.length > 0 && (
            <span className={`block text-xs ${SIGNAL_TEXT.attention}`}>{f.relayed(item.relayed_by_staff)}</span>
          )}
        </Factor>
        <Factor label={<FactorLabel text={t.ranking.columns.confidence} computed />}>
          {f.confidence(item.confidence.items, item.confidence.channels.length)} (
          {t.ranking.confidenceLevels[item.confidence.level] ?? item.confidence.level})
          <span className="block text-xs text-muted-foreground">
            {(["volume_ok", "channels_ok", "agreement_ok"] as const)
              .map((check) => `${item.confidence[check] ? "✓" : "✗"} ${f.checks[check]}`)
              .join(" · ")}
          </span>
          {item.confidence.pressure_cap && (
            <span className={`block text-xs ${SIGNAL_TEXT.attention}`}>{f.pressureCap}</span>
          )}
        </Factor>
        <Factor
          label={
            <span className="flex flex-wrap items-center gap-1.5">
              {`${t.ranking.columns.impact} · ${t.ranking.impactLevels[item.impact.level]}`}
              {item.overrides?.impact_level ? (
                <span className="font-normal">({t.ai.po})</span>
              ) : (
                <AiChip by={item.generated_by} />
              )}
            </span>
          }
        >
          <AiBlock className="mt-1">{item.impact.justification}</AiBlock>
        </Factor>
        <Factor label={`${t.ranking.columns.effort} · ${f.effortPoints(formatNumber(item.effort.points, locale))}`}>
          {item.effort.source === "tshirt" && item.effort.tshirt ? (
            <AiText>{f.effortTshirt(item.effort.tshirt)}</AiText>
          ) : (
            f.effortGiven
          )}
        </Factor>
      </dl>
      {item.suspicious_excluded.length > 0 && (
        <p className={`text-xs ${SIGNAL_TEXT.attention}`}>{f.suspicious(item.suspicious_excluded)}</p>
      )}
    </section>
  );
}

export function Rationale({ item, t }: { item: RankingItem; t: Dictionary }) {
  return (
    <section aria-labelledby="why-rationale" className="flex flex-col gap-2">
      <div className="flex items-center gap-1.5">
        <SectionLabel id="why-rationale">{t.ranking.rationale}</SectionLabel>
        {item.rationale && <AiChip by={item.generated_by} showRun />}
        {item.rationale && item.rationale_stale && (
          <Tooltip>
            <TooltipTrigger asChild>
              <button
                type="button"
                className="rounded-full text-muted-foreground outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
                aria-label={`${t.ranking.staleQuiet}. ${t.ranking.rationaleStale}`}
              >
                <Info className="size-3.5" aria-hidden />
              </button>
            </TooltipTrigger>
            <TooltipContent className="max-w-xs">{t.ranking.rationaleStale}</TooltipContent>
          </Tooltip>
        )}
      </div>
      {item.rationale ? (
        <AiBlock>
          <p className="text-sm leading-relaxed">{item.rationale}</p>
        </AiBlock>
      ) : (
        <p className="text-sm text-muted-foreground">{t.ranking.rationaleMissing}</p>
      )}
    </section>
  );
}

/** The ids the model cited for its judgment, and the evidence set aside, as chips that open each feedback. */
export function Evidence({ item, t }: { item: RankingItem; t: Dictionary }) {
  const e = t.ranking.evidence;
  const groups: [string, string[]][] = [
    [e.impact, item.impact.cited_feedback_ids],
    [e.rationale, item.rationale_cited_ids],
    [e.relayed, item.relayed_by_staff],
    [e.suspicious, item.suspicious_excluded],
  ];
  const shown = groups.filter(([, ids]) => ids.length > 0);
  return (
    <section aria-labelledby="why-evidence" className="flex flex-col gap-2">
      <SectionLabel id="why-evidence">{e.title}</SectionLabel>
      {shown.length === 0 ? (
        <p className="text-sm text-muted-foreground">{e.none}</p>
      ) : (
        <dl className="flex flex-col gap-2">
          {shown.map(([label, ids]) => (
            <div key={label} className="flex flex-col gap-1">
              <dt className="text-xs text-muted-foreground">{label}</dt>
              <dd>
                <FeedbackRefs ids={ids} />
              </dd>
            </div>
          ))}
        </dl>
      )}
    </section>
  );
}

/** What is left to decide in the panel: the MoSCoW ceiling, a note, a reset of every override. */
export function PoDecision({
  item,
  scope,
  onMoved,
  t,
}: {
  item: RankingItem;
  scope: Scope;
  onMoved?: (ids: Set<number>) => void;
  t: Dictionary;
}) {
  const o = t.ranking.override;
  const save = useOverride(scope, onMoved);
  const current = item.overrides;
  const [note, setNote] = useState(current?.note ?? "");
  const patch = (fields: ScorePatch) => save.mutate({ requestId: item.request_id, patch: fields });
  const hasOverride =
    current !== null && (current.impact_level !== null || current.effort_points !== null || current.moscow !== null || !!current.note);
  return (
    <section aria-labelledby="why-po" className="flex flex-col gap-3 rounded-lg border p-4">
      <div>
        <SectionLabel id="why-po">{o.title}</SectionLabel>
        <p className="mt-1 text-xs text-muted-foreground">{o.hint}</p>
      </div>
      <label className="flex flex-col gap-1 text-sm">
        <span className="text-muted-foreground">{o.moscow}</span>
        <Select
          value={current?.moscow ?? MODEL}
          onValueChange={(v) => patch({ moscow: v === MODEL ? null : (v as Moscow) })}
          disabled={save.isPending}
        >
          <SelectTrigger className="w-full">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value={MODEL}>{o.model}</SelectItem>
            {MOSCOW.map((m) => (
              <SelectItem key={m} value={m}>
                {t.ranking.moscow[m]}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <span className="text-xs text-muted-foreground">
          {t.ranking.moscow[item.moscow.category]} · {t.ranking.moscowReasons[item.moscow.reason]}
        </span>
      </label>
      <label className="flex flex-col gap-1 text-sm">
        <span className="text-muted-foreground">{t.ranking.note}</span>
        <Textarea value={note} maxLength={NOTE_MAX} onChange={(e) => setNote(e.target.value)} rows={2} />
      </label>
      {save.isError && <ErrorNote error={save.error} byStatus={{ 404: o.notFound, 422: o.invalid }} />}
      <div className="flex flex-wrap gap-2">
        <Button
          size="sm"
          variant="outline"
          onClick={() => patch({ note: note.trim() || null })}
          disabled={save.isPending || note.trim() === (current?.note ?? "")}
        >
          {save.isPending ? o.applying : t.ranking.noteSave}
        </Button>
        {hasOverride && (
          <Button
            size="sm"
            variant="ghost"
            onClick={() => patch({ impact_level: null, effort_points: null, moscow: null, note: null })}
            disabled={save.isPending}
          >
            {t.ranking.reset}
          </Button>
        )}
      </div>
    </section>
  );
}
