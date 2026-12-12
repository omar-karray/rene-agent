"use client";

import { useState, useSyncExternalStore, type ReactNode } from "react";
import { Check, Copy, Moon, RotateCcw, Sun } from "lucide-react";
import { Button } from "@/components/ui/button";
import { TooltipProvider } from "@/components/ui/tooltip";
import { DARK_CLASS } from "@/lib/theme";
import { cn } from "@/lib/utils";
import { SentSection, WaitingSection } from "./card-sections";
import { DocsSection } from "./docs-section";
import { LauncherSection } from "./launcher-section";
import { NewChatSection } from "./new-chat-section";
import { summary } from "./picks";
import { usePicks } from "./picks-store";
import type { SectionProps } from "./section-props";
import { SignInSection } from "./sign-in-section";
import { WorkingSection } from "./working-section";

/*
 * René's motion lab (`/kit-preview/motion`, temporary): every animation of the port's final set, live, in its real
 * place, so the owner seals the logo's motion in one pick. One row of global controls (theme, simulated reduced motion,
 * « Mes choix » and its line to copy), then the seven moments, each with its switcher and Replay or Stop.
 */

/** The class that applies the spec's reduced-motion rules without the OS setting (motion-lab.css). */
export const REDUCED_CLASS = "motion-lab-reduced";

export function MotionLabView({
  picks,
  onPick,
  reduced,
  onReduced,
  controls,
}: SectionProps & { onReduced: (reduced: boolean) => void; controls?: ReactNode }) {
  const props: SectionProps = { picks, onPick, reduced };
  return (
    <TooltipProvider>
      <div lang="en" className={cn("motion-lab flex w-full flex-col", reduced && REDUCED_CLASS)} data-reduced={reduced || undefined}>
        <div className="z-10 border-b bg-background/95 backdrop-blur md:sticky md:top-0">
          <div className="mx-auto flex w-full max-w-6xl flex-wrap items-center gap-x-4 gap-y-2 px-8 py-3">
            <h1 className="mr-2 text-base font-semibold tracking-tight">René&apos;s motion lab</h1>
            {controls}
            <label className="flex items-center gap-2 text-xs text-muted-foreground">
              <input
                type="checkbox"
                checked={reduced}
                onChange={(e) => onReduced(e.target.checked)}
                className="size-3.5 accent-[var(--ai)]"
                data-reduced-toggle
              />
              Simulate reduced motion
            </label>
            <Summary line={summary(picks)} />
          </div>
        </div>
        <div className="mx-auto flex w-full max-w-6xl flex-col gap-10 px-8 pt-6 pb-24">
          <SignInSection {...props} />
          <NewChatSection {...props} />
          <WorkingSection {...props} />
          <WaitingSection {...props} />
          <SentSection {...props} />
          <LauncherSection {...props} />
          <DocsSection {...props} />
        </div>
      </div>
    </TooltipProvider>
  );
}

/** « Mes choix »: the one line to copy. */
function Summary({ line }: { line: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="flex min-w-0 basis-full items-center gap-2" data-summary>
      <span className="shrink-0 text-xs font-medium">Mes choix</span>
      <code className="min-w-0 flex-1 truncate rounded-md border bg-muted/40 px-2 py-1 font-mono text-[11px]" title={line} data-summary-line>
        {line}
      </code>
      <Button
        type="button"
        size="xs"
        variant="outline"
        onClick={() => {
          void navigator.clipboard?.writeText(line).then(() => {
            setCopied(true);
            window.setTimeout(() => setCopied(false), 1500);
          });
        }}
      >
        {copied ? <Check aria-hidden /> : <Copy aria-hidden />}
        {copied ? "Copied" : "Copy"}
      </Button>
    </div>
  );
}

// The theme for this page only: the lab flips `.dark` on <html> without storing it, so the product keeps the PO's choice.
function subscribeTheme(onChange: () => void) {
  const observer = new MutationObserver(onChange);
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });
  return () => observer.disconnect();
}
const isDark = () => document.documentElement.classList.contains(DARK_CLASS);

export function MotionLab() {
  const { picks, pick, reset } = usePicks();
  const [reduced, setReduced] = useState(false);
  const dark = useSyncExternalStore(subscribeTheme, isDark, () => true);
  return (
    <MotionLabView
      picks={picks}
      onPick={pick}
      reduced={reduced}
      onReduced={setReduced}
      controls={
        <>
          <Button
            type="button"
            size="xs"
            variant="outline"
            onClick={() => document.documentElement.classList.toggle(DARK_CLASS, !dark)}
            data-theme-toggle
          >
            {dark ? <Sun aria-hidden /> : <Moon aria-hidden />}
            {dark ? "Light" : "Dark"}
          </Button>
          <Button type="button" size="xs" variant="ghost" onClick={reset} data-reset>
            <RotateCcw aria-hidden />
            Recommended set
          </Button>
        </>
      }
    />
  );
}
