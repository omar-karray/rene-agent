"use client";

import Link from "next/link";
import { useState, type KeyboardEvent, type ReactNode } from "react";
import { FlaskConical, RotateCcw } from "lucide-react";
import { Fold } from "@/components/kit/panel/fold";
import { ReneMark } from "@/components/kit/rene-mark";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatFixed, formatNumber, type Locale } from "@/lib/i18n/locale";
import { formatKey } from "@/lib/keys";
import {
  hasOverride,
  parseEffort,
  MAX_CHANGES,
  type FeatureItem,
  type RationaleView,
} from "@/lib/plan";
import {
  IMPACT_LEVELS,
  MOSCOW,
  SEGMENTS,
  type ImpactLevel,
  type Moscow,
} from "@/lib/product";
import { cn } from "@/lib/utils";
import {
  OverrideRefused,
  useApplyOverrides,
  useExplain,
  type WhatIf,
} from "../priorisation/use-plan";
import { AiBlock, AiChip, AiText, Computed } from "./ai";
import { ErrorNote } from "./error-note";
import { FeedbackRefs, PanelLink } from "./feedback-sheet";
import {
  CategoryBadge,
  EffortSourceTag,
  MovementChip,
  NextSprintBadge,
  PlanFlags,
} from "./plan-parts";
import { SprintPinControl } from "./plan-pin";
import { SIGNAL_TEXT } from "./status";
import { Num } from "./text";

/*
 * « Pourquoi ce rang ? » for one feature of the plan (TV.1, review §7.5 point 3), in the request's side panel, in the
 * panel's direction (rev 2): quiet sub-labels, never uppercase titles, and the long parts folded. First its place and
 * the RICE line; then the answer: René's explanation in plain words (violet, with his chip and run), or « Expliquer »
 * on demand, and under it, folded, the detail code wrote (« Ce qui fixe sa place », « Ce qui la porte », « Ce qui la
 * freine », « Ce qui la ferait monter », the last as hypotheses; an empty block is left out). Then the factors with
 * what each was counted from (folded); the MoSCoW ceiling and why it was capped; the what-if fields (on Priorisation
 * they feed the page's simulation, elsewhere a link leads there); the PO's correction and its reset, through the
 * change log (the history under it undoes it). The PO's pin on the next sprint sits with the place it moves.
 */
export function PlanWhy({
  item,
  outOf,
  lens,
  whatIf,
  locale,
  t,
}: {
  item: FeatureItem;
  /** The features in the plan, for « n° 3 sur 14 ». */
  outOf: number;
  /** The lens the plan is read under (the pin's preview reads the same). */
  lens: string | null;
  /** The Priorisation page's simulation; absent elsewhere. */
  whatIf?: WhatIf;
  locale: Locale;
  t: Dictionary;
}) {
  const p = t.plan.panel;
  return (
    <div className="flex flex-col gap-6">
      {/* The rank, unboxed: the panel's first fact under René's description (design-2/object-panels/spec.md). */}
      <div className="flex flex-col gap-2.5">
        <p className="flex flex-wrap items-center gap-x-2.5 gap-y-1">
          <Num className="text-lg font-semibold">
            {p.place(item.position, outOf)}
          </Num>
          <Num className="text-sm text-muted-foreground">
            {p.riceRank(item.rice_rank)}
          </Num>
          <CategoryBadge category={item.moscow.category} t={t} />
          {item.next_sprint && <NextSprintBadge t={t} />}
          <MovementChip item={item} t={t} />
        </p>
        <Formula item={item} locale={locale} t={t} />
        <PlanFlags item={item} t={t} />
        {!item.judged_on_current_needs && (
          <p className={cn("text-xs", SIGNAL_TEXT.attention)}>
            {p.staleJudgment}
          </p>
        )}
        <SprintPinControl item={item} lens={lens} locale={locale} t={t} />
      </div>

      <section
        aria-label={t.plan.whyLabel(item.title)}
        className="flex flex-col gap-3"
      >
        <SubLabel>{p.whyTitle}</SubLabel>
        <Rationale item={item} t={t} />
        <WhyBlocks item={item} t={t} />
      </section>
      <Factors item={item} locale={locale} t={t} />
      <Ceiling item={item} t={t} />
      {whatIf ? (
        <WhatIfFields item={item} whatIf={whatIf} locale={locale} t={t} />
      ) : (
        <Button asChild variant="outline" size="sm" className="w-fit">
          <Link href={`/priorisation?request=${item.request_id}`}>
            <FlaskConical aria-hidden />
            {t.plan.whatIf.onPage}
          </Link>
        </Button>
      )}
      <Correction item={item} locale={locale} t={t} />
    </div>
  );
}

