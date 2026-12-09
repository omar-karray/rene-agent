import type { ReactNode } from "react";
import { FlaskConical, Sparkles } from "lucide-react";
import { shortModel } from "@/lib/health";
import { cn } from "@/lib/utils";

/*
 * The generators' amber (TC.13, TC.25). The dataset generator and the assistant workbench are dev tools outside René:
 * what they write (fictional feedback, questions for René's eval) and the model that wrote it carry `--gen`, so it is
 * never read as René's own work, which keeps his violet (`ai.tsx`). The product shows it once: Flux's « Recevoir un
 * retour client » modal, whose feedback the generator agent writes (ADR-109). The same shapes as
 * `ai.tsx`, another ink: a few class lists, not logic. Amber is an accent here (a mark, a rule, the primary action),
 * never a fill of the page.
 */

/** The generators' primary action (Generate, Load accepted, Write the set): the one amber button of a section. */
export const GEN_ACTION = "bg-gen text-gen-foreground hover:bg-gen/90 focus-visible:ring-gen/40";

/** The generators' mark: in the console's menu and before each generator's title. */
export function GeneratorMark({ className }: { className?: string }) {
  return <FlaskConical className={cn("size-3.5 text-gen", className)} aria-hidden />;
}

/**
 * A Playground page's title: its name, the amber mark and its tag, then one paragraph. The tag says where the tool
 * stands: « dev tool · outside René » (the dataset generator), « dev tool · benches René » (the assistant workbench).
 */
export function GeneratorHeader({
  title,
  tag = "dev tool · outside René",
  children,
}: {
  title: string;
  tag?: string;
  children: ReactNode;
}) {
  return (
    <div className="space-y-1">
      <h1 className="flex items-center gap-2 text-xl font-semibold tracking-tight">
        <GeneratorMark className="size-4" />
        {title}
        <span className="rounded border border-dashed border-gen/50 px-1.5 py-0.5 font-mono text-[10px] font-normal text-gen">
          {tag}
        </span>
      </h1>
      <p className="max-w-3xl text-sm text-muted-foreground">{children}</p>
    </div>
  );
}

/** The amber pill: the model a generator runs on, or a short tag on what it drafted. */
export function GenLabel({ children, className, title }: { children: ReactNode; className?: string; title?: string }) {
  return (
    <span
      title={title}
      className={cn(
        "inline-flex h-5 shrink-0 items-center gap-1 rounded-full bg-gen-muted px-1.5 text-[11px] leading-none font-medium whitespace-nowrap text-gen ring-1 ring-gen/20 ring-inset",
        className,
      )}
    >
      <Sparkles className="size-3" aria-hidden />
      {children}
    </span>
  );
}

/** « ✦ mistral · mistral-medium »: the model a generator writes with. */
export function GenModelChip({ provider, model, className }: { provider: string | null; model: string; className?: string }) {
  const name = shortModel(model);
  return (
    <GenLabel className={cn("max-w-full", className)} title={provider ? `${provider} · ${model}` : model}>
      <span className="truncate">{provider ? `${provider} · ${name}` : name}</span>
    </GenLabel>
  );
}

/** A short text a generator wrote (a stated need, a question): an amber spark before it. Generated content is French. */
export function GenText({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <span className={cn("inline", className)}>
      <Sparkles className="mr-1 -mt-0.5 inline size-3 text-gen" aria-label="drafted by the generator" role="img" />
      <span lang="fr">{children}</span>
    </span>
  );
}

/** A block a generator wrote (a fictional message): a thin amber rule on its left. */
export function GenBlock({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={cn("border-l-2 border-gen/50 pl-3", className)}>{children}</div>;
}
