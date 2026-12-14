"use client";

import { useRef, useState, type KeyboardEvent, type MouseEvent, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, CircleHelp, Flag, MessageSquare, TriangleAlert } from "lucide-react";
import { ObjectKey } from "@/components/object-key";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { api } from "@/lib/api";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatKey } from "@/lib/keys";
import type { RowPhase } from "@/lib/live-changes";
import { formatFixed, formatNumber, type Locale } from "@/lib/i18n/locale";
import { pinOf } from "@/lib/plan";
import type { PlanColumn } from "@/lib/plan-columns";
import type { MoveChip, PlanRow } from "@/lib/plan-rows";
import { cn } from "@/lib/utils";
import { titleByPo } from "@/lib/written-by";
import { PoMark } from "../_components/ai";
import { useRequests } from "../_components/catalog";
import { useChat } from "../_components/chat/chat-context";
import { LiveText, phaseClass, useLiveRow } from "../_components/live/live-text";
import { useReneOn } from "../_components/live/live-work";
import { ReneMark } from "@/components/kit/rene-mark";
import { Skeleton } from "@/components/ui/skeleton";
import type { ObjectWork } from "@/lib/live-work";
import { MovementChip } from "../_components/plan-parts";
import { PinMarker } from "../_components/plan-pin";
import { Num } from "../_components/text";

/*
 * One request of the plan's table (rev 2 « Tableau », the library's Ranked row / Dense): 40 px, one line, the parts in
 * columns. States: at rest; hovered or focused (an opaque wash at the right with « Pourquoi ce rang ? » and « Demander
 * à René »); open in the panel (Flux's open mark: a 2 px rule at the left); moved by a what-if (info wash, the move as
 * a chip in N°); René's proposal waiting (his violet dot before the title, its card on hover or focus); a live change
 * (its highlight, its fade in or out, its title rewritten as René writes it: `_components/live/`). The marks before
 * the title: the PO's pin, an assessment older than the latest feedback, a suspicious feedback set aside.
 */

/** Shared by the features and the bugs table: the 40 px row, its hover and open states. */
export const ROW =
  "group/row h-10 border-b border-l-2 border-l-transparent text-sm transition-colors last:border-b-0 hover:bg-muted/40 focus-within:bg-muted/40";
export const ROW_OPEN = "border-l-foreground bg-muted/50 hover:bg-muted/50";
export const CELL = "px-2 whitespace-nowrap";

/** The row opens its request in the panel on a click anywhere but its own controls (a button, a link, a popover). */
export function rowOpener(open: () => void) {
  const fromControl = (target: EventTarget | null) =>
    target instanceof Element && target.closest("button, a, input, [role='dialog']") !== null;
  return {
    onClick: (event: MouseEvent) => {
      if (!fromControl(event.target)) open();
    },
    onKeyDown: (event: KeyboardEvent) => {
      if (event.key === "Enter" && !fromControl(event.target)) open();
    },
  };
}

