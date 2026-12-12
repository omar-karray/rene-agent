"use client";

import { useRef, useState } from "react";
import { Play } from "lucide-react";
import { Button } from "@/components/ui/button";
import { fr } from "@/lib/i18n/fr";
import { cn } from "@/lib/utils";
import { CloseUp, LabSection, LoopButton, Switcher, useTake } from "./controls";
import { LabMark, markMotion } from "./lab-mark";
import { TODAY, variantOf } from "./picks";
import type { SectionProps } from "./section-props";
import { variant } from "./variants";

const t = fr;

/** The launcher's classes (chat-window.tsx `Launcher`), placed in the flow instead of fixed bottom left. */
const PILL =
  "inline-flex h-10 items-center gap-2 rounded-full border border-ai/25 bg-background bg-linear-to-r from-ai/[0.08] via-ai/[0.03] to-transparent hover:border-ai/40 hover:from-ai/[0.12] dark:border-ai/30 dark:from-ai/[0.14] dark:via-ai/[0.05] pr-3 pl-3.5 text-sm font-medium select-none shadow-[0_6px_20px_-8px_rgb(0_0_0/0.25)] outline-none hover:shadow-[0_10px_24px_-8px_rgb(0_0_0/0.3)] dark:shadow-[0_8px_24px_-8px_rgb(0_0_0/0.8)] focus-visible:ring-3 focus-visible:ring-ai/40 transition-[box-shadow,transform] hover:-translate-y-px motion-reduce:transition-none motion-reduce:hover:translate-y-0";

/**
 * 6 · The chat launcher: the pill as the product draws it, idle (« Demander à René », its shortcut) with the hover turn
 * on its four, and streaming (« Réponse en cours… », the violet dot) with the small working loop. Hover the idle pill,
 * or press « Play once » (the port's `rene-play`).
 */
export function LauncherSection({ picks, onPick, reduced }: SectionProps) {
  const small = useTake("launcher-small");
  const [take, setTake] = useState(0);
  const [playing, setPlaying] = useState(false);
  const timer = useRef<number | null>(null);
  const hover = variantOf(picks.hover);
  // The streaming pill plays the small working pick; « today's » is the slow wave there too (ReneMark).
  const streaming = picks.small === TODAY ? "waiting-small-wave" : variantOf(picks.small);

  function playOnce() {
    if (timer.current !== null) window.clearTimeout(timer.current);
    setTake((n) => n + 1);
    setPlaying(true);
    timer.current = window.setTimeout(() => setPlaying(false), hover ? variant(hover).duration_ms + 100 : 0);
  }

  const idle = (
    <span className={PILL} data-replica="launcher" data-hover-target>
      <LabMark
        shape="four"
        variantId={hover}
        size={16}
        play={take}
        reduced={reduced}
        className={cn(playing && "rene-play")}
      />
      <span>{t.chat.launcher}</span>
      <kbd className="rounded border bg-muted px-1.5 py-0.5 font-mono text-[10px] text-muted-foreground">⌘K</kbd>
    </span>
  );
  const running = (
    <span className={PILL} data-replica="launcher" data-take="launcher-small">
      <LabMark shape="four" variantId={streaming} size={16} play={small.play} reduced={reduced} />
      <span>{t.chat.launcherStreaming}</span>
      <span aria-hidden className="size-2 rounded-full bg-ai" />
    </span>
  );
  return (
    <LabSection
      id="launcher"
      n={6}
      title="Chat launcher"
      source="replica"
      note="The floating launcher's own classes and words (chat-window.tsx), in the flow instead of fixed bottom left: the real one lives in the chat's provider. Idle, its four turns 90° once on hover; streaming, it plays the small working pick."
      controls={
        <>
          <Switcher momentId="hover" value={picks.hover} onChange={(c) => onPick("hover", c)} />
          <Button type="button" size="xs" variant="outline" onClick={playOnce} disabled={!hover || reduced} data-play-once>
            <Play aria-hidden />
            Play once
          </Button>
          <span className="text-xs text-muted-foreground">Streaming pill: the « {picks.small} » pick of section 3</span>
          <LoopButton take={small} disabled={markMotion(streaming, reduced) !== "loop"} />
        </>
      }
    >
      <div className="flex flex-wrap items-start gap-8">
        <div className="flex flex-col items-start gap-4 rounded-xl border bg-canvas p-6">
          {idle}
          {running}
        </div>
        <CloseUp label="Close-up, × 3: hover the idle pill">
          {idle}
          {running}
        </CloseUp>
      </div>
    </LabSection>
  );
}
