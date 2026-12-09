"use client";

import { Fragment, useCallback, type ReactNode } from "react";
import { Bug, ChevronRight, ListOrdered, type LucideIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatDate, formatNumber, type Locale } from "@/lib/i18n/locale";
import { createLayoutStore } from "@/lib/layout-store";
import { featureSections, pinOf, type FeatureItem, type MoveView, type PlanNotRanked, type PlanView } from "@/lib/plan";
import {
  DEFAULT_PLAN_BLOCKS,
  isBlockFolded,
  parsePlanBlocks,
  PLAN_BLOCKS_KEY,
  planBlockCounts,
  togglePlanBlock,
  type PlanBlockId,
} from "@/lib/plan-blocks";
import { SEGMENTS } from "@/lib/product";
import { cn } from "@/lib/utils";
import { AiText } from "../_components/ai";
import { BacklogSentence } from "../_components/backlog-key";
import { PanelLink, useFeedbackSheet } from "../_components/feedback-sheet";
import {
  CategoryBadge,
  EffortSourceTag,
  MovementChip,
  NextSprintBadge,
  PlanFlags,
  ProposalDot,
} from "../_components/plan-parts";
import { PinMarker, PinnedOverCapacity } from "../_components/plan-pin";
import { IsolatedTag, TITLE_LINK } from "../_components/request-tags";
import { SignalBadge } from "../_components/status";
import { Num, SectionLabel } from "../_components/text";

/*
 * The « Plan » tab, stacked (TU.12 follow-up, owner 2026-12-09): the features block at full width, then the bugs
 * block, each folding under its header. The folds are kept per browser (`lib/plan-blocks.ts`): the server renders both
 * open, the stored folds take over once hydrated.
 */

const COLUMNS = 10; // the features table's columns, for the section and cut-line rows

const BLOCKS_STORE = createLayoutStore(PLAN_BLOCKS_KEY, parsePlanBlocks, DEFAULT_PLAN_BLOCKS);

/** Which blocks are folded, and the toggle the headers call. */
export function usePlanBlocks(): { folded: (id: PlanBlockId) => boolean; toggle: (id: PlanBlockId) => void } {
  const state = BLOCKS_STORE.useLayout();
  const toggle = useCallback((id: PlanBlockId) => BLOCKS_STORE.write(togglePlanBlock(BLOCKS_STORE.read(), id)), []);
  return { folded: (id) => isBlockFolded(state, id), toggle };
}

/**
 * One foldable block of the plan: a header that is its fold button (chevron, icon, title, a mono count, an optional
 * note), then its hints and its body, hidden while folded (kept mounted).
 */
function PlanBlock({
  id,
  title,
  icon: Icon,
  count,
  countLabel,
  note,
  folded,
  onToggle,
  intro,
  children,
}: {
  id: PlanBlockId;
  title: string;
  icon: LucideIcon;
  count: number;
  /** The count in words, for screen readers. */
  countLabel: string;
  /** After the count, on the header (the bugs' S1). */
  note?: ReactNode;
  folded: boolean;
  onToggle: () => void;
  /** Hint lines under the header. */
  intro: ReactNode;
  children: ReactNode;
}) {
  const bodyId = `plan-block-${id}`;
  return (
    <section aria-labelledby={`${bodyId}-title`}>
      <h2 id={`${bodyId}-title`}>
        <button
          type="button"
          aria-expanded={!folded}
          aria-controls={bodyId}
          onClick={onToggle}
          className="group flex w-full items-center gap-2 rounded-xl px-4 py-3 text-left outline-none focus-visible:ring-2 focus-visible:ring-ring/50 focus-visible:ring-inset"
        >
          <ChevronRight
            aria-hidden
            className={cn(
              "size-4 shrink-0 text-muted-foreground transition-transform group-hover:text-foreground motion-reduce:transition-none",
              !folded && "rotate-90",
            )}
          />
          <Icon aria-hidden className="size-4 shrink-0 text-muted-foreground" />
          <span className="text-sm font-medium">{title}</span>
          <span aria-hidden className="font-mono text-xs text-muted-foreground tabular-nums">
            · {count}
          </span>
          <span className="sr-only">, {countLabel}</span>
          {note}
        </button>
      </h2>
      <div id={bodyId} hidden={folded}>
        <div className="flex flex-col gap-1 px-4 pb-3">{intro}</div>
        {children}
      </div>
    </section>
  );
}

