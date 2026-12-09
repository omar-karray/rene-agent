"use client";

import type { ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { Sparkles } from "lucide-react";
import { useLocale } from "@/components/locale";
import { ObjectKey } from "@/components/object-key";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { api } from "@/lib/api";
import { hostName, modelFamily } from "@/lib/health";
import { DICTIONARIES, formatDateTime, type Locale } from "@/lib/i18n/locale";
import { formatKey } from "@/lib/keys";
import type { GeneratedBy } from "@/lib/product";
import { cn } from "@/lib/utils";

/*
 * AI provenance, hard rule 1 made visible: the model reads and writes, code computes. Whatever the model wrote (a
 * theme's name, a rationale, a story, an answer) carries the violet `--ai` accent: a chip saying which model and
 * run wrote it, or a thin rule beside the text. What code computed (counts, Reach, RICE, ranks, dates) stays
 * neutral, with an optional « calculé » hint where the contrast teaches something. Customer text is data: never
 * violet, even when the model chose which quote to show.
 */

/**
 * Where the model that wrote it runs: the self-hosted server by the name `.env` gives it (`LOCAL_LLM_LABEL`, « Mac
 * mini », TC.21), read from `GET /health/llm` only once the popover opens (the page usually holds it already); the
 * dictionary's name for any other provider, or while the label is not known.
 */
function ProviderName({ provider, locale }: { provider: string; locale: Locale }) {
  const d = DICTIONARIES[locale];
  const llm = useQuery({ queryKey: ["health", "llm"], queryFn: api.llmHealth, enabled: provider === "local" });
  if (provider === "local" && llm.data) return <>{hostName(llm.data, "local", d)}</>;
  return <>{d.ai.providers[provider] ?? provider}</>;
}

/**
 * « ✦ René · gemma-4 », optionally « · run #46 »: opens who wrote it (provider, full model id, prompts, run, date).
 * `by` null: the API cannot tell, the chip says « René » alone, never a guessed model.
 */
export function AiChip({
  by,
  showRun = false,
  className,
}: {
  by: GeneratedBy | null | undefined;
  showRun?: boolean;
  className?: string;
}) {
  const locale = useLocale();
  const t = DICTIONARIES[locale].ai;
  const family = by?.model ? modelFamily(by.model) : null;
  const runId = by?.run_id ?? null;
  return (
    <Popover>
      <PopoverTrigger asChild>
        <button
          type="button"
          aria-label={t.details(by?.model ?? null)}
          className={cn(
            "inline-flex h-5 shrink-0 items-center gap-1 rounded-full bg-ai-muted px-1.5 text-[11px] leading-none font-medium whitespace-nowrap text-ai",
            "ring-1 ring-ai/15 transition-colors outline-none ring-inset hover:bg-ai/10 focus-visible:ring-2 focus-visible:ring-ai/60",
            className,
          )}
        >
          <Sparkles className="size-3" aria-hidden />
          {t.label}
          {family && <span className="font-normal opacity-80">· {family}</span>}
          {showRun && runId !== null && <span className="font-normal tabular-nums opacity-80">· {formatKey("run", runId)}</span>}
        </button>
      </PopoverTrigger>
      <PopoverContent className="flex flex-col gap-2.5">
        <p className="flex items-center gap-1.5 font-medium text-ai">
          <Sparkles className="size-3.5" aria-hidden />
          {t.title}
        </p>
        {by ? (
          <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1">
            <dt className="text-muted-foreground">{t.provider}</dt>
            <dd>{by.provider ? <ProviderName provider={by.provider} locale={locale} /> : "—"}</dd>
            <dt className="text-muted-foreground">{t.model}</dt>
            <dd className="font-mono break-all">{by.model ?? "—"}</dd>
            {by.prompts.length > 0 && (
              <>
                <dt className="text-muted-foreground">{t.prompts}</dt>
                <dd className="font-mono">
                  {by.prompts.map((p) => (
                    <span key={p} className="block">
                      {p}
                    </span>
                  ))}
                </dd>
              </>
            )}
            {runId !== null && (
              <>
                <dt className="text-muted-foreground">{t.run}</dt>
                <dd>
                  <ObjectKey type="run" id={runId} />
                </dd>
              </>
            )}
            {by.at && (
              <>
                <dt className="text-muted-foreground">{t.date}</dt>
                <dd className="font-mono tabular-nums">{formatDateTime(by.at, locale)}</dd>
              </>
            )}
          </dl>
        ) : (
          <p className="text-muted-foreground">{t.unknown}</p>
        )}
        {by && runId === null && by.model && <p className="text-muted-foreground">{t.runUnknown}</p>}
        <p className="border-t pt-2 text-muted-foreground">{t.rule}</p>
      </PopoverContent>
    </Popover>
  );
}

/** A block the model wrote (a rationale, a summary, a story): a thin violet rule on its left, nothing louder. */
export function AiBlock({ children, className, lang = "fr" }: { children: ReactNode; className?: string; lang?: string }) {
  return (
    <div lang={lang} className={cn("border-l-2 border-ai/40 pl-3", className)}>
      {children}
    </div>
  );
}

/**
 * René's mark: the small violet spark beside what René named or wrote inline, named for screen readers. `AiText` puts
 * it before a sentence-long text; a chip puts it before its title (object-chip.tsx `KeyTitle`).
 */
export function AiMark({ className }: { className?: string }) {
  const t = DICTIONARIES[useLocale()].ai;
  return <Sparkles className={cn("inline size-3 shrink-0 text-ai", className)} aria-label={t.written} role="img" />;
}

/**
 * René rewriting a text he wrote (prepared for P6/P7, where René may rename a theme or a request; not wired to any data
 * yet). `pending`: the mark stays, the words give way to a shimmering block the old words' length, announced to screen
 * readers; `written`: the new words (the children) write in once, left to right. No motion when the PO asked for less
 * (globals.css: `.ai-shimmer`, `.ai-write-in`): the block holds still, the words simply appear.
 */
export type AiRewrite = "pending" | "written";

/** The placeholder's width, in characters of the words it stands for (a block, not a line of text). */
function placeholderChars(children: ReactNode): number {
  const length = typeof children === "string" ? children.length : 16;
  return Math.min(Math.max(length, 6), 40);
}

/**
 * A short text the model wrote inline (a theme's name, a request's title): René's mark before it (`AiMark`). For a
 * long block, use `AiBlock`. Pass `lang="fr"` for generated content (French in both locales); a UI label keeps the
 * page's language. `po`: the PO set this text herself (ADR-063, a `generated_label` / `generated_title` non-null), so it
 * carries no mark. `rewrite`: René is rewriting it (`AiRewrite`), e.g. `<AiText rewrite="pending">{old}</AiText>`, then
 * `<AiText rewrite="written">{next}</AiText>`.
 */
export function AiText({
  children,
  className,
  lang,
  po = false,
  rewrite,
}: {
  children: ReactNode;
  className?: string;
  lang?: string;
  po?: boolean;
  rewrite?: AiRewrite;
}) {
  const t = DICTIONARIES[useLocale()].ai;
  if (po && rewrite === undefined) {
    return (
      <span lang={lang} className={cn("inline", className)}>
        {children}
      </span>
    );
  }
  return (
    <span className={cn("inline", className)}>
      <AiMark className="mr-1 -mt-0.5" />
      {rewrite === "pending" ? (
        <>
          <span
            aria-hidden
            className="ai-shimmer inline-block h-[0.85em] max-w-full rounded-sm align-[-0.05em]"
            style={{ width: `${placeholderChars(children)}ch` }}
          />
          <span className="sr-only" role="status">
            {t.rewriting}
          </span>
        </>
      ) : (
        <span lang={lang} className={rewrite === "written" ? "ai-write-in" : undefined}>
          {children}
        </span>
      )}
    </span>
  );
}

/** « calculé »: a value code computed, shown beside one the model judged where the contrast teaches something. */
export function Computed({ className }: { className?: string }) {
  const t = DICTIONARIES[useLocale()].ai;
  return (
    <span
      title={t.computedTitle}
      className={cn(
        "inline-flex h-4 items-center rounded border border-dashed px-1 text-[10px] leading-none text-muted-foreground",
        className,
      )}
    >
      {t.computed}
    </span>
  );
}

/**
 * A short violet label for something René did or read that is not text it wrote (« par René » on a work item it
 * pushed, a theme it named, shown as a tag): the same tint as `AiChip`, without the provenance popover.
 */
export function AiLabel({ children, className, title }: { children: ReactNode; className?: string; title?: string }) {
  return (
    <span
      title={title}
      className={cn(
        "inline-flex h-5 shrink-0 items-center gap-1 rounded-full bg-ai-muted px-1.5 text-[11px] leading-none font-medium whitespace-nowrap text-ai ring-1 ring-ai/15 ring-inset",
        className,
      )}
    >
      {children}
    </span>
  );
}
