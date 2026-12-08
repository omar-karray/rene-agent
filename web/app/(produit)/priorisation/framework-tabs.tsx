"use client";

import { useId, useState, type KeyboardEvent, type ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatNumber, type Locale } from "@/lib/i18n/locale";
import {
  IMPACT_LEVELS,
  MOSCOW,
  type ImpactLevel,
  type Quadrant,
  type Ranking,
  type RankingItem,
  type ScorePatch,
} from "@/lib/product";
import { cn } from "@/lib/utils";
import { AiText } from "../_components/ai";
import { BacklogSentence } from "../_components/backlog-key";
import { errorMessage } from "../_components/error-note";
import { PanelLink } from "../_components/feedback-sheet";
import { SignalBadge } from "../_components/status";
import { Num } from "../_components/text";
import { QuadrantChart } from "./quadrant-chart";
import { useOverride, type Scope } from "./use-ranking";

const QUADRANTS: readonly Quadrant[] = ["quick_win", "big_bet", "fill_in", "time_sink"];
const MAX_EFFORT = 100; // the API's bound on an Effort override

/** What every view of the ranking shares: the scope it was computed under and the PO's actions. */
export type FrameworkShared = {
  scope: Scope;
  moved: ReadonlySet<number>;
  onMoved: (ids: Set<number>) => void;
  onWhy: (item: RankingItem) => void;
  /** Requests that come from no theme (`GET /requests`, `theme_id` null): tagged « signal isolé ». */
  isolated: ReadonlySet<number>;
  locale: Locale;
  t: Dictionary;
};

/**
 * A request's title (the model's) opening its side panel; « Pourquoi ? » beside it opens the same panel at its
 * explanation. The panel's ↗ leads to the page, under the lens shown here.
 */
export function RequestLink({ id, title, t, className }: { id: number; title: string; t: Dictionary; className?: string }) {
  return (
    <PanelLink
      to={{ kind: "request", id }}
      aria-label={t.objects.panel.openRequest(title)}
      className={cn(
        "rounded underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50",
        className,
      )}
    >
      <AiText lang="fr">{title}</AiText>
    </PanelLink>
  );
}

/** « signal isolé »: a request no theme carries, its reason in the tooltip. */
export function IsolatedTag({ t }: { t: Dictionary }) {
  return (
    <Badge variant="outline" title={t.ranking.isolatedHint} className="font-normal text-muted-foreground">
      {t.ranking.isolated}
    </Badge>
  );
}

/**
 * The ranking in three frameworks, one tab each (T7.2). The order is always the API's: RICE is the ranking as
 * given, MoSCoW groups it by category, value/effort by quadrant (filters by equality, never a sort here).
 */
export function FrameworkTabs({ ranking, ...shared }: { ranking: Ranking } & FrameworkShared) {
  const t = shared.t;
  return (
    <Tabs defaultValue="rice" className="gap-4">
      <TabsList aria-label={t.ranking.frameworks.label}>
        <TabsTrigger value="rice">{t.ranking.frameworks.rice}</TabsTrigger>
        <TabsTrigger value="moscow">{t.ranking.frameworks.moscow}</TabsTrigger>
        <TabsTrigger value="value_effort">{t.ranking.frameworks.valueEffort}</TabsTrigger>
      </TabsList>
      <TabsContent value="rice">
        <RiceTable items={ranking.items} {...shared} />
      </TabsContent>
      <TabsContent value="moscow">
        <MoscowBoard ranking={ranking} {...shared} />
      </TabsContent>
      <TabsContent value="value_effort">
        <ValueEffort ranking={ranking} {...shared} />
      </TabsContent>
    </Tabs>
  );
}

// ── RICE: the table, Impact and Effort edited inline ────────────────────────────────────────────────

function ReadOnlyHeader({ label, t }: { label: string; t: Dictionary }) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span tabIndex={0} className="cursor-help underline decoration-dotted underline-offset-4 outline-none focus-visible:ring-3 focus-visible:ring-ring/50">
          {label}
        </span>
      </TooltipTrigger>
      <TooltipContent className="max-w-xs">{t.ranking.readOnly}</TooltipContent>
    </Tooltip>
  );
}