export function FeatureRow({
  row,
  columns,
  open,
  stories,
  phase = "steady",
  onWhy,
  locale,
  t,
}: {
  row: PlanRow;
  columns: readonly PlanColumn[];
  /** Its request is the one open in the panel. */
  open: boolean;
  /** Its stories' ids, newest last (`GET /stories`, grouped by request). */
  stories: readonly number[];
  /** A live change brings it (fades in) or takes it (fades out, at its place). */
  phase?: RowPhase;
  onWhy: () => void;
  locale: Locale;
  t: Dictionary;
}) {
  const { item, move } = row;
  const key = formatKey("request", item.request_id);
  const changed = useLiveRow(key);
  const n = (value: number, digits = 1) => formatNumber(value, locale, digits);
  const poImpact = item.override?.impact_level != null;
  // René assessing this request now (R7 board 6a, A): the Impact and Effort cells hold his mark and their places,
  // then the values he found play in on his fill for the API's 30 s; code's columns stay until the plan reloads.
  const assessing = useAssessing(item.request_id);
  const cells: Record<PlanColumn, ReactNode> = {
    position: move ? <MoveMark move={move} t={t} /> : <Num className="font-medium">{row.position}</Num>,
    key: <ObjectKey type="request" id={item.request_id} className="text-xs" />,
    title: (
      <span className="flex min-w-0 items-center gap-1.5">
        {item.waiting_proposal_id != null && <ProposalMark proposalId={item.waiting_proposal_id} t={t} />}
        <PinMarker pin={pinOf(item)} t={t} />
        {!item.judged_on_current_needs && (
          <TriangleAlert className="size-3.5 shrink-0 text-warn" aria-label={t.plan.staleJudgment} />
        )}
        {item.flags.includes("suspicious_evidence_excluded") && (
          <Flag className="size-3.5 shrink-0 text-warn" aria-label={t.plan.flags.suspicious_evidence_excluded} />
        )}
        <span className="truncate" lang="fr" title={item.title}>
          <TitleMark requestId={item.request_id} />
          <LiveText live={{ target: key }} text={item.title} lang="fr" />
        </span>
      </span>
    ),
    riceRank: <Num className="text-muted-foreground">{item.rice_rank}</Num>,
    rice: <Num className="font-semibold">{formatFixed(item.rice, locale)}</Num>,
    reach: <Num>{item.reach.accounts}</Num>,
    impact: assessing ? (
      <AssessedCell work={assessing} mark>
        {impactOf(assessing, t)}
      </AssessedCell>
    ) : (
      <span className={poImpact ? undefined : "text-ai"}>
        {t.ranking.impactLevels[item.impact.level]}
        {poImpact && <span className="ml-1 font-mono text-[11px] text-muted-foreground">{t.ai.po}</span>}
      </span>
    ),
    confidence: t.plan.confidenceLevels[item.confidence.level],
    effort: assessing ? (
      <AssessedCell work={assessing}>
        {typeof assessing.outcome.effort === "string" && (
          <>
            <Num>{assessing.outcome.effort}</Num> <span className="text-xs text-ai">{t.plan.effortSource.rene}</span>
          </>
        )}
      </AssessedCell>
    ) : (
      <span title={t.plan.effortSourceHint[item.effort.source]}>
        <Num>{n(item.effort.points)}</Num>{" "}
        <span className={cn("text-xs", item.effort.source === "rene" ? "text-ai" : "text-muted-foreground")}>
          {t.plan.effortSource[item.effort.source]}
        </span>
      </span>
    ),
    backlog: item.matched_ref ? (
      <ObjectKey type="backlog" label={item.matched_ref} className="text-xs" />
    ) : (
      <span className="text-muted-foreground">—</span>
    ),
    stories:
      stories.length > 0 ? (
        <span className="text-xs">
          <ObjectKey type="story" id={stories[0]} />
          {stories.length > 1 && <Num className="ml-1 text-muted-foreground">+{stories.length - 1}</Num>}
        </span>
      ) : (
        <span className="text-muted-foreground">—</span>
      ),
    movement: <MovementChip item={item} t={t} />,
  };
  return (
    <tr
      tabIndex={0}
      aria-label={t.objects.panel.openRequest(item.title)}
      data-panel-trigger=""
      data-live-key={key}
      {...rowOpener(onWhy)}
      className={cn(
        ROW,
        "cursor-pointer outline-none",
        open && ROW_OPEN,
        move && "bg-info-subtle/60 hover:bg-info-subtle",
        changed,
        phaseClass(phase),
      )}
    >
      {columns.map((column, index) => (
        <td
          key={column}
          className={cn(
            CELL,
            ALIGN_RIGHT.has(column) && "text-right",
            column === "title" && "max-w-0",
            index === columns.length - 1 && "relative",
          )}
        >
          {cells[column]}
          {index === columns.length - 1 && (
            <RowActions
              onWhy={onWhy}
              ask={{ text: t.plan.askWhy(item.key, row.position ?? item.position), requestId: item.request_id }}
              keyText={item.key}
              t={t}
            />
          )}
        </td>
      ))}
    </tr>
  );
}