/**
 * « Fonctionnalités » (review §7.5 point 2), the plan's first block: the plan in plan order, cut into its MoSCoW
 * categories (Won't reads « Pas cet horizon »), the RICE rank as a column, the next-sprint line drawn after the
 * `cut_line`-th row; under it, the requests not ranked and why. The PO's pinned rows carry a pin (her pinned-in ones
 * open the plan, ADR-092), and the block says when they exceed the sprint's points. A what-if's moves show as ghost
 * arrows on the rows they move (« irait en n° 2 »): nothing is saved. Every number is the API's.
 */
export function FeaturesBlock({
  plan,
  moves,
  folded,
  onToggle,
  locale,
  t,
}: {
  plan: PlanView;
  moves: ReadonlyMap<number, MoveView>;
  folded: boolean;
  onToggle: () => void;
  locale: Locale;
  t: Dictionary;
}) {
  const count = planBlockCounts(plan).features;
  return (
    <PlanBlock
      id="features"
      title={t.plan.features}
      icon={ListOrdered}
      count={count}
      countLabel={t.plan.featureCount(count)}
      folded={folded}
      onToggle={onToggle}
      intro={
        <>
          <p className="text-xs text-muted-foreground">{t.plan.featuresHint}</p>
          <PinnedOverCapacity view={plan} locale={locale} t={t} />
        </>
      }
    >
      {plan.features.length === 0 ? (
        <p className="border-t p-5 text-sm text-muted-foreground">{t.plan.empty}</p>
      ) : (
        <FeatureTable plan={plan} moves={moves} locale={locale} t={t} />
      )}
      <NotRankedList items={plan.unscored} t={t} />
    </PlanBlock>
  );
}

