"use client";

import { useState, type ReactNode } from "react";
import { RotateCcw } from "lucide-react";
import { ReneHero, type ReneIntro } from "@/components/kit/rene-hero";
import { ReneMark, ReneSent, useReneHover, type ReneMotion } from "@/components/kit/rene-mark";
import { Button } from "@/components/ui/button";

/*
 * The live cells of `/kit-preview/rene-mark`: what needs a press or a pointer (replay an intro or the sent pulse,
 * stop a loop and watch it finish its cycle, hover the launcher's four). English, like the rest of the page.
 */

function Replay({ onPress, label = "Replay" }: { onPress: () => void; label?: string }) {
  return (
    <Button type="button" size="xs" variant="outline" onClick={onPress}>
      <RotateCcw aria-hidden />
      {label}
    </Button>
  );
}

/** An intro on the stacked hero, played once; Replay mounts it again. */
export function IntroCell({ intro, size, id }: { intro: ReneIntro; size: number; id: string }) {
  const [take, setTake] = useState(0);
  return (
    <figure id={id} className="flex flex-col items-center gap-3">
      <div className="rounded-xl border px-12 py-8">
        <ReneHero key={take} intro={intro} name="René" tagline="le copilote des Product Owners de Cadenza" size={size} />
      </div>
      <figcaption className="flex items-center gap-3 font-mono text-[11px] text-muted-foreground">
        intro-{intro}, {size} px
        <Replay onPress={() => setTake((n) => n + 1)} />
      </figcaption>
    </figure>
  );
}

/** The sent pulse beside the product's line, once; Replay mounts it again. */
export function SentCell() {
  const [take, setTake] = useState(0);
  return (
    <figure id="sent" className="flex flex-col items-start gap-3">
      <p lang="fr" className="flex items-center gap-1.5 text-xs text-ok">
        <ReneSent key={take} />
        Envoyée dans Plane : CAD-17
      </p>
      <figcaption className="flex items-center gap-3 font-mono text-[11px] text-muted-foreground">
        extra-sent, 16 px
        <Replay onPress={() => setTake((n) => n + 1)} />
      </figcaption>
    </figure>
  );
}

/** A loop and its clean stop: press Stop, the petals finish the cycle in progress and rest (no snap). */
export function StopCell() {
  const [motion, setMotion] = useState<ReneMotion>("working");
  const running = motion !== "rest";
  return (
    <figure id="stop" className="flex flex-col items-start gap-3">
      <div className="flex items-end gap-6">
        <ReneMark size={64} motion={motion} />
        <ReneMark size={16} motion={motion} />
      </div>
      <figcaption className="flex items-center gap-3 font-mono text-[11px] text-muted-foreground">
        {running ? "working" : "rest"}
        <Button type="button" size="xs" variant="outline" onClick={() => setMotion(running ? "rest" : "working")}>
          {running ? "Stop" : "Start"}
        </Button>
      </figcaption>
    </figure>
  );
}

/** The launcher pill's look (chat-window.tsx), its four playing the hover wave (`extra-hover-wave`) under a mouse. */
export function LauncherCell({ children }: { children: ReactNode }) {
  const pointer = useReneHover();
  return (
    <figure id="launcher" className="flex flex-col items-start gap-3">
      <span
        data-launcher
        {...pointer.bind}
        className="inline-flex h-10 items-center gap-2 rounded-full border border-ai/25 bg-background bg-linear-to-r from-ai/[0.08] via-ai/[0.03] to-transparent pr-3 pl-3.5 text-sm font-medium shadow-[0_6px_20px_-8px_rgb(0_0_0/0.25)] select-none hover:border-ai/40 hover:from-ai/[0.12] dark:border-ai/30 dark:from-ai/[0.14] dark:via-ai/[0.05] dark:shadow-[0_8px_24px_-8px_rgb(0_0_0/0.8)]"
      >
        <ReneMark size={16} hover={pointer.hover} />
        {children}
      </span>
      <figcaption className="font-mono text-[11px] text-muted-foreground">launcher, hover: extra-hover-wave</figcaption>
    </figure>
  );
}