function Formula({
  item,
  locale,
  t,
}: {
  item: FeatureItem;
  locale: Locale;
  t: Dictionary;
}) {
  const n = (value: number, digits = 2) => formatNumber(value, locale, digits);
  const c = t.plan.columns;
  const aiImpact = item.override?.impact_level == null;
  return (
    <div className="flex flex-col gap-0.5">
      <p className="flex flex-wrap items-baseline gap-x-1.5 font-mono text-sm tabular-nums">
        <Term label={c.reach} value={n(item.reach.value)} />×
        <Term label={c.impact} value={n(item.impact.value)} ai={aiImpact} />×
        <Term label={c.confidence} value={n(item.confidence.value)} />÷
        <Term label={c.effort} value={n(item.effort.points, 1)} />=
        <span className="text-base font-semibold">{formatFixed(item.rice, locale)}</span>
        <Computed className="ml-1 self-center" />
      </p>
      <p className="text-[11px] text-muted-foreground">{t.plan.panel.formula}</p>
    </div>
  );
}

function Term({
  label,
  value,
  ai = false,
}: {
  label: string;
  value: string;
  ai?: boolean;
}) {
  return (
    <span className="inline-flex flex-col items-center">
      <span className={ai ? "text-ai" : undefined}>{value}</span>
      <span
        className={cn(
          "font-sans text-[0.65rem]",
          ai ? "text-ai" : "text-muted-foreground",
        )}
      >
        {label}
      </span>
    </span>
  );
}

/** Code's four blocks, folded under René's explanation, French in both locales (the API wrote them, numbers
 * formatted): what sets the place first, the plan's rules, so the cause is read before the score's factors. */
function WhyBlocks({ item, t }: { item: FeatureItem; t: Dictionary }) {
  const p = t.plan.panel;
  const blocks: [string, string[], string | null][] = [
    [p.placement, item.why.placement, null],
    [p.carries, item.why.carries, null],
    [p.holdsBack, item.why.holds_back, null],
    [p.wouldMove, item.why.would_move, p.hypotheses],
  ];
  const shown = blocks.filter(([, lines]) => lines.length > 0);
  if (shown.length === 0) return null;
  // One column: the side panel is narrow whatever the window's width
  return (
    <Fold label={p.computed}>
      {shown
        .map(([title, lines, note]) => (
          <div key={title} className="flex flex-col gap-1.5">
            <h3 className="text-xs font-medium text-muted-foreground">
              {title}
              {note && <span className="font-normal italic"> · {note}</span>}
            </h3>
            <ul className="flex flex-col gap-1 text-sm" lang="fr">
              {lines.map((line) => (
                <li
                  key={line}
                  className={note ? "text-muted-foreground" : undefined}
                >
                  {line}
                </li>
              ))}
            </ul>
          </div>
        ))}
    </Fold>
  );
}