function FeatureTable({
  plan,
  moves,
  locale,
  t,
}: {
  plan: PlanView;
  moves: ReadonlyMap<number, MoveView>;
  locale: Locale;
  t: Dictionary;
}) {
  const c = t.plan.columns;
  const n = (value: number, digits = 1) => formatNumber(value, locale, digits);
  const budgets = new Map(plan.capacity.budgets.map((b) => [b.category, b]));
  const sheet = useFeedbackSheet();
  const indexOf = new Map(plan.features.map((f, i) => [f.request_id, i])); // plan order, for the cut line
  return (
    <div className="overflow-x-auto border-t">
      <table className="w-full text-sm">
        <thead className="border-b bg-muted/40 text-left text-xs text-muted-foreground">
          <tr>
            <th scope="col" className="px-3 py-2 text-right font-medium">{c.position}</th>
            <th scope="col" className="px-3 py-2 font-medium">{c.title}</th>
            <th scope="col" className="px-3 py-2 text-right font-medium">{c.riceRank}</th>
            <th scope="col" className="px-3 py-2 text-right font-medium">{c.rice}</th>
            <th scope="col" className="px-3 py-2 font-medium">{c.reach}</th>
            <th scope="col" className="px-3 py-2 font-medium">
              <AiText>{c.impact}</AiText>
            </th>
            <th scope="col" className="px-3 py-2 font-medium">{c.confidence}</th>
            <th scope="col" className="px-3 py-2 font-medium">{c.effort}</th>
            <th scope="col" className="px-3 py-2 font-medium">{c.movement}</th>
            <th scope="col" className="px-3 py-2">
              <span className="sr-only">{t.plan.why}</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {featureSections(plan.features).map((section) => {
            const budget = budgets.get(section.category);
            return (
              <Fragment key={`${section.category}-${section.items[0].request_id}`}>
                <tr className="border-y bg-muted/20">
                  <th scope="colgroup" colSpan={COLUMNS} className="px-3 py-1.5 text-left text-xs font-medium">
                    <span className="flex flex-wrap items-center gap-2">
                      <CategoryBadge category={section.category} t={t} />
                      {budget ? (
                        <Num className="font-normal text-muted-foreground">{t.plan.categoryPoints(n(budget.points))}</Num>
                      ) : section.category === "wont" ? (
                        <span className="font-normal text-muted-foreground">{t.plan.wontHint}</span>
                      ) : null}
                    </span>
                  </th>
                </tr>
                {section.items.map((item) => {
                  const index = indexOf.get(item.request_id) ?? -1;
                  return (
                    <Fragment key={item.request_id}>
                      <FeatureRow
                        item={item}
                        move={moves.get(item.request_id)}
                        onWhy={() => sheet?.open({ kind: "request", id: item.request_id, focus: "why" })}
                        locale={locale}
                        t={t}
                      />
                      {index === plan.cut_line - 1 && index < plan.features.length - 1 && (
                        <tr aria-hidden>
                          <td colSpan={COLUMNS} className="relative h-6 px-3">
                            <span className="absolute inset-x-3 top-1/2 border-t-2 border-dashed border-info" />
                            <span className="relative ml-6 bg-background px-2 text-xs text-info">
                              <Num>{t.plan.cutLine(n(plan.horizon.next_sprint_points))}</Num>
                            </span>
                          </td>
                        </tr>
                      )}
                    </Fragment>
                  );
                })}
              </Fragment>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function FeatureRow({
  item,
  move,
  onWhy,
  locale,
  t,
}: {
  item: FeatureItem;
  move: MoveView | undefined;
  onWhy: () => void;
  locale: Locale;
  t: Dictionary;
}) {
  const n = (value: number, digits = 1) => formatNumber(value, locale, digits);
  const w = t.plan.whatIf;
  const poImpact = item.override?.impact_level != null;
  return (
    <tr className={cn("border-b align-top transition-colors last:border-b-0", move && "bg-info-subtle/50")}>
      <td className="px-3 py-2.5 text-right">
        <Num className="font-medium">{item.position}</Num>
        {move && (
          <span className="mt-1 block rounded border border-dashed border-info px-1 text-[11px] whitespace-nowrap text-info">
            {move.after_position !== null ? (
              <Num>→ {move.after_position}</Num>
            ) : (
              w.ghostOut
            )}
            <span className="sr-only">
              {move.after_position !== null ? w.ghost(move.after_position) : w.ghostOut}
            </span>
          </span>
        )}
      </td>
      <td className="min-w-60 px-3 py-2.5">
        <p className="flex items-start gap-1.5">
          {item.waiting_proposal_id != null && <ProposalDot t={t} />}
          <PinMarker pin={pinOf(item)} t={t} />
          <PanelLink
            to={{ kind: "request", id: item.request_id }}
            aria-label={t.objects.panel.openRequest(item.title)}
            className={TITLE_LINK}
          >
            <AiText lang="fr">{item.title}</AiText>
          </PanelLink>
        </p>
        <p className="mt-1 flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
          {item.next_sprint && <NextSprintBadge t={t} />}
          {move && move.before_category !== move.after_category && move.after_category && (
            <SignalBadge signal="info">{w.ghostCategory(t.plan.category[move.after_category])}</SignalBadge>
          )}
          {item.matched_ref && <BacklogSentence text={t.ranking.matched(item.matched_ref)} refText={item.matched_ref} />}
          {item.theme_id == null && <IsolatedTag t={t} />}
          {!item.judged_on_current_needs && <SignalBadge signal="attention">{t.plan.staleJudgment}</SignalBadge>}
        </p>
        <div className="mt-1">
          <PlanFlags item={item} t={t} />
        </div>
      </td>
      <td className="px-3 py-2.5 text-right">
        <Num className="text-muted-foreground">{item.rice_rank}</Num>
      </td>
      <td className="px-3 py-2.5 text-right">
        <Num className="font-semibold">{n(item.rice, 2)}</Num>
      </td>
      <td className="px-3 py-2.5 whitespace-nowrap">
        <Num>{t.plan.accounts(item.reach.accounts)}</Num>
        {item.reach.theme && item.reach.theme.accounts > item.reach.accounts && (
          <span className="block text-xs text-muted-foreground">
            <Num>{t.plan.themeAccounts(item.reach.theme.accounts)}</Num>
          </span>
        )}
      </td>
      <td className="px-3 py-2.5 whitespace-nowrap">
        <span className={poImpact ? undefined : "text-ai"}>{t.ranking.impactLevels[item.impact.level]}</span>
        {poImpact && <span className="ml-1 text-xs text-muted-foreground">{t.ai.po}</span>}
      </td>
      <td className="px-3 py-2.5 whitespace-nowrap">{t.plan.confidenceLevels[item.confidence.level]}</td>
      <td className="px-3 py-2.5 whitespace-nowrap">
        <span className="flex items-center gap-1.5">
          <Num>{n(item.effort.points)}</Num>
          <EffortSourceTag source={item.effort.source} t={t} />
        </span>
      </td>
      <td className="px-3 py-2.5">
        <MovementChip item={item} t={t} />
      </td>
      <td className="px-3 py-2 text-right">
        <Button
          variant="ghost"
          size="sm"
          aria-haspopup="dialog"
          data-panel-trigger=""
          aria-label={t.plan.whyLabel(item.title)}
          onClick={onWhy}
        >
          {t.plan.why}
        </Button>
      </td>
    </tr>
  );
}

/**
 * « Bugs » (review §7.5 point 2), the plan's second block: by severity, inside the reserve, S1 first with its banner.
 * Triaged by René, never sent to Plane (ADR-042): the block says so. Folded, its header still says how many S1 wait.
 */
export function BugsBlock({
  plan,
  folded,
  onToggle,
  locale,
  t,
}: {
  plan: PlanView;
  folded: boolean;
  onToggle: () => void;
  locale: Locale;
  t: Dictionary;
}) {
  const { bugs: count, s1: now } = planBlockCounts(plan);
  const { bugs } = plan;
  const f = t.plan.bugFacts;
  return (
    <PlanBlock
      id="bugs"
      title={t.plan.bugs}
      icon={Bug}
      count={count}
      countLabel={t.plan.bugCount(count)}
      note={
        now > 0 && (
          <>
            <span aria-hidden className="font-mono text-xs font-medium text-bad tabular-nums">
              · {t.plan.bugsNowShort(now)}
            </span>
            <span className="sr-only">, {t.plan.bugsNow(now)}</span>
          </>
        )
      }
      folded={folded}
      onToggle={onToggle}
      intro={
        <>
          <p className="text-xs text-muted-foreground">{t.plan.bugsHint}</p>
          <p className="text-xs text-muted-foreground">{t.plan.bugsNotInPlane}</p>
        </>
      }
    >
      {now > 0 && (
        <p role="status" className="mx-4 mb-3 rounded-md border border-bad-line bg-bad-subtle px-3 py-2 text-sm font-medium text-bad">
          {t.plan.bugsNow(now)}
        </p>
      )}
      {bugs.length === 0 ? (
        <p className="border-t p-5 text-sm text-muted-foreground">{t.plan.bugsEmpty}</p>
      ) : (
        <ul className="flex flex-col divide-y border-t">
          {bugs.map((bug) => {
            const last = bug.last ? formatDate(bug.last, locale) : null;
            const segments = SEGMENTS.filter((s) => bug.accounts[s]);
            return (
              <li key={bug.request_id} className="flex flex-col gap-1 px-4 py-3 text-sm">
                <p className="flex flex-wrap items-center gap-2">
                  <SignalBadge signal={bug.severity} title={t.triage.levels[bug.severity]}>
                    {t.triage.badge(bug.severity)}
                  </SignalBadge>
                  <PanelLink
                    to={{ kind: "request", id: bug.request_id }}
                    aria-label={t.objects.panel.openRequest(bug.title)}
                    className={TITLE_LINK}
                  >
                    <AiText lang="fr">{bug.title}</AiText>
                  </PanelLink>
                </p>
                <p className="text-xs text-muted-foreground">
                  {[
                    bug.blocking && f.blocking,
                    bug.large && f.large,
                    f.accounts(bug.account_count),
                    segments.map((s) => `${t.common.segments[s]} ${bug.accounts[s]}`).join(" · "),
                    last && f.last(last),
                  ]
                    .filter(Boolean)
                    .join(" · ")}
                </p>
              </li>
            );
          })}
        </ul>
      )}
    </PlanBlock>
  );
}

/** « Non classées », each with its reason, in French: the features block's last part. */
function NotRankedList({ items, t }: { items: PlanNotRanked[]; t: Dictionary }) {
  if (items.length === 0) return null;
  return (
    <section aria-labelledby="plan-unscored" className="flex flex-col gap-3 border-t p-4">
      <div className="flex flex-col gap-0.5">
        <SectionLabel id="plan-unscored">{t.plan.unscored}</SectionLabel>
        <p className="text-xs text-muted-foreground">{t.plan.unscoredHint}</p>
      </div>
      <ul className="flex flex-col gap-2 text-sm">
        {items.map((r) => (
          <li key={r.request_id} className="flex flex-wrap items-center gap-x-2 gap-y-1">
            <PanelLink
              to={{ kind: "request", id: r.request_id }}
              aria-label={t.objects.panel.openRequest(r.title)}
              className={TITLE_LINK}
            >
              <AiText lang="fr">{r.title}</AiText>
            </PanelLink>
            <span className="text-muted-foreground">· {t.plan.reasons[r.reason]}</span>
            {r.theme_id == null && <IsolatedTag t={t} />}
          </li>
        ))}
      </ul>
    </section>
  );
}