function RiceTable({ items, ...shared }: { items: RankingItem[] } & FrameworkShared) {
  const { t } = shared;
  const c = t.ranking.columns;
  return (
    <section className="overflow-x-auto rounded-xl border bg-background">
      <table className="w-full text-sm">
        <thead className="border-b bg-muted/40 text-left text-xs text-muted-foreground">
          <tr>
            <th scope="col" className="px-3 py-2 text-right font-medium">
              {c.rank}
            </th>
            <th scope="col" className="px-3 py-2 font-medium">
              {c.title}
            </th>
            <th scope="col" className="px-3 py-2 text-right font-medium">
              <ReadOnlyHeader label={c.reach} t={t} />
            </th>
            <th scope="col" className="px-3 py-2 font-medium">
              <span title={t.ai.written}>
                <AiText>{c.impact}</AiText>
              </span>
            </th>
            <th scope="col" className="px-3 py-2 text-right font-medium">
              <ReadOnlyHeader label={c.confidence} t={t} />
            </th>
            <th scope="col" className="px-3 py-2 font-medium">
              {c.effort}
            </th>
            <th scope="col" className="px-3 py-2 text-right font-medium">
              {c.rice}
            </th>
            <th scope="col" className="px-3 py-2 font-medium">
              {c.moscow}
            </th>
            <th scope="col" className="px-3 py-2 font-medium">
              {c.flags}
            </th>
            <th scope="col" className="px-3 py-2">
              <span className="sr-only">{t.ranking.why}</span>
            </th>
          </tr>
        </thead>
        <tbody className="divide-y">
          {items.map((item) => (
            <RiceRow key={item.request_id} item={item} {...shared} />
          ))}
        </tbody>
      </table>
    </section>
  );
}

