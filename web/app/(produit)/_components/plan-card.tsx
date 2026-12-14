"use client";

import type { ReactNode } from "react";
import { ArrowDown, ArrowRight, CircleHelp, Flag, MessageSquare, TriangleAlert } from "lucide-react";
import { ReneMark } from "@/components/kit/rene-mark";
import { ObjectKey } from "@/components/object-key";
import { canDraftSheet, sheetState } from "@/lib/bug-rows";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatFixed, formatNumber, type Locale } from "@/lib/i18n/locale";
import { formatKey } from "@/lib/keys";
import type { RowPhase } from "@/lib/live-changes";
import { pinOf, type BugItem, type CutLineCrossing } from "@/lib/plan";
import type { CardSize } from "@/lib/plan-cards";
import type { PlanRow } from "@/lib/plan-rows";
import { cn } from "@/lib/utils";
import { SheetMark, StatusTag } from "../priorisation/bugs-view";
import {
  MoveMark,
  ProposalMark,
  TitleMark,
  rowOpener,
  useAssessing,
  useComposeAbout,
  useProposalChange,
} from "../priorisation/plan-row";
import { SeverityBadge } from "./bug-triage";
import { LiveText, phaseClass, useLiveRow } from "./live/live-text";
import { CategoryBadge, MovementChip } from "./plan-parts";
import { PinMarker } from "./plan-pin";
import { Num } from "./text";

/*
 * A request of the plan as a card (design-2/priorisation-cards board 2, the library's « Ranked card »): the table's row
 * in the same words, read for a card. Comfortable (columns of 250 px and more): N° · key · marks · RICE, the title on
 * two lines, its parts (« 3 comptes · Massif · forte · 5 pts stories »), then its foot (the MoSCoW tag, the backlog
 * item, the stories, the move since the last run); René's waiting proposal adds his quiet line. Compact (« Pas cet
 * horizon », narrow columns): one line of numbers, one of title. States: hover or focus swaps the foot (compact: the
 * numbers) for « Pourquoi ce rang ? » and « Demander à René »; open in the panel (a 2 px ring); moved by the what-if
 * (the info wash and dashed line, « 4 → 2 » in N°, the crossing chip); a live change (the row's highlight, a fade in or
 * out, René's title rewritten as he writes it). The kit board's `BoardItem` around it drags and opens it.
 *
 * Also the bug card (« Severity card »): severity, key, accounts, the title, the PO's status and the sheet's state.
 */

const FRAME = "flex min-w-0 flex-col rounded-lg border bg-background text-left transition-colors";
const SIZE: Record<CardSize, string> = { comfortable: "gap-2 p-3", compact: "gap-1 px-2.5 py-2" };
/** The moved look: the info wash and a dashed info line (the kit's `BoardItem` adds `data-moved`). */
const MOVED = "group-data-[moved]/board-item:border-dashed group-data-[moved]/board-item:border-info-line group-data-[moved]/board-item:bg-info-subtle";
/** Hover or keyboard focus on the card (the kit's part that drags is its `group/board-item`). */
const SHOW_ON_HOVER = "hidden group-hover/board-item:flex group-focus-visible/board-item:flex";
const HIDE_ON_HOVER = "group-hover/board-item:hidden group-focus-visible/board-item:hidden";

