"use client";

import { useState, type ReactNode } from "react";
import { Play, RotateCcw, Square } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { choiceLabel, moment, type Choice, type MomentId } from "./picks";
import { reneStop } from "./stop";

/*
 * The lab's own controls (English, like every kit-preview page): a moment's switcher (the ids' labels, the designer's
 * pick marked « recommandé »), Replay for a one-shot, Stop / Start for a loop, and the frame of a section.
 */

/** One pick per moment, side by side; the recommended one says so. */
export function Switcher({
  momentId,
  value,
  onChange,
}: {
  momentId: MomentId;
  value: Choice;
  onChange: (choice: Choice) => void;
}) {
  const m = moment(momentId);
  return (
    <div className="flex flex-wrap items-center gap-2">
      <span className="text-xs font-medium text-muted-foreground">{m.title}</span>
      <div role="radiogroup" aria-label={m.title} className="inline-flex flex-wrap rounded-lg border p-0.5" data-switcher={momentId}>
        {m.options.map((option) => {
          const on = option === value;
          return (
            <button
              key={option}
              type="button"
              role="radio"
              aria-checked={on}
              title={option}
              data-choice={option}
              onClick={() => onChange(option)}
              className={cn(
                "flex h-7 items-center gap-1.5 rounded-md px-2.5 text-xs transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring/40",
                on ? "bg-muted font-medium text-foreground" : "text-muted-foreground hover:text-foreground",
              )}
            >
              {choiceLabel(momentId, option)}
              {option === m.recommended && (
                <span className="rounded-full border border-ai/30 px-1.5 text-[10px] leading-4 font-normal text-ai">recommandé</span>
              )}
            </button>
          );
        })}
      </div>
    </div>
  );
}

/** A take: `play` counts the mounts (a new value remounts the marks), `stopped` once Stop was pressed. */
export type TakeState = { play: number; stopped: boolean };

/** Replay (a one-shot) and Start (a loop after Stop): a fresh mount. Stop: the loops finish their cycle and rest. */
export function nextTake(state: TakeState, action: "replay" | "stop"): TakeState {
  return action === "replay" ? { play: state.play + 1, stopped: false } : { ...state, stopped: true };
}

/**
 * A take of the marks drawn inside `[data-take={name}]` in one section: `play` remounts them (Replay, Start); Stop lets
 * every loop there finish the cycle it is in (`reneStop`) and rest.
 */
export function useTake(name: string) {
  const [state, setState] = useState<TakeState>({ play: 0, stopped: false });
  return {
    name,
    ...state,
    replay: () => setState((s) => nextTake(s, "replay")),
    stop: (from: Element) => {
      const section = from.closest("[data-section]");
      section?.querySelectorAll(`[data-take="${name}"]`).forEach((el) => reneStop(el));
      setState((s) => nextTake(s, "stop"));
    },
  };
}

export type Take = ReturnType<typeof useTake>;

export function ReplayButton({ take, label = "Replay" }: { take: Take; label?: string }) {
  return (
    <Button type="button" size="xs" variant="outline" onClick={take.replay} data-replay={take.name}>
      <RotateCcw aria-hidden />
      {label}
    </Button>
  );
}

/** Stop (the clean stop: the cycle in progress ends at rest), then Start (a fresh take). Nothing loops: disabled. */
export function LoopButton({ take, disabled }: { take: Take; disabled?: boolean }) {
  return take.stopped ? (
    <Button type="button" size="xs" variant="outline" onClick={take.replay} disabled={disabled} data-start={take.name}>
      <Play aria-hidden />
      Start
    </Button>
  ) : (
    <Button
      type="button"
      size="xs"
      variant="outline"
      onClick={(event) => take.stop(event.currentTarget)}
      disabled={disabled}
      data-stop={take.name}
    >
      <Square aria-hidden />
      Stop
    </Button>
  );
}

export type SourceKind = "real" | "replica" | "mock";

const SOURCE: Record<SourceKind, string> = {
  real: "border-ok/40 text-ok",
  replica: "border-warn/40 text-warn",
  mock: "border-border text-muted-foreground",
};

/** A section: its number and title, where its screen comes from, its switchers and buttons, then the screen. */
export function LabSection({
  id,
  n,
  title,
  source,
  note,
  controls,
  children,
}: {
  id: string;
  n: number;
  title: string;
  source: SourceKind;
  /** One line: what is the product's own and what the lab stands in for. */
  note: string;
  controls: ReactNode;
  children: ReactNode;
}) {
  return (
    <section id={id} aria-labelledby={`${id}-title`} className="flex flex-col gap-4 border-t pt-8" data-section={id}>
      <header className="flex flex-col gap-1.5">
        <div className="flex flex-wrap items-center gap-2">
          <h2 id={`${id}-title`} className="text-base font-semibold tracking-tight">
            <span className="mr-2 font-mono text-muted-foreground tabular-nums">{n}</span>
            {title}
          </h2>
          <span className={cn("rounded-full border px-2 text-[11px] leading-5", SOURCE[source])} data-source={source}>
            {source}
          </span>
        </div>
        <p className="max-w-3xl text-xs text-muted-foreground">{note}</p>
      </header>
      <div className="flex flex-wrap items-center gap-x-5 gap-y-2">{controls}</div>
      {children}
    </section>
  );
}

/** Its children enlarged three times (`zoom`: the vector marks stay sharp), so a 16 px loop can be read. */
export function CloseUp({ label, children }: { label: string; children: ReactNode }) {
  return (
    <figure className="flex flex-col gap-2">
      <div className="rounded-xl border bg-canvas p-3">
        <div className="flex flex-col items-start gap-2" style={{ zoom: 3 }}>
          {children}
        </div>
      </div>
      <figcaption className="text-[11px] text-muted-foreground">{label}</figcaption>
    </figure>
  );
}