/** René's explanation (violet, with the run that wrote it), the facts that moved since, and « Expliquer ». */
function Rationale({ item, t }: { item: FeatureItem; t: Dictionary }) {
  const p = t.plan.panel;
  const explain = useExplain();
  // The answer shows at once; the plan, read again, then carries it.
  const rationale: RationaleView | null | undefined =
    explain.isSuccess && explain.variables === item.request_id
      ? explain.data
      : item.rationale;
  const stale = rationale?.stale ?? false;
  return (
    <section
      aria-labelledby={`why-rationale-${item.request_id}`}
      className="flex flex-col gap-2"
    >
      <div className="flex flex-wrap items-center gap-2">
        <span
          id={`why-rationale-${item.request_id}`}
          className="text-xs font-medium text-ai"
        >
          {p.rationale}
        </span>
        {rationale && (
          <AiChip by={rationale.generated_by ?? item.generated_by} showRun />
        )}
      </div>
      {rationale ? (
        <AiBlock className="flex flex-col gap-2">
          <p className="text-sm leading-relaxed">{rationale.text}</p>
          {rationale.cited_feedback_ids.length > 0 && (
            <FeedbackRefs ids={rationale.cited_feedback_ids} />
          )}
        </AiBlock>
      ) : (
        <p className="text-sm text-muted-foreground">{p.noRationale}</p>
      )}
      {stale && (rationale?.changed ?? []).length > 0 && (
        <p className={cn("text-xs", SIGNAL_TEXT.attention)}>
          {p.stale}{" "}
          {(rationale?.changed ?? [])
            .map((fact) => p.staleFacts[fact])
            .join(", ")}
        </p>
      )}
      {(!rationale || stale) && (
        <div className="flex flex-wrap items-center gap-2">
          <Button
            size="sm"
            variant="outline"
            onClick={() => explain.mutate(item.request_id)}
            disabled={explain.isPending}
            title={p.explainHint}
          >
            <ReneMark size={16} tone="current" motion={explain.isPending ? "working" : "rest"} />
            {explain.isPending
              ? p.explaining
              : rationale
                ? p.explainAgain
                : p.explain}
          </Button>
          <span className="text-xs text-muted-foreground">{p.explainHint}</span>
        </div>
      )}
      {explain.isError && <ErrorNote error={explain.error} />}
    </section>
  );
}

function Factor({
  label,
  children,
}: {
  label: ReactNode;
  children: ReactNode;
}) {
  return (
    <div className="flex flex-col gap-0.5">
      <dt className="text-xs font-medium text-muted-foreground">{label}</dt>
      <dd className="text-sm">{children}</dd>
    </div>
  );
}