export function PlanCard({
  row,
  size,
  open,
  stories,
  onWhy,
  crossed = null,
  phase = "steady",
  lifted = false,
  locale,
  t,
}: {
  row: PlanRow;
  size: CardSize;
  /** The what-if moves it across code's line (`MoveView.crossed`). */
  crossed?: CutLineCrossing | null;
  /** Its request is the one open in the panel. */
  open: boolean;
  /** Its stories' ids, oldest first. */
  stories: readonly number[];
  onWhy: () => void;
  /** A live change brings it (fades in) or takes it (fades out, at its place). */
  phase?: RowPhase;
  /** The copy under the pointer while dragged: no live play, no actions. */
  lifted?: boolean;
  locale: Locale;
  t: Dictionary;
}) {
  const { item, move } = row;
  const key = formatKey("request", item.request_id);
  const changed = useLiveRow(lifted ? null : key);
  const comfortable = size === "comfortable";
  // René assessing it now (R7 board 6a, cards view): his working mark before the RICE line; nothing else moves.
  const assessing = useAssessing(item.request_id)?.phase === "start" && !lifted;
  const rice = (
    <span className="ml-auto flex shrink-0 items-center gap-1.5">
      {assessing && <ReneMark size={12} motion="working" />}
      <Num className={cn("shrink-0 font-semibold", comfortable ? "text-sm leading-5" : "text-xs")}>{formatFixed(item.rice, locale)}</Num>
    </span>
  );
  const points = <Num className="shrink-0 text-[11px] text-muted-foreground">{t.plan.points(formatNumber(item.effort.points, locale, 1))}</Num>;
  const actions = lifted ? null : (
    <CardActions requestId={item.request_id} keyText={item.key} position={row.position ?? item.position} onWhy={onWhy} compact={!comfortable} t={t} />
  );
  return (
    <article
      data-live-key={key}
      className={cn(FRAME, SIZE[size], MOVED, open && "ring-2 ring-foreground", changed, phaseClass(phase))}
    >
      <div className="flex min-w-0 items-center gap-1.5">
        {item.waiting_proposal_id != null && !lifted && <ProposalMark proposalId={item.waiting_proposal_id} t={t} />}
        {move ? <MoveMark move={move} t={t} /> : <Num className="shrink-0 text-xs font-semibold">{row.position ?? item.position}</Num>}
        <ObjectKey type="request" id={item.request_id} className="shrink-0 text-[11px]" />
        <Marks row={row} t={t} />
        {comfortable ? (
          rice
        ) : (
          <>
            <span className={cn("ml-auto flex shrink-0 items-center gap-1.5", actions && HIDE_ON_HOVER)}>
              {rice}
              {points}
            </span>
            {actions && <span className={cn("ml-auto shrink-0 items-center gap-0.5", SHOW_ON_HOVER)}>{actions}</span>}
          </>
        )}
      </div>
      {crossed && <CrossingChip crossed={crossed} t={t} />}
      <p lang="fr" className={cn("min-w-0 text-sm leading-5", comfortable ? "line-clamp-2" : "truncate")} title={item.title}>
        <TitleMark requestId={item.request_id} />
        {lifted ? item.title : <LiveText live={{ target: key }} text={item.title} lang="fr" />}
      </p>
      {comfortable && (
        <>
          <Parts row={row} locale={locale} t={t} />
          <div className={cn("flex min-h-[18px] min-w-0 items-center gap-1.5 text-[11px]", actions && HIDE_ON_HOVER)}>
            <CategoryBadge category={row.category} t={t} className="h-[18px] px-1.5 text-[11px]" />
            {item.matched_ref && <ObjectKey type="backlog" label={item.matched_ref} className="truncate" />}
            {stories.length > 0 && (
              <span className="shrink-0">
                <ObjectKey type="story" id={stories[0]} />
                {stories.length > 1 && <Num className="ml-1 text-muted-foreground">+{stories.length - 1}</Num>}
              </span>
            )}
            <span className="ml-auto shrink-0">
              <MovementChip item={item} t={t} />
            </span>
          </div>
          {actions && <div className={cn("min-h-[18px] flex-wrap items-center gap-1", SHOW_ON_HOVER)}>{actions}</div>}
          {item.waiting_proposal_id != null && !lifted && <ProposalLine proposalId={item.waiting_proposal_id} t={t} />}
        </>
      )}
    </article>
  );
}

/** The marks before the end of line 1, 12 px: the PO's pin, an assessment older than the latest feedback, a suspicious feedback set aside. */
function Marks({ row, t }: { row: PlanRow; t: Dictionary }) {
  const { item } = row;
  return (
    <>
      <PinMarker pin={pinOf(item)} t={t} />
      {!item.judged_on_current_needs && <TriangleAlert className="size-3 shrink-0 text-warn" aria-label={t.plan.staleJudgment} />}
      {item.flags.includes("suspicious_evidence_excluded") && (
        <Flag className="size-3 shrink-0 text-warn" aria-label={t.plan.flags.suspicious_evidence_excluded} />
      )}
    </>
  );
}

/** « 3 comptes · Massif · forte · 5 pts stories »: Reach's accounts, René's Impact (violet; the PO's with « PO »), Confiance, the effort and its source. */
function Parts({ row, locale, t }: { row: PlanRow; locale: Locale; t: Dictionary }) {
  const { item } = row;
  const poImpact = item.override?.impact_level != null;
  const dot = <span aria-hidden className="text-muted-foreground/60">·</span>;
  return (
    <p className="flex min-w-0 flex-wrap items-baseline gap-x-1.5 text-xs leading-4 text-muted-foreground">
      <span>{t.plan.accounts(item.reach.accounts)}</span>
      {dot}
      <span className={poImpact ? "text-foreground" : "text-ai"}>
        {t.ranking.impactLevels[item.impact.level]}
        {poImpact && <span className="ml-1 font-mono text-[11px] text-muted-foreground">{t.ai.po}</span>}
      </span>
      {dot}
      <span>{t.plan.confidenceLevels[item.confidence.level]}</span>
      {dot}
      <span title={t.plan.effortSourceHint[item.effort.source]}>
        <Num className="text-[11px]">{t.plan.points(formatNumber(item.effort.points, locale, 1))}</Num>{" "}
        <span className={item.effort.source === "rene" ? "text-ai" : undefined}>{t.plan.effortSource[item.effort.source]}</span>
      </span>
    </p>
  );
}

/** « → entre dans le prochain sprint » / « ↓ sort du prochain sprint »: the what-if moves it across code's line. */
export function CrossingChip({ crossed, t }: { crossed: CutLineCrossing; t: Dictionary }) {
  const Icon = crossed === "into_next_sprint" ? ArrowRight : ArrowDown;
  return (
    <span className="inline-flex h-5 w-fit items-center gap-1 rounded-full border border-info-line bg-background px-1.5 text-[11px] text-info">
      <Icon aria-hidden className="size-3" />
      {t.plan.whatIf.crossed[crossed]}
    </span>
  );
}

