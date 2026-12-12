"use client";

import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";

/**
 * Where the person is in a short sequence, and the sequence's own controls, on one quiet line (the owner's pick,
 * 2026-12-11): the dots (done, current, to come), the progress in words, the item's key chip, the step in words, then
 * on the right the controls (« Skip », « Stop »), muted ghost buttons: the icon alone by default (`labels="icons"`, its
 * name as its aria-label and in its tooltip), so the whole bar holds on one line at the chat's narrow width (the owner,
 * 2026-12-12), or the icon and its word (`labels="words"`). Each control's tooltip says what it does. A `loud` control
 * (« Resume », after « Stop ») takes the inverted look and keeps its word: the line's only call.
 *
 * `placement`: `footer` inside a card's footer band (the band gives the padding), `below` under the card.
 * Above `MAX_DOTS` items the dots are dropped and the words remain.
 */
export const MAX_DOTS = 8;

export type StepControl = {
  id: string;
  label: string;
  /** What it does, in the tooltip. */
  hint: string;
  icon: LucideIcon;
  onPress: () => void;
  loud?: boolean;
};

export type StepPosition = { current: number; total: number };

export function StepBar({
  position,
  progress,
  item,
  step,
  controls = [],
  labels = "icons",
  placement = "below",
  disabled = false,
  className,
}: {
  /** 1-based: the current item and how many there are; draws the dots. */
  position?: StepPosition | null;
  /** The progress in words (« Item 1 of 3 »). */
  progress?: ReactNode;
  /** The current item's key chip. */
  item?: ReactNode;
  /** The step inside the item, in words (« Proposal 1 of 2 »). */
  step?: ReactNode;
  controls?: readonly StepControl[];
  /** Icons alone by default, in a footer as under a card; `words` adds each control's word beside its icon. */
  labels?: "words" | "icons";
  placement?: "footer" | "below";
  disabled?: boolean;
  className?: string;
}) {
  return (
    <div
      data-slot="step-bar"
      data-placement={placement}
      className={cn(
        "flex flex-wrap items-center gap-x-2 gap-y-1 text-[11px] leading-4 text-muted-foreground",
        placement === "below" && "px-0.5",
        className,
      )}
    >
      {position && position.total > 1 && position.total <= MAX_DOTS && <StepDots position={position} />}
      {progress != null && <span className="tabular-nums">{progress}</span>}
      {item}
      {step != null && <span className="tabular-nums">· {step}</span>}
      {controls.length > 0 && (
        <span className="ml-auto flex items-center gap-0.5">
          {controls.map((c) => (
            <StepButton key={c.id} control={c} labels={labels} disabled={disabled} />
          ))}
        </span>
      )}
    </div>
  );
}

/** The dots: done in the muted ink, the current one a longer bar in the foreground, the ones to come faint. */
export function StepDots({ position }: { position: StepPosition }) {
  return (
    <span aria-hidden data-slot="step-dots" className="flex items-center gap-[3px]">
      {Array.from({ length: position.total }, (_, i) => {
        const n = i + 1;
        const state = n < position.current ? "done" : n === position.current ? "current" : "next";
        return (
          <span
            key={n}
            data-state={state}
            className={cn(
              "h-1.5 rounded-full",
              state === "current" ? "w-3.5 bg-foreground" : "w-1.5",
              state === "done" && "bg-muted-foreground",
              state === "next" && "bg-dot-off",
            )}
          />
        );
      })}
    </span>
  );
}

function StepButton({ control, labels, disabled }: { control: StepControl; labels: "words" | "icons"; disabled: boolean }) {
  const Icon = control.icon;
  const iconOnly = labels === "icons" && !control.loud;
  const button = (
    <Button
      type="button"
      size={iconOnly ? "icon-xs" : "xs"}
      variant={control.loud ? "default" : "ghost"}
      aria-label={iconOnly ? control.label : undefined}
      disabled={disabled}
      onClick={control.onPress}
      className={cn(!control.loud && "text-muted-foreground")}
    >
      <Icon aria-hidden />
      {!iconOnly && control.label}
    </Button>
  );
  return (
    <Tooltip delayDuration={300}>
      <TooltipTrigger asChild>{button}</TooltipTrigger>
      <TooltipContent side="top">{control.hint}</TooltipContent>
    </Tooltip>
  );
}