function Factors({
  item,
  locale,
  t,
}: {
  item: FeatureItem;
  locale: Locale;
  t: Dictionary;
}) {
  const p = t.plan.panel;
  const c = t.plan.columns;
  const segments = SEGMENTS.filter((s) => item.reach.by_segment[s]);
  const checks = [
    "volume_ok",
    "channels_ok",
    "agreement_ok",
    "grounding_ok",
  ] as const;
  const theme = item.reach.theme;
  const siblings = (theme?.request_ids ?? []).filter(
    (id) => id !== item.request_id,
  );
  const poImpact = item.override?.impact_level != null;
  return (
    <Fold label={p.factors}>
      <dl className="grid gap-x-6 gap-y-4 sm:grid-cols-2">
        <Factor
          label={
            <span className="flex items-center gap-1.5">
              {c.reach} <Computed />
            </span>
          }
        >
          {p.reach(item.reach.accounts)}
          {item.reach.weighted && `, ${p.weighted}`}
          {segments.length > 0 && (
            <span className="block text-xs text-muted-foreground">
              {segments
                .map(
                  (s) => `${t.common.segments[s]} ${item.reach.by_segment[s]}`,
                )
                .join(" · ")}
            </span>
          )}
          {theme && (
            <span className="mt-1 block text-xs text-muted-foreground">
              <PanelLink
                to={{ kind: "theme", id: theme.theme_id }}
                className="rounded underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
              >
                <span lang="fr">{p.theme(theme.label, theme.accounts)}</span>
              </PanelLink>
              {siblings.length > 0 && (
                <span className="flex flex-wrap items-center gap-1">
                  {p.siblings}
                  {siblings.map((id) => (
                    <PanelLink
                      key={id}
                      to={{ kind: "request", id }}
                      className="rounded font-mono underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
                    >
                      {formatKey("request", id)}
                    </PanelLink>
                  ))}
                </span>
              )}
            </span>
          )}
          {(item.relayed_by_staff ?? []).length > 0 && (
            <span className={cn("block text-xs", SIGNAL_TEXT.attention)}>
              {p.relayed(item.relayed_by_staff ?? [])}
            </span>
          )}
        </Factor>
        <Factor
          label={
            <span className="flex items-center gap-1.5">
              {c.confidence} <Computed />
            </span>
          }
        >
          {p.confidence(
            item.confidence.accounts,
            item.confidence.channels.length,
          )}{" "}
          ({t.plan.confidenceLevels[item.confidence.level]},{" "}
          <Num>{formatNumber(item.confidence.value, locale, 2)}</Num>)
          <span className="block text-xs text-muted-foreground">
            {checks
              .map(
                (check) =>
                  `${item.confidence[check] ? "✓" : "✗"} ${p.checks[check]}`,
              )
              .join(" · ")}
          </span>
          {item.confidence.pressure_cap && (
            <span className={cn("block text-xs", SIGNAL_TEXT.attention)}>
              {p.pressureCap}
            </span>
          )}
        </Factor>
        <Factor
          label={
            <span className="flex flex-wrap items-center gap-1.5">
              {`${c.impact} · ${t.ranking.impactLevels[item.impact.level]}`}
              {poImpact ? (
                <span className="font-normal">({t.ai.po})</span>
              ) : (
                <AiChip by={item.generated_by} />
              )}
              {item.impact.okr && (
                <span className="rounded border px-1 font-mono text-[10px] font-normal">
                  {p.okr(item.impact.okr)}
                </span>
              )}
            </span>
          }
        >
          <AiBlock className="mt-1 flex flex-col gap-1.5">
            <p>{item.impact.justification}</p>
            {item.impact.cited_feedback_ids.length > 0 && (
              <FeedbackRefs ids={item.impact.cited_feedback_ids} />
            )}
          </AiBlock>
        </Factor>
        <Factor
          label={
            <span className="flex items-center gap-1.5">
              {c.effort} ·{" "}
              <Num>
                {t.plan.points(formatNumber(item.effort.points, locale))}
              </Num>
              <EffortSourceTag source={item.effort.source} t={t} />
            </span>
          }
        >
          {item.effort.source === "rene" && item.effort.tshirt ? (
            <AiText>{`${p.effortFrom.rene} · ${p.tshirt(item.effort.tshirt)}`}</AiText>
          ) : (
            p.effortFrom[item.effort.source]
          )}
          {(item.effort.story_ids ?? []).length > 0 && (
            <span className="mt-1 flex flex-wrap items-center gap-1 text-xs text-muted-foreground">
              {p.stories((item.effort.story_ids ?? []).length)}
              {(item.effort.story_ids ?? []).map((id) => (
                <PanelLink
                  key={id}
                  to={{ kind: "story", id }}
                  className="rounded font-mono underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
                >
                  {formatKey("story", id)}
                </PanelLink>
              ))}
            </span>
          )}
        </Factor>
      </dl>
      {(item.suspicious_excluded ?? []).length > 0 && (
        <p className={cn("text-xs", SIGNAL_TEXT.attention)}>
          {p.suspicious(item.suspicious_excluded ?? [])}
        </p>
      )}
    </Fold>
  );
}