/** René's waiting proposal in a quiet violet line (« René propose : Impact Fort → Massif »). */
function ProposalLine({ proposalId, t }: { proposalId: number; t: Dictionary }) {
  const change = useProposalChange(proposalId);
  if (!change) return null;
  return (
    <p lang="fr" className="flex min-w-0 items-center gap-1.5 text-xs text-ai">
      <ReneMark size={12} tone="current" />
      <span className="truncate">{t.plan.proposalLine(change)}</span>
    </p>
  );
}

/**
 * The card's two actions: « Pourquoi ce rang ? » opens the request panel on its « why »; « Demander à René » puts the
 * question in the composer, the request as the subject, nothing sent. Comfortable: xs outline buttons in place of the
 * foot; compact: two 22 px icon buttons in place of the numbers (their tooltips say the words).
 */
function CardActions({
  requestId,
  keyText,
  position,
  onWhy,
  compact,
  t,
}: {
  requestId: number;
  keyText: string;
  position: number;
  onWhy: () => void;
  compact: boolean;
  t: Dictionary;
}) {
  const compose = useComposeAbout();
  const ask = compose ? () => compose(requestId, t.plan.askWhy(keyText, position)) : null;
  const button = (label: string, icon: ReactNode, onClick: () => void, ai: boolean, panel: boolean) => (
    <button
      type="button"
      onClick={onClick}
      title={compact ? label : undefined}
      aria-label={compact ? label : undefined}
      data-panel-trigger={panel ? "" : undefined}
      className={cn(
        "inline-flex shrink-0 items-center justify-center gap-1 rounded-md border bg-background text-xs font-medium whitespace-nowrap outline-none hover:bg-muted focus-visible:ring-2 focus-visible:ring-ring/50",
        compact ? "size-[22px]" : "h-6 px-1.5",
        ai ? "text-ai" : "text-foreground",
      )}
    >
      {icon}
      {compact ? null : label}
    </button>
  );
  return (
    <span role="group" aria-label={t.plan.rowActions(keyText)} className="contents">
      {button(t.plan.whyRank, <CircleHelp className="size-3.5" aria-hidden />, onWhy, false, true)}
      {ask && button(t.plan.askRene, <MessageSquare className="size-3.5" aria-hidden />, ask, true, false)}
    </span>
  );
}

/** A bug as a card (« Severity card »): no drag, a click or Enter opens its request. */
export function BugCard({
  bug,
  size,
  open,
  onOpen,
  t,
}: {
  bug: BugItem;
  size: CardSize;
  open: boolean;
  onOpen: () => void;
  t: Dictionary;
}) {
  const key = formatKey("request", bug.request_id);
  const changed = useLiveRow(key);
  const comfortable = size === "comfortable";
  const b = t.chat.bug;
  const compose = useComposeAbout();
  const draft = canDraftSheet(bug.sheet);
  const action = compose ? (
    <button
      type="button"
      onClick={() => compose(bug.request_id, draft ? b.draftAsk(bug.key) : t.plan.askWhy(bug.key, bug.position))}
      className="inline-flex shrink-0 items-center gap-1 rounded text-xs font-medium whitespace-nowrap text-ai outline-none hover:underline focus-visible:ring-2 focus-visible:ring-ring/50"
    >
      {draft ? <ReneMark size={12} tone="current" /> : <MessageSquare className="size-3.5" aria-hidden />}
      {draft ? b.draftSheet : t.plan.askRene}
    </button>
  ) : null;
  return (
    <div
      role="button"
      tabIndex={0}
      data-panel-trigger=""
      data-live-key={key}
      aria-label={t.objects.panel.openRequest(bug.title)}
      {...rowOpener(onOpen)}
      className={cn(
        FRAME,
        SIZE[size],
        "group/bug cursor-pointer outline-none hover:bg-muted/40 focus-visible:ring-3 focus-visible:ring-ring/50",
        open && "ring-2 ring-foreground",
        changed,
      )}
    >
      <div className="flex min-w-0 items-center gap-2">
        <SeverityBadge bug={bug} short t={t} />
        <ObjectKey type="request" id={bug.request_id} className="shrink-0 text-[11px]" />
        <span className="ml-auto shrink-0 text-xs text-muted-foreground group-focus-within/bug:hidden group-hover/bug:hidden">
          {t.plan.accounts(bug.account_count)}
        </span>
        {action && <span className="ml-auto hidden group-focus-within/bug:inline-flex group-hover/bug:inline-flex">{action}</span>}
      </div>
      <p lang="fr" title={bug.title} className={cn("min-w-0 text-sm leading-5", comfortable ? "line-clamp-2" : "truncate")}>
        <LiveText live={{ target: key }} text={bug.title} lang="fr" />
      </p>
      <div className="flex min-w-0 items-center gap-2">
        <StatusTag status={bug.status ?? "to_triage"} t={t} />
        <span className="min-w-0 flex-1">
          <SheetMark state={sheetState(bug.sheet)} t={t} />
        </span>
      </div>
    </div>
  );
}
