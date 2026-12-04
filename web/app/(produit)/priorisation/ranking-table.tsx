"use client";

import { Fragment, useState, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronDown, ChevronRight, Play, RefreshCw } from "lucide-react";
import { useLocale } from "@/components/locale";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES, formatDateTime, formatNumber, type Locale } from "@/lib/i18n/locale";
import {
  IMPACT_LEVELS,
  LENSES,
  MOSCOW,
  type ImpactLevel,
  type Moscow,
  type BugTriage,
  type NotRanked,
  type Ranking,
  type RankingItem,
  type ScorePatch,
} from "@/lib/product";
import { cn } from "@/lib/utils";
import { SeverityBadge, TriageFacts, useTriage } from "../_components/bug-triage";
import { ErrorNote } from "../_components/error-note";
import { PrioritizeProgress, usePrioritizeRun } from "./prioritize-run";

const NO_LENS = "none"; // Radix Select needs a non-empty value
const MODEL = "model"; // "the model's value": no PO override for that field
const COLUMNS = 11; // the table's columns, for the detail row

/**
 * Priorisation, bare (T7.0): the ranking, a lens, a re-run followed live, and the PO's overrides inline. The re-run's
 * trace says when it ends, so the ranking is reloaded then: no polling.
 */
export function RankingTable() {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const [lens, setLens] = useState<string | null>(null);

  const ranking = useQuery({ queryKey: ["ranking", lens], queryFn: () => api.ranking(lens) });
  const run = usePrioritizeRun();
  const conflictMessage =
    run.conflict === "prioritize"
      ? t.ranking.runConflictPrioritize
      : run.conflict === "analysis"
        ? t.ranking.runConflictAnalysis
        : t.ranking.runConflict;

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-1">
        <h1 className="text-2xl font-semibold tracking-tight">{t.screens.priorisation.label}</h1>
        <p className="max-w-4xl text-muted-foreground">{t.ranking.subtitle}</p>
      </div>

      <div className="flex flex-wrap items-end gap-4">
        <label className="flex flex-col gap-1 text-sm">
          <span className="text-muted-foreground">{t.ranking.lens}</span>
          <Select value={lens ?? NO_LENS} onValueChange={(v) => setLens(v === NO_LENS ? null : v)}>
            <SelectTrigger className="min-w-56">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={NO_LENS}>{t.ranking.lensNone}</SelectItem>
              {LENSES.map((id) => (
                <SelectItem key={id} value={id}>
                  {t.ranking.lenses[id]}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </label>
        <div className="flex flex-col gap-1">
          <Button onClick={() => run.start.mutate()} disabled={run.start.isPending || run.running}>
            <Play />
            {t.ranking.run}
          </Button>
        </div>
        <Button variant="outline" onClick={() => ranking.refetch()} disabled={ranking.isFetching}>
          <RefreshCw className={cn(ranking.isFetching && "animate-spin")} />
          {t.ranking.reload}
        </Button>
        <p className="pb-1.5 text-xs text-muted-foreground">{t.ranking.runHint}</p>
      </div>

      {run.start.isError && <ErrorNote error={run.start.error} byStatus={{ 409: conflictMessage }} tone="warn" />}
      {run.runId !== null && (
        <PrioritizeProgress
          runId={run.runId}
          summary={run.summary}
          elapsed={run.elapsed}
          lost={run.lost}
          locale={locale}
          t={t}
        />
      )}

      {ranking.isPending ? (
        <Skeleton className="h-64 w-full rounded-xl" />
      ) : ranking.isError ? (
        <ErrorNote error={ranking.error} />
      ) : (
        <RankingBody ranking={ranking.data} lens={lens} locale={locale} t={t} />
      )}
    </div>
  );
}

function RankingBody({
  ranking,
  lens,
  locale,
  t,
}: {
  ranking: Ranking;
  lens: string | null;
  locale: Locale;
  t: Dictionary;
}) {
  const scoredAt = formatDateTime(ranking.scored_at, locale);
  const triage = useTriage();
  return (
    <div className="flex flex-col gap-4">
      <p className="text-sm text-muted-foreground">
        {ranking.run_id !== null && scoredAt && `${t.ranking.scoredAt(ranking.run_id, scoredAt)} `}
        {t.ranking.capacity(formatNumber(ranking.capacity, locale))}
      </p>
      {ranking.items.length === 0 ? (
        <p className="rounded-xl border border-dashed bg-background p-5 text-sm text-muted-foreground">
          {t.ranking.empty}
        </p>
      ) : (
        <ItemsTable items={ranking.items} lens={lens} locale={locale} t={t} />
      )}
      <NotRankedList title={t.ranking.excluded} items={ranking.excluded} triage={triage} t={t} />
      <NotRankedList title={t.ranking.unscored} items={ranking.unscored} t={t} />
    </div>
  );
}

function ItemsTable({
  items,
  lens,
  locale,
  t,
}: {
  items: RankingItem[];
  lens: string | null;
  locale: Locale;
  t: Dictionary;
}) {
  const [open, setOpen] = useState<ReadonlySet<number>>(new Set());
  const toggle = (id: number) =>
    setOpen((current) => {
      const next = new Set(current);
      if (!next.delete(id)) next.add(id);
      return next;
    });
  const n = (value: number, digits = 1) => formatNumber(value, locale, digits);
  const c = t.ranking.columns;
  return (
    <section className="overflow-x-auto rounded-xl border bg-background">
      <table className="w-full text-sm">
        <thead className="border-b bg-muted/50 text-left text-xs text-muted-foreground">
          <tr>
            <th className="w-8 px-2 py-2" />
            <th className="px-2 py-2 text-right font-medium">{c.rank}</th>
            <th className="px-3 py-2 font-medium">{c.title}</th>
            <th className="px-3 py-2 text-right font-medium">{c.reach}</th>
            <th className="px-3 py-2 font-medium">{c.impact}</th>
            <th className="px-3 py-2 text-right font-medium">{c.confidence}</th>
            <th className="px-3 py-2 text-right font-medium">{c.effort}</th>
            <th className="px-3 py-2 text-right font-medium">{c.rice}</th>
            <th className="px-3 py-2 font-medium">{c.quadrant}</th>
            <th className="px-3 py-2 font-medium">{c.moscow}</th>
            <th className="px-3 py-2 font-medium">{c.flags}</th>
          </tr>
        </thead>
        <tbody className="divide-y">
          {items.map((item) => {
            const expanded = open.has(item.feature_request_id);
            const o = item.overrides;
            return (
              <Fragment key={item.feature_request_id}>
                <tr className="align-top">
                  <td className="px-2 py-3">
                    <Button
                      variant="ghost"
                      size="icon-xs"
                      onClick={() => toggle(item.feature_request_id)}
                      aria-expanded={expanded}
                      aria-label={expanded ? t.ranking.hideDetails : t.ranking.details}
                    >
                      {expanded ? <ChevronDown /> : <ChevronRight />}
                    </Button>
                  </td>
                  <td className="px-2 py-3 text-right font-medium tabular-nums">{item.rank}</td>
                  <td className="px-3 py-3">
                    <p className="font-medium" lang="fr">
                      {item.title}
                    </p>
                    {item.matched_ref && (
                      <p className="text-xs text-muted-foreground">{t.ranking.matched(item.matched_ref)}</p>
                    )}
                  </td>
                  <td className="px-3 py-3 text-right tabular-nums">{n(item.reach.value)}</td>
                  <td className="px-3 py-3 whitespace-nowrap">
                    {t.ranking.impactLevels[item.impact.level]}
                    {o?.impact_level && <PoMark t={t} />}
                  </td>
                  <td className="px-3 py-3 text-right tabular-nums">{n(item.confidence.value, 2)}</td>
                  <td className="px-3 py-3 text-right whitespace-nowrap tabular-nums">
                    {o?.effort_points != null && <PoMark t={t} />}
                    {n(item.effort.points)}
                  </td>
                  <td className="px-3 py-3 text-right font-semibold tabular-nums">{n(item.rice, 2)}</td>
                  <td className="px-3 py-3 whitespace-nowrap">{t.ranking.quadrants[item.quadrant]}</td>
                  <td className="px-3 py-3">
                    <p className="whitespace-nowrap">
                      {item.moscow.proposed !== item.moscow.category && (
                        <span className="text-muted-foreground">{t.ranking.moscow[item.moscow.proposed]} → </span>
                      )}
                      <span className="font-medium">{t.ranking.moscow[item.moscow.category]}</span>
                      {o?.moscow && <PoMark t={t} />}
                    </p>
                    <p className="text-xs text-muted-foreground">{t.ranking.moscowReasons[item.moscow.reason]}</p>
                  </td>
                  <td className="px-3 py-3">
                    <div className="flex flex-wrap gap-1">
                      {item.flags.map((f) => (
                        <Badge key={f} variant="outline" className="font-normal">
                          {t.ranking.flags[f] ?? f}
                        </Badge>
                      ))}
                      {item.relayed_by_staff.length > 0 && (
                        <Badge variant="outline" className="font-normal">
                          {t.ranking.relayed}
                        </Badge>
                      )}
                    </div>
                  </td>
                </tr>
                {expanded && (
                  <tr className="bg-muted/20">
                    <td colSpan={COLUMNS} className="px-4 py-4">
                      <ItemDetails item={item} lens={lens} locale={locale} t={t} />
                    </td>
                  </tr>
                )}
              </Fragment>
            );
          })}
        </tbody>
      </table>
    </section>
  );
}

function PoMark({ t }: { t: Dictionary }) {
  return (
    <Badge title={t.ranking.override.poTitle} className="mx-1 h-4 px-1 text-[0.6rem]">
      {t.ranking.override.po}
    </Badge>
  );
}

function ItemDetails({
  item,
  lens,
  locale,
  t,
}: {
  item: RankingItem;
  lens: string | null;
  locale: Locale;
  t: Dictionary;
}) {
  const f = t.ranking.factors;
  const n = (value: number, digits = 1) => formatNumber(value, locale, digits);
  const segments = Object.entries(item.reach.by_segment).filter(([, count]) => count);
  return (
    <div className="grid gap-6 lg:grid-cols-[3fr_2fr]">
      <div className="flex flex-col gap-4">
        <section className="flex flex-col gap-1">
          <h3 className="text-xs font-medium text-muted-foreground uppercase">{t.ranking.rationale}</h3>
          {item.rationale ? (
            <>
              <p className={cn("text-sm", item.rationale_stale && "text-muted-foreground")} lang="fr">
                {item.rationale}
              </p>
              {item.rationale_stale && <p className="text-xs text-amber-700">{t.ranking.rationaleStale}</p>}
            </>
          ) : (
            <p className="text-sm text-muted-foreground">{t.ranking.rationaleMissing}</p>
          )}
        </section>
        <dl className="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-2">
          <Factor label={`${t.ranking.columns.reach} · ${n(item.reach.value)}`}>
            {f.reach(item.reach.accounts)}
            {item.reach.weighted && `, ${f.weighted}`}
            {item.relayed_by_staff.length > 0 && (
              <span className="block text-xs text-amber-700">{f.relayed(item.relayed_by_staff)}</span>
            )}
            {segments.length > 0 && (
              <span className="block text-xs text-muted-foreground">
                {segments
                  .map(([s, count]) => `${t.common.segments[s as keyof typeof t.common.segments] ?? s} ${count}`)
                  .join(" · ")}
              </span>
            )}
          </Factor>
          <Factor label={`${t.ranking.columns.confidence} · ${n(item.confidence.value, 2)}`}>
            {f.confidence(item.confidence.items, item.confidence.channels.length)} (
            {t.ranking.confidenceLevels[item.confidence.level] ?? item.confidence.level})
            <span className="block text-xs text-muted-foreground">
              {(["volume_ok", "channels_ok", "agreement_ok"] as const)
                .map((check) => `${item.confidence[check] ? "✓" : "✗"} ${f.checks[check]}`)
                .join(" · ")}
            </span>
            {item.confidence.pressure_cap && <span className="block text-xs text-amber-700">{f.pressureCap}</span>}
            {item.suspicious_excluded.length > 0 && (
              <span className="block text-xs text-amber-700">{f.suspicious(item.suspicious_excluded)}</span>
            )}
          </Factor>
          <Factor
            label={`${t.ranking.columns.impact} · ${t.ranking.impactLevels[item.impact.level]} (${n(item.impact.value, 2)})`}
          >
            <span lang="fr">{item.impact.justification}</span>
            {item.impact.cited_feedback_ids.length > 0 && (
              <span className="block text-xs text-muted-foreground">
                {f.cited} {item.impact.cited_feedback_ids.map((id) => `#${id}`).join(", ")}
              </span>
            )}
          </Factor>
          <Factor label={`${t.ranking.columns.effort} · ${f.effortPoints(n(item.effort.points))}`}>
            {item.effort.source === "tshirt" && item.effort.tshirt ? f.effortTshirt(item.effort.tshirt) : f.effortGiven}
          </Factor>
          <Factor label={f.value}>{n(item.value, 2)}</Factor>
        </dl>
      </div>
      <OverrideForm
        key={`${item.feature_request_id}:${JSON.stringify(item.overrides)}`}
        item={item}
        lens={lens}
        t={t}
      />
    </div>
  );
}

function Factor({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-0.5">
      <dt className="text-xs font-medium text-muted-foreground">{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}

/** The PO's override of one request: Impact level, Effort points, MoSCoW ceiling. The answer is the new ranking. */
function OverrideForm({ item, lens, t }: { item: RankingItem; lens: string | null; t: Dictionary }) {
  const o = t.ranking.override;
  const current = item.overrides;
  const queryClient = useQueryClient();
  const [impact, setImpact] = useState<string>(current?.impact_level ?? MODEL);
  const [effort, setEffort] = useState<string>(current?.effort_points?.toString() ?? "");
  const [moscow, setMoscow] = useState<string>(current?.moscow ?? MODEL);
  const [invalid, setInvalid] = useState(false);

  const save = useMutation({
    mutationFn: (patch: ScorePatch) => api.overrideScore(item.feature_request_id, patch, lens),
    // The answer is the full new ranking: it replaces the table, no extra call.
    onSuccess: (ranking) => {
      void queryClient.invalidateQueries({ queryKey: ["ranking"], refetchType: "none" }); // the other lenses
      queryClient.setQueryData(["ranking", lens], ranking);
    },
  });

  const apply = () => {
    const points = effort.trim() === "" ? null : Number(effort.replace(",", "."));
    if (points !== null && !(points > 0 && points <= 100)) {
      setInvalid(true);
      return;
    }
    setInvalid(false);
    const next: ScorePatch = {
      impact_level: impact === MODEL ? null : (impact as ImpactLevel),
      effort_points: points,
      moscow: moscow === MODEL ? null : (moscow as Moscow),
    };
    // Only what changed: a field left alone keeps its value on the server.
    const patch: ScorePatch = {};
    if (next.impact_level !== (current?.impact_level ?? null)) patch.impact_level = next.impact_level;
    if (next.effort_points !== (current?.effort_points ?? null)) patch.effort_points = next.effort_points;
    if (next.moscow !== (current?.moscow ?? null)) patch.moscow = next.moscow;
    if (Object.keys(patch).length > 0) save.mutate(patch);
  };
  const clearAll = () => save.mutate({ impact_level: null, effort_points: null, moscow: null });
  const hasOverride = current !== null && (current.impact_level || current.effort_points != null || current.moscow);

  return (
    <section className="flex flex-col gap-3 rounded-lg border bg-background p-4">
      <div>
        <h3 className="text-sm font-medium">{o.title}</h3>
        <p className="text-xs text-muted-foreground">{o.hint}</p>
      </div>
      <label className="flex flex-col gap-1 text-sm">
        <span className="text-muted-foreground">{o.impact}</span>
        <Select value={impact} onValueChange={setImpact}>
          <SelectTrigger className="w-full">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value={MODEL}>{o.model}</SelectItem>
            {IMPACT_LEVELS.map((level) => (
              <SelectItem key={level} value={level}>
                {t.ranking.impactLevels[level]}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </label>
      <label className="flex flex-col gap-1 text-sm">
        <span className="text-muted-foreground">{o.effort}</span>
        <Input
          inputMode="decimal"
          value={effort}
          placeholder={o.model}
          onChange={(e) => setEffort(e.target.value)}
          aria-invalid={invalid}
        />
      </label>
      <label className="flex flex-col gap-1 text-sm">
        <span className="text-muted-foreground">{o.moscow}</span>
        <Select value={moscow} onValueChange={setMoscow}>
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
      </label>
      {invalid && <p className="text-sm text-red-700">{o.invalid}</p>}
      {save.isError && <ErrorNote error={save.error} byStatus={{ 404: o.notFound, 422: o.invalid }} />}
      <div className="flex flex-wrap gap-2">
        <Button size="sm" onClick={apply} disabled={save.isPending}>
          {save.isPending ? o.applying : o.apply}
        </Button>
        {hasOverride && (
          <Button size="sm" variant="outline" onClick={clearAll} disabled={save.isPending}>
            {o.clearAll}
          </Button>
        )}
      </div>
    </section>
  );
}

/**
 * Requests left out of the ranking, with their reason. Bugs set aside for triage carry their severity from
 * `GET /triage` (TT.4), joined by request id, and come in the triage's order: most severe first.
 */
function NotRankedList({
  title,
  items,
  triage,
  t,
}: {
  title: string;
  items: NotRanked[];
  triage?: Map<number, BugTriage>;
  t: Dictionary;
}) {
  if (items.length === 0) return null;
  const order = triage ? [...triage.keys()] : [];
  const position = (id: number) => (order.includes(id) ? order.indexOf(id) : order.length);
  const sorted = [...items].sort((a, b) => position(a.feature_request_id) - position(b.feature_request_id));
  return (
    <section className="flex flex-col gap-2 rounded-xl border bg-background p-4">
      <h2 className="text-sm font-medium">{title}</h2>
      <ul className="flex flex-col gap-3 text-sm">
        {sorted.map((r) => {
          const bug = triage?.get(r.feature_request_id);
          return (
            <li key={r.feature_request_id} className="flex flex-col gap-1">
              <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                {bug && <SeverityBadge bug={bug} t={t} />}
                <span lang="fr">{r.title}</span>
                {!bug && <span className="text-muted-foreground">· {t.ranking.reasons[r.reason] ?? r.reason}</span>}
              </div>
              {bug && <TriageFacts bug={bug} t={t} />}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
