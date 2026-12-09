"use client";

import { Fragment } from "react";
import { ChevronRight } from "lucide-react";
import { useT } from "@/components/locale";
import type { RequestDetail } from "@/lib/product";
import { cn } from "@/lib/utils";
import { FadeRow } from "./fade-row";
import { PanelChip } from "./object-chip";

/*
 * The breadcrumb of a full page (TU.3, as chips since TU.9; owner, 2026-12-08: parents only). It names what the
 * object sits under, never what sits under it: a request « TH-1 › REQ-1 », a story « TH-1 › REQ-1 › US-1 »; a theme
 * has none (its requests, stories and work items are listed in the page's body). Each step is the chat's chip
 * (object-chip.tsx), the current one filled and no link; the others open in the side panel. One line, no scrollbar:
 * its edges fade where there is more (`FadeRow`). Inside the panel the
 * breadcrumb is the PO's own path instead (`PanelTrail`, panel-trail.tsx).
 */

export type ChainStep =
  | { kind: "theme"; id: number; label: string }
  | { kind: "request"; id: number }
  | { kind: "story"; id: number };

type Kind = ChainStep["kind"];

/** A request's parents and itself: its theme, then the request. */
export function requestChain(request: Pick<RequestDetail, "id" | "theme">): ChainStep[] {
  const steps: ChainStep[] = [];
  if (request.theme) steps.push({ kind: "theme", id: request.theme.id, label: request.theme.label });
  steps.push({ kind: "request", id: request.id });
  return steps;
}

export function ChainBreadcrumb({
  steps,
  current,
  className,
}: {
  steps: readonly ChainStep[];
  /** The object on screen: its chip filled, marked as the current step. */
  current: Kind;
  className?: string;
}) {
  const t = useT();
  if (steps.length < 2) return null; // an object alone is no chain
  return (
    <nav aria-label={t.objects.chain.label} className={cn("min-w-0 text-sm", className)}>
      <FadeRow deps={steps.length}>
        {steps.map((step, i) => (
          <Fragment key={`${step.kind}:${step.id}`}>
            {i > 0 && (
              <li aria-hidden className="flex shrink-0">
                <ChevronRight className="size-3.5 opacity-60" />
              </li>
            )}
            <li className="flex shrink-0 items-center gap-1">
              <PanelChip
                type={step.kind}
                id={step.id}
                fallback={step.kind === "theme" ? step.label : null}
                current={step.kind === current}
              />
            </li>
          </Fragment>
        ))}
      </FadeRow>
    </nav>
  );
}
