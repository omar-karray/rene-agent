"use client";

import { Fragment } from "react";
import { ArrowDown, ArrowRight, ArrowUp, LogIn, LogOut } from "lucide-react";
import { ObjectKey } from "@/components/object-key";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatNumber, type Locale } from "@/lib/i18n/locale";
import { formatKey } from "@/lib/keys";
import { moveKind, movementOf, type EffortSource, type FeatureItem, type MoveKind, type MoveView } from "@/lib/plan";
import type { Moscow } from "@/lib/product";
import { cn } from "@/lib/utils";
import { AiLabel, AiMark } from "./ai";
import { PanelLink } from "./feedback-sheet";
import { SignalBadge } from "./status";
import { Num } from "./text";

/*
 * The pieces the plan shows wherever a request's priority appears (TV.1: Priorisation, the request panel and page,
 * Stories): its category (Won't reads « Pas cet horizon »), its movement since the last run, its factors as chips, where
 * its Effort comes from, the moves of a what-if. Numbers are the API's, in Plex Mono and neutral; what René judged
 * (Impact, his size) carries his violet.
 */

/** A MoSCoW category in the plan's words: « Pas cet horizon » for Won't. */
export function CategoryBadge({ category, t, className }: { category: Moscow; t: Dictionary; className?: string }) {
  return (
    <SignalBadge signal={category === "wont" ? "quiet" : "neutral"} className={className}>
      {t.plan.category[category]}
    </SignalBadge>
  );
}

/** « Prochain sprint »: above the cut line. */
export function NextSprintBadge({ t }: { t: Dictionary }) {
  return <SignalBadge signal="info">{t.plan.nextSprintBadge}</SignalBadge>;
}

/** « ↑3 », « ↓1 », « nouvelle », « = »: the movement since the previous run, as the API counted it. */
export function MovementChip({ item, t }: { item: Pick<FeatureItem, "movement">; t: Dictionary }) {
  const m = movementOf(item);
  const since = item.movement ? formatKey("run", item.movement.previous_run_id) : "";
  if (!m) return <span className="text-muted-foreground">—</span>;
  const mv = t.plan.movement;
  const [text, label, tone] =
    m.kind === "new"
      ? [mv.new, mv.newLabel, "text-info"]
      : m.kind === "up"
        ? [mv.up(m.n), mv.upLabel(m.n), "text-ok"]
        : m.kind === "down"
          ? [mv.down(m.n), mv.downLabel(m.n), "text-warn"]
          : [mv.same, mv.sameLabel, "text-muted-foreground"];
  return (
    <span title={mv.label(label, since)} className={cn("text-xs whitespace-nowrap", tone)}>
      <Num>{text}</Num>
      <span className="sr-only"> {mv.label(label, since)}</span>
    </span>
  );
}

/** Where a request's Effort comes from: the PO, its approved stories, or René's size (violet: his judgment). */
export function EffortSourceTag({ source, t }: { source: EffortSource; t: Dictionary }) {
  const label = t.plan.effortSource[source];
  const hint = t.plan.effortSourceHint[source];
  if (source === "rene") {
    return (
      <AiLabel title={hint} className="h-4 px-1 text-[10px]">
        {label}
      </AiLabel>
    );
  }
  return (
    <span
      title={hint}
      className="inline-flex h-4 items-center rounded border bg-background px-1 text-[10px] leading-none font-medium text-muted-foreground"
    >
      {label}
    </span>
  );
}

/** The violet dot of a request René proposes to change, waiting for the PO in the chat. */
export function ProposalDot({ t }: { t: Dictionary }) {
  return (
    <span title={t.plan.proposal} className="inline-flex items-center">
      <span className="size-2 rounded-full bg-ai" aria-hidden />
      <span className="sr-only">{t.plan.proposal}</span>
    </span>
  );
}

/** A request's flags, as badges: pressure and a suspicious message set aside call for attention, the rest neutral. */
export function PlanFlags({ item, t }: { item: Pick<FeatureItem, "flags" | "relayed_by_staff">; t: Dictionary }) {
  const relayed = (item.relayed_by_staff ?? []).length > 0;
  if (item.flags.length === 0 && !relayed) return null;
  return (
    <span className="flex flex-wrap gap-1">
      {item.flags.map((f) => (
        <SignalBadge
          key={f}
          signal={f === "single_account_pressure" || f === "suspicious_evidence_excluded" ? "attention" : "neutral"}
        >
          {t.plan.flags[f]}
        </SignalBadge>
      ))}
      {relayed && <SignalBadge signal="neutral">{t.plan.relayed}</SignalBadge>}
    </span>
  );
}

/**
 * The four RICE factors of a request in one line: Reach (accounts), Impact (René's level in violet, the PO's plain),
 * Confidence, Effort with its source. The same chips on Priorisation, the request page and Stories.
 */
