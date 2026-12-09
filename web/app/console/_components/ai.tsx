import type { ReactNode } from "react";
import { Sparkles } from "lucide-react";
import { shortModel } from "@/lib/health";
import { cn } from "@/lib/utils";

/*
 * René's violet in the console: whatever the model produced (a theme's name and summary, a model call's answer, the
 * model of a run) carries the `--ai` accent; what code computed (counts, durations) stays neutral. The same tokens
 * and shapes as the product's `AiText` / `AiLabel` / `AiBlock` ((produit)/_components/ai.tsx), kept here rather than
 * imported: those read the product locale (French by default) for their screen-reader words and live in the
 * product's route group, and the console is English only (ADR-025). They are a few class lists, not logic.
 */

/** The violet pill: a model, or a short tag on something the model did. */
export function AiLabel({ children, className, title }: { children: ReactNode; className?: string; title?: string }) {
  return (
    <span
      title={title}
      className={cn(
        "inline-flex h-5 shrink-0 items-center gap-1 rounded-full bg-ai-muted px-1.5 text-[11px] leading-none font-medium whitespace-nowrap text-ai ring-1 ring-ai/15 ring-inset",
        className,
      )}
    >
      <Sparkles className="size-3" aria-hidden />
      {children}
    </span>
  );
}

/** « ✦ local · gemma-4-26b-a4b-qat »: the model a run used, or the one an action will use. */
export function ModelChip({ provider, model, className }: { provider: string | null; model: string; className?: string }) {
  const name = shortModel(model);
  return (
    <AiLabel className={cn("max-w-full", className)} title={provider ? `${provider} · ${model}` : model}>
      <span className="truncate">{provider ? `${provider} · ${name}` : name}</span>
    </AiLabel>
  );
}

/** A short text the model wrote (a theme's name): a violet spark before it. Generated content is French. */
export function AiText({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <span className={cn("inline", className)}>
      <Sparkles className="mr-1 -mt-0.5 inline size-3 text-ai" aria-label="written by the model" role="img" />
      <span lang="fr">{children}</span>
    </span>
  );
}

/** A block the model wrote (a summary, an answer): a thin violet rule on its left. */
export function AiBlock({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={cn("border-l-2 border-ai/40 pl-3", className)}>{children}</div>;
}
