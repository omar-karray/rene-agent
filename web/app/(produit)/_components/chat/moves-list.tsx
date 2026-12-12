"use client";

import { ArrowRight, ListOrdered } from "lucide-react";
import { usePathname, useRouter } from "next/navigation";
import { useLocale, useT } from "@/components/locale";
import { InfoChip } from "@/components/kit/info-chip";
import { Button } from "@/components/ui/button";
import type { MoveView, PreviewView } from "@/lib/assistant";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatNumber } from "@/lib/i18n/locale";
import type { WhatIfAsked } from "@/lib/plan";
import { handOffSimulation } from "@/lib/plan-handoff";
import { trialHorizon } from "@/lib/simulation-lines";
import { useChat } from "./chat-context";
import { RefChip } from "./refs";

/**
 * What a priority change does to the plan (René v2.3), as code computed it (`ranking.preview`): a trial horizon, the
 * next sprint's line before and after (in the conversation map's words, §2.2 B), then each request that moves, its position before → after and whether it enters or leaves the next sprint.
 * Shown under a priority proposal's card (what applying would do) and alone after « Simuler le classement » (a
 * simulation: nothing changed). When the PO's pinned-in points would exceed the sprint's, it says so (ADR-092). Every
 * number here is code's: neutral ink, never René's violet. A simulation offers « Voir sur le plan » (TU.12): the same
 * what-if, opened on the Priorisation screen.
 */
export function MovesList({ preview, simulation = false }: { preview: PreviewView; simulation?: boolean }) {
  const t = useT();
  const locale = useLocale();
  const m = t.chat.moves;
  const capacity = preview.horizon.next_sprint_points;
  // Another horizon than the strategy's (« et sur 2 sprints ? »): said first, as the conversation map says it (§2.2 B).
  const trial = trialHorizon(preview.horizon);
  return (
    <section aria-label={m.label} className="flex flex-col gap-1.5 text-xs">
      <p className="text-muted-foreground">
        {simulation ? m.simulation : m.proposed}
        {trial && <span className="tabular-nums"> {m.horizon(trial.sprints, formatNumber(trial.points, locale, 1))}</span>}{" "}
        <span className="tabular-nums">{m.cutLine(preview.cut_line_before, preview.cut_line_after)}</span>
      </p>
      {preview.moves.length === 0 ? (
        <p className="text-muted-foreground">{m.none}</p>
      ) : (
        <ul className="flex flex-col divide-y rounded-md border">
          {preview.moves.map((move) => (
            <Move key={move.request_id} move={move} t={t} />
          ))}
        </ul>
      )}
      {preview.pinned_over_capacity && typeof capacity === "number" && (
        <p className="text-warn">
          {t.plan.pin.overCapacity(
            formatNumber(preview.pinned_points ?? 0, locale, 1),
            formatNumber(capacity, locale, 1),
          )}
        </p>
      )}
      {simulation && preview.request && <ShowOnPlan asked={preview.request} t={t} />}
    </section>
  );
}

const PLAN_PATH = "/priorisation";

/**
 * « Voir sur le plan »: René's what-if handed to the Priorisation screen, which opens it as its own simulation (the
 * moves on the rows, « Appliquer » or « Abandonner »). Product only: the console's bench has no plan beside it.
 */
function ShowOnPlan({ asked, t }: { asked: WhatIfAsked; t: Dictionary }) {
  const chat = useChat();
  const router = useRouter();
  const pathname = usePathname();
  if (!chat) return null;
  const show = () => {
    handOffSimulation(asked);
    chat.yieldToPage(); // a phone's bottom sheet steps down to show the plan
    if (pathname !== PLAN_PATH) router.push(PLAN_PATH);
  };
  return (
    <Button variant="outline" size="xs" className="self-start" onClick={show} title={t.chat.moves.showOnPlanHint}>
      <ListOrdered aria-hidden />
      {t.chat.moves.showOnPlan}
    </Button>
  );
}

function Move({ move, t }: { move: MoveView; t: Dictionary }) {
  const m = t.chat.moves;
  const category = (value: string | null) => (value === null ? null : (m.categories[value] ?? value));
  const before = category(move.before_category);
  const after = category(move.after_category);
  return (
    <li className="flex flex-wrap items-center gap-x-2 gap-y-1 px-2 py-1.5">
      {/* The chip opens the request in the side panel, its title read by code from the plan. */}
      <RefChip value={{ type: "request", id: move.request_id }} label={move.title} className="min-w-0" />
      <span className="ml-auto flex items-center gap-1 tabular-nums text-muted-foreground">
        {m.position(move.before_position)}
        <ArrowRight className="size-3" aria-hidden />
        <span className="text-foreground">{m.position(move.after_position)}</span>
      </span>
      {before !== after && after !== null && (
        <span className="text-muted-foreground">{m.positions(before ?? "—", after)}</span>
      )}
      {move.crossed && (
        <InfoChip>{m.crossed[move.crossed]}</InfoChip>
      )}
    </li>
  );
}
