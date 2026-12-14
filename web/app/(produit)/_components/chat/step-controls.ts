import { Pause, Play, SkipForward } from "lucide-react";
import type { StepControl } from "@/components/kit/card/step-bar";

/*
 * A guided loop's own controls on its step bar (the analysis, the backlog's cleanup): « Passer », « Arrêter »,
 * « Reprendre ». Each loop says them in its words and what each does (its dictionary's `said` and `hints`).
 */

/** A guided loop's own controls: « Passer », « Arrêter », « Reprendre ». */
export type Aside = "skip" | "stop" | "resume";

const ASIDE_ICONS = { skip: SkipForward, stop: Pause, resume: Play } as const;

/**
 * The step bar's controls (the owner's pick, 2026-12-12): « Passer » and « Arrêter » as icons alone, their word in the
 * aria-label and the tooltip with what each does; « Reprendre », after a stop, the bar's only loud control, its word kept.
 */
export function asideControls(
  aside: readonly Aside[],
  words: { said: Record<Aside, string>; hints: Record<Aside, string> },
  press: (action: Aside) => void,
): StepControl[] {
  return aside.map((action) => ({
    id: action,
    label: words.said[action],
    hint: words.hints[action],
    icon: ASIDE_ICONS[action],
    onPress: () => press(action),
    loud: action === "resume",
  }));
}