/** The assessment René makes of a request now, or made in the last 30 s; null otherwise. */
export function useAssessing(requestId: number): ObjectWork | null {
  const work = useReneOn("request", requestId);
  return work !== null && work.step === "assess_impact" ? work : null;
}

function impactOf(work: ObjectWork, t: Dictionary): string | null {
  const level = work.outcome.impact;
  return typeof level === "string" && level in t.ranking.impactLevels
    ? t.ranking.impactLevels[level as keyof Dictionary["ranking"]["impactLevels"]]
    : null;
}

/**
 * A cell René fills: while he assesses, his working mark (`mark`: the Impact cell only, one mark per row) and the
 * value's place; once done, the value he found on his subtle fill (it fades with the result's window); failed, a dash.
 */
function AssessedCell({ work, mark = false, children }: { work: ObjectWork; mark?: boolean; children: ReactNode }) {
  if (work.phase === "start") {
    return (
      <span data-rene-live="working" className="inline-flex items-center gap-1.5">
        {mark && <ReneMark size={12} motion="working" />}
        <Skeleton aria-hidden className="h-3 w-12" />
      </span>
    );
  }
  if (work.phase === "fail" || children == null || children === false) return <span className="text-muted-foreground">—</span>;
  return (
    <span data-rene-live="found" className="-mx-1 rounded bg-ai-muted px-1 py-0.5 text-ai animate-in fade-in-0 duration-300">
      {children}
    </span>
  );
}

const ALIGN_RIGHT = new Set<PlanColumn>(["position", "riceRank", "rice", "reach", "movement"]);

/** « 4 → 2 » in N° while a what-if runs (« 4 → » with « sort » when it leaves the plan). */
export function MoveMark({ move, t }: { move: MoveChip; t: Dictionary }) {
  const w = t.plan.whatIf;
  const said = move.to !== null ? w.ghost(move.to) : w.ghostOut;
  return (
    <span
      title={said}
      className="inline-flex h-5 items-center gap-0.5 rounded border border-dashed border-info px-1 font-mono text-[11px] text-info tabular-nums"
    >
      {move.from}
      <ArrowRight className="size-3" aria-hidden />
      {move.to ?? "–"}
      <span className="sr-only">{said}</span>
    </span>
  );
}

/**
 * The hover's two actions, on an opaque wash over the row's last columns: « Pourquoi ce rang ? » opens the request
 * panel on its « why »; « Demander à René » puts the question in the composer with the request as the subject, for
 * the PO to send (nothing is sent). Shown on hover and while focus is in the row; hidden from a pointer otherwise.
 */
export function RowActions({
  onWhy,
  ask,
  keyText,
  primary,
  t,
}: {
  /** null: no « Pourquoi ce rang ? » (a bug has no rank to explain). */
  onWhy: (() => void) | null;
  /** The composer's text and the request it is about. */
  ask: { text: string; requestId: number };
  keyText: string;
  /** An action before « Demander à René » (a bug's « Rédiger la fiche »). */
  primary?: ReactNode;
  t: Dictionary;
}) {
  const compose = useComposeAbout();
  return (
    <span
      role="group"
      aria-label={t.plan.rowActions(keyText)}
      className={cn(
        "pointer-events-none absolute inset-y-0 right-0 flex items-center gap-3 pr-3 pl-10 opacity-0 transition-opacity",
        "bg-linear-to-r from-transparent via-muted via-25% to-muted",
        "group-hover/row:pointer-events-auto group-hover/row:opacity-100 group-focus-within/row:pointer-events-auto group-focus-within/row:opacity-100",
      )}
    >
      {primary}
      {onWhy && (
        <ActionButton onClick={onWhy} panel>
          <CircleHelp className="size-3.5" aria-hidden />
          {t.plan.whyRank}
        </ActionButton>
      )}
      {compose && (
        <ActionButton onClick={() => compose(ask.requestId, ask.text)} ai>
          <MessageSquare className="size-3.5" aria-hidden />
          {t.plan.askRene}
        </ActionButton>
      )}
    </span>
  );
}

/**
 * Puts `text` in René's composer with the request as the conversation's subject (« À l'écran REQ-272 »), and opens
 * the window on it: the PO reads, edits and sends it; nothing is sent. null outside the product (no chat).
 */