/** The ceiling and where the capacity rule placed it: René's proposal, the cap, the PO's own. */
function Ceiling({ item, t }: { item: FeatureItem; t: Dictionary }) {
  const p = t.plan.panel;
  const m = item.moscow;
  const po = item.override?.moscow ?? null;
  return (
    <section
      aria-labelledby={`why-ceiling-${item.request_id}`}
      className="flex flex-col gap-1.5 text-sm"
    >
      <SubLabel id={`why-ceiling-${item.request_id}`}>{p.ceiling}</SubLabel>
      <p>{p.placed(t.plan.category[m.category], p.reasons[m.reason])}</p>
      <ul className="flex flex-col gap-0.5 text-xs text-muted-foreground">
        {m.model_proposed ? (
          <li>
            <AiText>{p.ceilingModel(t.plan.category[m.model_proposed])}</AiText>
            {m.capped && (
              <span className={SIGNAL_TEXT.attention}>
                {" "}
                · {p.ceilingCapped}
              </span>
            )}
          </li>
        ) : (
          <li>{p.ceilingFailed}</li>
        )}
        {po && <li>{p.ceilingPo(t.plan.category[po])}</li>}
      </ul>
    </section>
  );
}

const CURRENT = "current"; // Radix Select needs a non-empty value

/**
 * « Simuler »: Impact, Effort and the MoSCoW ceiling tried on this request. Each choice goes to the page's what-if,
 * which shows the moves; nothing is saved until « Appliquer » there. « valeur actuelle » drops the field.
 */
