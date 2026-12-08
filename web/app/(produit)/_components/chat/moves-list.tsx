"use client";

import { ArrowRight } from "lucide-react";
import { useLocale, useT } from "@/components/locale";
import { Badge } from "@/components/ui/badge";
import type { MoveView, PreviewView } from "@/lib/assistant";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatNumber } from "@/lib/i18n/locale";
import { RefChip } from "./refs";

/**
 * What a priority change does to the plan (René v2.3), as code computed it (`ranking.preview`): the cut line before and
 * after, then each request that moves, its position before → after and whether it enters or leaves the next sprint.
 * Shown under a priority proposal's card (what applying would do) and alone after « Simuler le classement » (a
 * simulation: nothing changed). When the PO's pinned-in points would exceed the sprint's, it says so (ADR-092). Every
 * number here is code's: neutral ink, never René's violet.
 */
export function MovesList({ preview, simulation = false }: { preview: PreviewView; simulation?: boolean }) {
  const t = useT();
  const locale = useLocale();
  const m = t.chat.moves;
  const capacity = preview.horizon.next_sprint_points;
  return (
    <section aria-label={m.label} className="flex flex-col gap-1.5 text-xs">
      <p className="text-muted-foreground">
        {simulation ? m.simulation : m.proposed}{" "}
        <span className="tabular-nums">· {m.cutLine(preview.cut_line_before, preview.cut_line_after)}</span>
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
    </section>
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
        <Badge variant={move.crossed === "into_next_sprint" ? "secondary" : "outline"}>{m.crossed[move.crossed]}</Badge>
      )}
    </li>
  );
}