export function FactorChips({ item, locale, t }: { item: FeatureItem; locale: Locale; t: Dictionary }) {
  const c = t.plan.columns;
  const poImpact = item.override?.impact_level != null;
  return (
    <span className="flex flex-wrap items-center gap-1.5 text-xs">
      <Chip label={c.reach}>
        <Num>{t.plan.accounts(item.reach.accounts)}</Num>
      </Chip>
      <Chip label={c.impact} ai={!poImpact}>
        {!poImpact && <AiMark className="mr-0.5" />}
        {t.ranking.impactLevels[item.impact.level]}
      </Chip>
      <Chip label={c.confidence}>{t.plan.confidenceLevels[item.confidence.level]}</Chip>
      <Chip label={c.effort}>
        <Num>{t.plan.points(formatNumber(item.effort.points, locale))}</Num>
        <EffortSourceTag source={item.effort.source} t={t} />
      </Chip>
    </span>
  );
}

function Chip({ label, ai = false, children }: { label: string; ai?: boolean; children: React.ReactNode }) {
  return (
    <span
      className={cn(
        "inline-flex h-6 items-center gap-1 rounded-md border px-1.5",
        ai ? "border-ai/25 bg-ai-muted/60 text-ai" : "bg-background",
      )}
    >
      <span className={ai ? "text-ai/80" : "text-muted-foreground"}>{label}</span>
      {children}
    </span>
  );
}

/** One move in words, its key aside (« passe de 7 à 1 et entre dans le prochain sprint »): the API's numbers only. */
export function moveSaid(move: MoveView, t: Dictionary): string {
  const category = (value: Moscow | null) => (value === null ? null : t.plan.category[value]);
  return t.plan.whatIf.said({
    before: move.before_position,
    after: move.after_position,
    beforeCategory: category(move.before_category),
    afterCategory: category(move.after_category),
    crossed: move.crossed ?? null,
  });
}

/**
 * A what-if's moves as one sentence (TU.12): « REQ-208 passe de 7 à 1 et entre dans le prochain sprint ; REQ-245 passe
 * de 3 à 4 et sort du prochain sprint ». Each key opens its request in the side panel. In the API's order.
 */
export function MovesInWords({ moves, t }: { moves: readonly MoveView[]; t: Dictionary }) {
  if (moves.length === 0) return <p className="text-sm text-muted-foreground">{t.plan.whatIf.noMoves}</p>;
  return (
    <p className="text-sm leading-relaxed">
      {moves.map((move, i) => (
        <Fragment key={move.request_id}>
          {i > 0 && " ; "}
          <PanelLink
            to={{ kind: "request", id: move.request_id }}
            aria-label={t.objects.panel.openRequest(move.title)}
            className="rounded outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
          >
            <ObjectKey type="request" id={move.request_id} className="text-xs" />
          </PanelLink>{" "}
          <span className={cn(move.crossed && "font-medium")}>{moveSaid(move, t)}</span>
        </Fragment>
      ))}
    </p>
  );
}

const MOVE_ICON: Record<MoveKind, typeof ArrowUp> = {
  up: ArrowUp,
  down: ArrowDown,
  in: LogIn,
  out: LogOut,
  category: ArrowRight,
};

/**
 * What a what-if moves, one line per feature, computed by code: « REQ-12 Titre · n° 5 → n° 2 · Should → Must · entre
 * dans le prochain sprint », then where the next-sprint line goes. The page's simulation and René's proposals read the
 * same list.
 */
export function MovesList({
  moves,
  cutBefore,
  cutAfter,
  t,
}: {
  moves: readonly MoveView[];
  cutBefore: number;
  cutAfter: number;
  t: Dictionary;
}) {
  const w = t.plan.whatIf;
  return (
    <div className="flex flex-col gap-2 text-sm">
      {moves.length === 0 ? (
        <p className="text-muted-foreground">{w.noMoves}</p>
      ) : (
        <ul className="flex flex-col gap-1.5">
          {moves.map((move) => {
            const kind = moveKind(move);
            const Icon = MOVE_ICON[kind];
            return (
              <li key={move.request_id} className="flex flex-wrap items-center gap-x-2 gap-y-0.5">
                <Icon
                  className={cn("size-3.5 shrink-0", kind === "up" || kind === "in" ? "text-ok" : kind === "category" ? "text-muted-foreground" : "text-warn")}
                  aria-label={w.move[kind]}
                />
                <PanelLink
                  to={{ kind: "request", id: move.request_id }}
                  className="rounded underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
                >
                  <ObjectKey type="request" id={move.request_id} className="text-xs" />{" "}
                  <span lang="fr">{move.title}</span>
                </PanelLink>
                <span className="text-xs text-muted-foreground">
                  <Num>
                    {move.before_position !== null ? w.position(move.before_position) : "—"} →{" "}
                    {move.after_position !== null ? w.position(move.after_position) : "—"}
                  </Num>
                  {move.before_category !== move.after_category && (
                    <>
                      {" · "}
                      {move.before_category ? t.plan.category[move.before_category] : "—"} →{" "}
                      {move.after_category ? t.plan.category[move.after_category] : "—"}
                    </>
                  )}
                </span>
                {move.crossed && <SignalBadge signal="info">{w.crossed[move.crossed]}</SignalBadge>}
              </li>
            );
          })}
        </ul>
      )}
      <p className="text-xs text-muted-foreground">{w.cutLine(cutBefore, cutAfter)}</p>
    </div>
  );
}