function WhatIfFields({
  item,
  whatIf,
  locale,
  t,
}: {
  item: FeatureItem;
  whatIf: WhatIf;
  locale: Locale;
  t: Dictionary;
}) {
  const w = t.plan.whatIf;
  const draft = whatIf.drafts.get(item.request_id);
  const blocked = whatIf.full && !draft;
  const set = whatIf.setField;
  const id = item.request_id;
  return (
    <section
      aria-labelledby={`why-whatif-${id}`}
      className="flex flex-col gap-3 rounded-lg border border-dashed p-4"
    >
      <div className="flex flex-col gap-0.5">
        <SubLabel id={`why-whatif-${id}`} className="flex items-center gap-1.5">
          <FlaskConical className="size-3.5" aria-hidden />
          {w.simulate}
        </SubLabel>
        <p className="text-xs text-muted-foreground">
          {blocked ? w.tooMany(MAX_CHANGES) : w.simulateHint}
        </p>
      </div>
      <div className="grid gap-3 sm:grid-cols-3">
        <label className="flex flex-col gap-1 text-sm">
          <span className="text-muted-foreground">{w.impact}</span>
          <Select
            value={draft?.impact_level ?? CURRENT}
            onValueChange={(v) =>
              set(
                id,
                "impact_level",
                v === CURRENT ? undefined : (v as ImpactLevel),
              )
            }
            disabled={blocked}
          >
            <SelectTrigger className="w-full" size="sm">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={CURRENT}>
                {w.current} ·{" "}
                {
                  t.ranking.impactLevels[
                    item.override?.impact_level ?? item.impact.level
                  ]
                }
              </SelectItem>
              {IMPACT_LEVELS.map((level) => (
                <SelectItem key={level} value={level}>
                  {t.ranking.impactLevels[level]}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </label>
        <EffortField
          key={`${draft?.effort_points ?? ""}:${locale}`}
          value={draft?.effort_points ?? null}
          current={item.effort.points}
          onTry={(points) => set(id, "effort_points", points ?? undefined)}
          disabled={blocked}
          locale={locale}
          t={t}
        />
        <label className="flex flex-col gap-1 text-sm">
          <span className="text-muted-foreground">{w.moscow}</span>
          <Select
            value={draft?.moscow ?? CURRENT}
            onValueChange={(v) =>
              set(id, "moscow", v === CURRENT ? undefined : (v as Moscow))
            }
            disabled={blocked}
          >
            <SelectTrigger className="w-full" size="sm">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={CURRENT}>
                {w.current} · {t.plan.category[item.moscow.proposed]}
              </SelectItem>
              {MOSCOW.map((m) => (
                <SelectItem key={m} value={m}>
                  {t.plan.category[m]}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </label>
      </div>
    </section>
  );
}

/** Effort tried, in points: Enter (or leaving the field) tries it, Escape puts the field back; empty: current value. */
function EffortField({
  value,
  current,
  onTry,
  disabled,
  locale,
  t,
}: {
  value: number | null;
  current: number;
  onTry: (points: number | null) => void;
  disabled: boolean;
  locale: Locale;
  t: Dictionary;
}) {
  const w = t.plan.whatIf;
  const shown = value === null ? "" : formatNumber(value, locale);
  const [text, setText] = useState(shown);
  const [invalid, setInvalid] = useState(false);
  const commit = () => {
    const points = parseEffort(text);
    if (points === "invalid") {
      setInvalid(true);
      return;
    }
    if (text.trim() !== shown) onTry(points);
  };
  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Escape") {
      event.stopPropagation();
      setText(shown);
      setInvalid(false);
    } else if (event.key === "Enter") {
      commit();
    }
  };
  return (
    <label className="flex flex-col gap-1 text-sm">
      <span className="text-muted-foreground">{w.effort}</span>
      <Input
        value={text}
        inputMode="decimal"
        placeholder={formatNumber(current, locale)}
        disabled={disabled}
        onChange={(e) => {
          setText(e.target.value);
          setInvalid(false);
        }}
        onKeyDown={onKeyDown}
        onBlur={commit}
        aria-invalid={invalid}
        title={invalid ? w.effortInvalid : w.effortHint}
        className="h-8 text-right font-mono tabular-nums"
      />
      {invalid && <span className="text-xs text-warn">{w.effortInvalid}</span>}
    </label>
  );
}

/**
 * The PO's current correction, and « Revenir aux valeurs de René » (René's values back, through the change log). Her
 * pin stays: it is not one of René's values, and « Retirer l'épingle » takes it away.
 */
function Correction({
  item,
  locale,
  t,
}: {
  item: FeatureItem;
  locale: Locale;
  t: Dictionary;
}) {
  const p = t.plan.panel;
  const reset = useApplyOverrides();
  const o = item.override;
  const fields = o
    ? [
        o.impact_level &&
          p.fieldValue(
            t.plan.columns.impact,
            t.ranking.impactLevels[o.impact_level],
          ),
        o.effort_points != null &&
          p.fieldValue(
            t.plan.columns.effort,
            formatNumber(o.effort_points, locale),
          ),
        o.moscow && p.fieldValue(p.ceiling, t.plan.category[o.moscow]),
      ].filter(Boolean)
    : [];
  return (
    <section
      aria-labelledby={`why-po-${item.request_id}`}
      className="flex flex-col gap-2 text-sm"
    >
      <SubLabel id={`why-po-${item.request_id}`}>{p.override}</SubLabel>
      {hasOverride(o) ? (
        <>
          {fields.length > 0 && <p>{fields.join(" · ")}</p>}
          {o?.note && (
            <p className="text-muted-foreground">{p.overrideNote(o.note)}</p>
          )}
          <Button
            size="sm"
            variant="ghost"
            className="w-fit"
            disabled={reset.isPending}
            onClick={() =>
              reset.mutate([
                {
                  requestId: item.request_id,
                  key: item.key,
                  override: {
                    impact_level: null,
                    effort_points: null,
                    moscow: null,
                    sprint: o?.sprint ?? null,
                    note: null,
                  },
                },
              ])
            }
          >
            <RotateCcw aria-hidden />
            {reset.isPending ? p.resetting : p.reset}
          </Button>
        </>
      ) : (
        <p className="text-muted-foreground">{p.overrideNone}</p>
      )}
      {reset.isError &&
        (reset.error instanceof OverrideRefused ? (
          <p className="text-xs text-warn">
            {t.plan.whatIf.refused(reset.error.key)}
          </p>
        ) : (
          <ErrorNote error={reset.error} />
        ))}
    </section>
  );
}

/** A part's quiet sub-label (the panel's direction: sentence case, no uppercase title). */
function SubLabel({ children, id, className }: { children: ReactNode; id?: string; className?: string }) {
  return (
    <h3 id={id} className={cn("text-xs font-medium text-muted-foreground", className)}>
      {children}
    </h3>
  );
}