function RiceRow({ item, scope, moved, onMoved, onWhy, isolated, locale, t }: { item: RankingItem } & FrameworkShared) {
  const save = useOverride(scope, onMoved);
  const n = (value: number, digits = 1) => formatNumber(value, locale, digits);
  const o = item.overrides;
  const wasMoved = moved.has(item.request_id);
  const commit = (patch: ScorePatch) => save.mutate({ requestId: item.request_id, patch });
  return (
    <tr className={cn("align-middle transition-colors", wasMoved && "bg-warn-subtle/70")}>
      <td className="px-3 py-2.5 text-right">
        <Num className="font-medium">{item.rank}</Num>
        {wasMoved && <span className="sr-only">{t.ranking.rankChanged}</span>}
      </td>
      <td className="max-w-72 px-3 py-2.5">
        <p className="font-medium">
          <RequestLink id={item.request_id} title={item.title} t={t} />
        </p>
        {item.matched_ref && (
          <p className="text-xs text-muted-foreground">
            <BacklogSentence text={t.ranking.matched(item.matched_ref)} refText={item.matched_ref} />
          </p>
        )}
        {isolated.has(item.request_id) && <IsolatedTag t={t} />}
        {save.isError && (
          <p role="alert" className="text-xs text-bad">
            {errorMessage(save.error, t, { 404: t.ranking.override.notFound, 422: t.ranking.override.invalid })}
          </p>
        )}
      </td>
      <td className="px-3 py-2.5 text-right">
        <Num>{n(item.reach.value)}</Num>
      </td>
      <td className="px-3 py-2.5">
        <div className="flex items-center gap-1">
          <Select
            value={item.impact.level}
            onValueChange={(level) => commit({ impact_level: level as ImpactLevel })}
            disabled={save.isPending}
          >
            <SelectTrigger
              size="sm"
              // The model's level in its ink; once the PO set it, neutral with the PO mark.
              className={cn("w-28", !o?.impact_level && "border-ai/30 bg-ai-muted/60 text-ai")}
              aria-label={t.ranking.impactEdit(item.title)}
            >
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {IMPACT_LEVELS.map((level) => (
                <SelectItem key={level} value={level}>
                  {t.ranking.impactLevels[level]}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          {o?.impact_level && <PoMark t={t} />}
        </div>
      </td>
      <td className="px-3 py-2.5 text-right">
        <Num>{n(item.confidence.value, 2)}</Num>
      </td>
      <td className="px-3 py-2.5">
        <div className="flex items-center gap-1">
          <EffortInput
            key={`${item.effort.points}:${o?.effort_points ?? ""}:${locale}`}
            item={item}
            disabled={save.isPending}
            onCommit={(points) => commit({ effort_points: points })}
            locale={locale}
            t={t}
          />
          {o?.effort_points != null && <PoMark t={t} />}
        </div>
      </td>
      <td className="px-3 py-2.5 text-right">
        <Num className="font-semibold">{n(item.rice, 2)}</Num>
      </td>
      <td className="px-3 py-2.5">
        <p className="whitespace-nowrap">
          {item.moscow.proposed !== item.moscow.category && (
            <span className={o?.moscow ? "text-muted-foreground" : "text-ai/80"} title={o?.moscow ? undefined : t.ai.written}>
              {t.ranking.moscow[item.moscow.proposed]} →{" "}
            </span>
          )}
          <span className="font-medium">{t.ranking.moscow[item.moscow.category]}</span>
          {o?.moscow && <PoMark t={t} />}
        </p>
      </td>
      <td className="px-3 py-2.5">
        <Flags item={item} t={t} />
      </td>
      <td className="px-3 py-2.5 text-right">
        <Button variant="ghost" size="sm" aria-haspopup="dialog" data-panel-trigger="" aria-label={t.ranking.whyLabel(item.title)} onClick={() => onWhy(item)}>
          {t.ranking.why}
        </Button>
      </td>
    </tr>
  );
}

/**
 * Effort in points, committed on Enter only (Escape or leaving the field puts the current value back): a typo
 * never re-ranks. Empty + Enter clears the PO's value.
 */
function EffortInput({
  item,
  disabled,
  onCommit,
  locale,
  t,
}: {
  item: RankingItem;
  disabled: boolean;
  onCommit: (points: number | null) => void;
  locale: Locale;
  t: Dictionary;
}) {
  const hint = useId();
  const shown = formatNumber(item.effort.points, locale);
  const [text, setText] = useState(shown);
  const [invalid, setInvalid] = useState(false);
  const reset = () => {
    setText(shown);
    setInvalid(false);
  };
  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Escape") {
      event.stopPropagation();
      reset();
      return;
    }
    if (event.key !== "Enter") return;
    const trimmed = text.trim();
    const points = trimmed === "" ? null : Number(trimmed.replace(",", "."));
    if (points !== null && !(points > 0 && points <= MAX_EFFORT)) {
      setInvalid(true);
    } else if (trimmed !== shown) {
      onCommit(points); // empty: back to the model's estimate
    }
  };
  return (
    <>
      <Input
        value={text}
        inputMode="decimal"
        disabled={disabled}
        onChange={(e) => {
          setText(e.target.value);
          setInvalid(false);
        }}
        onKeyDown={onKeyDown}
        onBlur={reset}
        aria-label={t.ranking.effortEdit(item.title)}
        aria-describedby={hint}
        aria-invalid={invalid}
        title={invalid ? t.ranking.override.invalid : t.ranking.effortHint}
        className="h-7 w-16 text-right font-mono tabular-nums"
      />
      <span id={hint} className="sr-only">
        {invalid ? t.ranking.override.invalid : t.ranking.effortHint}
      </span>
    </>
  );
}

function PoMark({ t }: { t: Dictionary }) {
  return (
    <Badge title={t.ranking.override.poTitle} variant="secondary" className="h-4 px-1 text-[0.6rem]">
      {t.ranking.override.po}
    </Badge>
  );
}

function Flags({ item, t }: { item: RankingItem; t: Dictionary }) {
  if (item.flags.length === 0 && item.relayed_by_staff.length === 0) return null;
  return (
    <div className="flex flex-wrap gap-1">
      {item.flags.map((f) => (
        <SignalBadge key={f} signal={f === "single_account_pressure" || f === "suspicious_evidence_excluded" ? "attention" : "neutral"}>
          {t.ranking.flags[f] ?? f}
        </SignalBadge>
      ))}
      {item.relayed_by_staff.length > 0 && <SignalBadge signal="neutral">{t.ranking.relayed}</SignalBadge>}
    </div>
  );
}

// ── MoSCoW: the ranking grouped by category, each against its cumulative ceiling ───────────────────

function MoscowBoard({ ranking, onWhy, locale, t }: { ranking: Ranking } & FrameworkShared) {
  const n = (value: number) => formatNumber(value, locale);
  const budget = new Map(ranking.frameworks.moscow.map((b) => [b.category, b]));
  return (
    <div className="flex flex-col gap-3">
      <p className="text-xs text-muted-foreground">{t.ranking.moscowRule}</p>
      <div className="grid gap-3 lg:grid-cols-2">
        {MOSCOW.map((category) => {
          const items = ranking.items.filter((i) => i.moscow.category === category);
          const b = budget.get(category); // none for Won't: it takes no capacity
          return (
            <section key={category} aria-labelledby={`moscow-${category}`} className="flex flex-col gap-3 rounded-xl border bg-background p-4">
              <div className="flex flex-col gap-1.5">
                <div className="flex items-baseline justify-between gap-2">
                  <h3 id={`moscow-${category}`} className="font-semibold">
                    {t.ranking.moscow[category]}
                  </h3>
                  {b && (
                    <span className="text-xs text-muted-foreground">
                      <Num>{t.ranking.budget(n(b.committed_cumulative), n(b.limit))}</Num>
                    </span>
                  )}
                </div>
                {b && (
                  <Progress
                    value={b.limit > 0 ? Math.min(100, (b.committed_cumulative / b.limit) * 100) : 0}
                    aria-label={`${t.ranking.moscow[category]} · ${t.ranking.budget(n(b.committed_cumulative), n(b.limit))}`}
                    className="h-1.5"
                  />
                )}
              </div>
              {items.length === 0 ? (
                <p className="text-sm text-muted-foreground">{t.ranking.moscowEmpty}</p>
              ) : (
                <ul className="flex flex-col divide-y">
                  {items.map((item) => (
                    <ItemLine key={item.request_id} item={item} onWhy={onWhy} locale={locale} t={t}>
                      <span className="text-xs text-muted-foreground">{t.ranking.moscowReasons[item.moscow.reason]}</span>
                    </ItemLine>
                  ))}
                </ul>
              )}
            </section>
          );
        })}
      </div>
    </div>
  );
}

function ItemLine({
  item,
  onWhy,
  locale,
  t,
  children,
}: {
  item: RankingItem;
  onWhy: (item: RankingItem) => void;
  locale: Locale;
  t: Dictionary;
  children?: ReactNode;
}) {
  return (
    <li className="flex items-center justify-between gap-3 py-2">
      <div className="flex min-w-0 items-baseline gap-2">
        <Num className="w-6 shrink-0 text-right text-xs text-muted-foreground">{item.rank}</Num>
        <div className="min-w-0">
          <p className="truncate text-sm font-medium" title={item.title}>
            <RequestLink id={item.request_id} title={item.title} t={t} />
          </p>
          <p className="flex flex-wrap gap-x-2 text-xs text-muted-foreground">
            <span>
              {t.ranking.columns.rice} <Num className="text-foreground">{formatNumber(item.rice, locale, 2)}</Num>
            </span>
            <span>
              {t.ranking.columns.effort} <Num className="text-foreground">{formatNumber(item.effort.points, locale)}</Num>
            </span>
            {children}
          </p>
        </div>
      </div>
      <Button variant="ghost" size="sm" aria-haspopup="dialog" data-panel-trigger="" aria-label={t.ranking.whyLabel(item.title)} onClick={() => onWhy(item)}>
        {t.ranking.why}
      </Button>
    </li>
  );
}

// ── Value / effort: the chart and the four quadrants ────────────────────────────────────────────────

function ValueEffort({ ranking, onWhy, locale, t }: { ranking: Ranking } & FrameworkShared) {
  const lines = ranking.frameworks.value_effort;
  return (
    <div className="flex flex-col gap-4">
      {lines && (
        <div className="rounded-xl border bg-background p-4">
          <QuadrantChart items={ranking.items} lines={lines} locale={locale} t={t} />
        </div>
      )}
      <div className="grid gap-3 md:grid-cols-2">
        {QUADRANTS.map((quadrant) => {
          const items = ranking.items.filter((i) => i.quadrant === quadrant);
          return (
            <section key={quadrant} aria-labelledby={`quadrant-${quadrant}`} className="flex flex-col gap-2 rounded-xl border bg-background p-4">
              <h3 id={`quadrant-${quadrant}`} className="font-semibold">
                {t.ranking.quadrants[quadrant]}
              </h3>
              {items.length === 0 ? (
                <p className="text-sm text-muted-foreground">{t.ranking.quadrantEmpty}</p>
              ) : (
                <ul className="flex flex-col divide-y">
                  {items.map((item) => (
                    <ItemLine key={item.request_id} item={item} onWhy={onWhy} locale={locale} t={t}>
                      <span>
                        {t.ranking.factors.value} <Num className="text-foreground">{formatNumber(item.value, locale, 2)}</Num>
                      </span>
                    </ItemLine>
                  ))}
                </ul>
              )}
            </section>
          );
        })}
      </div>
    </div>
  );
}