export function useComposeAbout(): ((requestId: number, text: string) => void) | null {
  const chat = useChat();
  if (!chat) return null;
  return (requestId, text) => {
    chat.setSelection({ type: "request", id: requestId });
    chat.compose(text);
  };
}

export function ActionButton({
  onClick,
  ai = false,
  panel = false,
  children,
}: {
  onClick: () => void;
  ai?: boolean;
  /** It opens the side panel: a click on it switches the panel rather than closing it. */
  panel?: boolean;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      data-panel-trigger={panel ? "" : undefined}
      className={cn(
        "inline-flex items-center gap-1 rounded text-xs font-medium whitespace-nowrap outline-none hover:underline focus-visible:ring-2 focus-visible:ring-ring/50",
        ai ? "text-ai" : "text-foreground",
      )}
    >
      {children}
    </button>
  );
}

/**
 * René's waiting proposal on a row (his 6 px violet dot before the title). On hover or focus, his card in short:
 * « René propose : Impact Fort → Massif », that it waits in the conversation, and « Ouvrir la carte » (opens the chat).
 */
export function ProposalMark({ proposalId, t }: { proposalId: number; t: Dictionary }) {
  const chat = useChat();
  const change = useProposalChange(proposalId);
  const hover = useHoverOpen();
  return (
    <Popover open={hover.open} onOpenChange={hover.setOpen}>
      <PopoverTrigger asChild>
        <button
          type="button"
          {...hover.trigger}
          aria-label={t.plan.proposal}
          className="inline-flex size-4 shrink-0 items-center justify-center rounded-full outline-none focus-visible:ring-2 focus-visible:ring-ai/60"
        >
          <span className="size-1.5 rounded-full bg-ai" aria-hidden />
        </button>
      </PopoverTrigger>
      <PopoverContent
        className="flex w-72 flex-col gap-1.5"
        onClick={(e) => e.stopPropagation()}
        onOpenAutoFocus={(e) => e.preventDefault()}
        {...hover.content}
      >
        <p className="font-medium text-ai" lang="fr">
          {change ? t.plan.proposalLine(change) : t.plan.proposal}
        </p>
        <p className="text-muted-foreground">{t.plan.proposalHint}</p>
        {chat && (
          <button
            type="button"
            onClick={() => chat.setMode("open")}
            className="w-fit rounded font-medium outline-none hover:underline focus-visible:ring-2 focus-visible:ring-ring/50"
          >
            {t.plan.proposalOpen}
          </button>
        )}
      </PopoverContent>
    </Popover>
  );
}

/** René's waiting proposal in short (« Impact Fort → Massif »), read once and shared; null until read. */
export function useProposalChange(proposalId: number): string | null {
  const proposal = useQuery({
    queryKey: ["proposal", proposalId],
    queryFn: () => api.proposal(proposalId),
    staleTime: 60_000,
    retry: false,
  });
  return proposal.data ? `${proposal.data.detail.before} → ${proposal.data.detail.after}` : null;
}

/** A popover that opens on hover and focus too (and stays while the pointer is over it), not only on a click. */
function useHoverOpen() {
  const [open, setOpen] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const keep = () => {
    if (timer.current) clearTimeout(timer.current);
  };
  const show = () => {
    keep();
    setOpen(true);
  };
  const hide = () => {
    keep();
    timer.current = setTimeout(() => setOpen(false), 150);
  };
  return {
    open,
    setOpen,
    trigger: { onPointerEnter: show, onPointerLeave: hide, onFocus: show, onBlur: hide },
    content: { onPointerEnter: keep, onPointerLeave: hide, onFocus: keep },
  };
}

/** The PO's mark before a plan title they wrote (`title_by`, read from the requests list the app already holds).
 * The assistant's titles stay quiet here: the plan is a table of numbers, validated without marks. */
export function TitleMark({ requestId }: { requestId: number }) {
  const { data } = useRequests();
  return titleByPo(data?.find((r) => r.id === requestId)) ? <PoMark className="mr-1 -mt-0.5" /> : null;
}
