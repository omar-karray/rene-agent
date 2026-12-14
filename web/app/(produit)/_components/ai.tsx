"use client";

import type { ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { MarkedText } from "@/components/kit/marked/marked-text";
import { PersonChip, PersonMark } from "@/components/kit/person-mark";
import { ReneMark } from "@/components/kit/rene-mark";
import { useLocale } from "@/components/locale";
import { ObjectKey } from "@/components/object-key";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { api } from "@/lib/api";
import { hostName, modelFamily } from "@/lib/health";
import { DICTIONARIES, formatDateTime, type Locale } from "@/lib/i18n/locale";
import { formatKey } from "@/lib/keys";
import type { GeneratedBy } from "@/lib/product";
import { cn } from "@/lib/utils";
import { LiveWords, playMark, useLivePlay, type LiveRef } from "./live/live-text";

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
          <ReneMark size={12} tone="current" />
          {t.label}
          {family && <span className="font-normal opacity-80">· {family}</span>}
          {showRun && runId !== null && <span className="font-normal tabular-nums opacity-80">· {formatKey("run", runId)}</span>}
        </button>
      </PopoverTrigger>
      <PopoverContent className="flex flex-col gap-2.5">
        <p className="flex items-center gap-1.5 font-medium text-ai">
          <ReneMark size={14} tone="current" />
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
 * René's mark: the four petals, small and violet, beside what René named or wrote inline, named for screen readers. `AiText` puts
 * it before a sentence-long text; a chip puts it before its title (object-chip.tsx `KeyTitle`). `writing`: René is
 * writing it now (a live rewrite): the four's slow wave.
 */
export function AiMark({ className, writing = false }: { className?: string; writing?: boolean }) {
  const t = DICTIONARIES[useLocale()].ai;
  return <ReneMark size={12} label={t.written} motion={writing ? "working" : "rest"} className={cn("inline", className)} />;
}

/**
 * The PO's mark (kit `PersonMark`): beside words the PO wrote (their own title, ADR-063), at the place and size of
 * René's, in the PO's colour (ADR-127 rule 5); its tooltip says who (« Renommé par vous »). `title`: what the PO did,
 * when the caller knows better than a rename.
 */
export function PoMark({ className, title, size = 12 }: { className?: string; title?: string; size?: number }) {
  const t = DICTIONARIES[useLocale()].ai;
  const said = title ?? t.renamedByYou;
  return <PersonMark label={said} title={said} size={size} className={className} />;
}

/** « Vous »: the PO's chip, in René's chip's shape (kit `PersonChip`), in the PO's colour. */
export function PoChip({ className, title }: { className?: string; title?: string }) {
  const t = DICTIONARIES[useLocale()].ai;
  return <PersonChip word={t.you} title={title ?? t.changedByYou} className={className} />;
}

/**
 * Words the PO wrote into René's (ADR-127 rule 5, the marked edit's read-only twin): the PO's on their band, René's
 * kept words in the text's own ink, as the screen shows his words there. `base`: René's last words
 * (lib/written-by.ts `statementBase`); "" when every word is the PO's.
 */
export function PoWords({ base, text, lang = "fr" }: { base: string; text: string; lang?: string }) {
  const words = DICTIONARIES[useLocale()].changes.po.marked;
  return <MarkedText base={base} value={text} words={words} agentClassName="" lang={lang} />;
}

/**
 * A short text the model wrote inline (a theme's name, a request's title): René's mark before it (`AiMark`). For a
 * long block, use `AiBlock`. Pass `lang="fr"` for generated content (French in both locales); a UI label keeps the
 * page's language. `po`: the PO wrote this text themselves (lib/written-by.ts `titleByPo`; René's accepted rename stays
 * his): the PO's mark instead of René's (owner, 2026-12-12: whoever wrote the final words).
 *
 * `live` (its object's key, and which of its texts): the text follows a change as it lands (lib/live-changes.ts):
 * René's words are rewritten as he writes them (the old erased, the new typed at the chat's pace, violet, his mark
 * waving), then settle; the PO's appear at once under a neutral highlight with the PO's mark. `children` must then be
 * the text itself.
 *
 * `base` (with `po`, and `children` the text itself): René's last words for it; the PO's words in it then show on
 * their band (`PoWords`).
 */
export function AiText({
  children,
  className,
  lang,
  po = false,
  poTitle,
  live,
  base,
}: {
  children: ReactNode;
  className?: string;
  lang?: string;
  po?: boolean;
  /** What the PO did, for the PO's mark's tooltip (« Reformulé par vous » on a need); a rename by default. */
  poTitle?: string;
  live?: LiveRef;
  /** René's last words, for the PO's words' band (with `po`). */
  base?: string;
}) {
  if (live && typeof children === "string") {
    return <LiveAiText text={children} live={live} className={className} lang={lang} po={po} poTitle={poTitle} />;
  }
  return (
    <span className={cn("inline", className)}>
      {po ? <PoMark className="mr-1 -mt-0.5" title={poTitle} /> : <AiMark className="mr-1 -mt-0.5" />}
      {po && base !== undefined && typeof children === "string" ? (
        <PoWords base={base} text={children} lang={lang} />
      ) : (
        <span lang={lang}>{children}</span>
      )}
    </span>
  );
}

/** `AiText` following its object's changes (`live`): the play now, then the text as it settles. */
function LiveAiText({
  text,
  live,
  className,
  lang,
  po,
  poTitle,
}: {
  text: string;
  live: LiveRef;
  className?: string;
  lang?: string;
  po: boolean;
  poTitle?: string;
}) {
  const play = useLivePlay(live.target, live.field ?? "title", text, !po);
  return (
    <span className={cn("inline", className)}>
      {playMark(play, !po) === "rene" ? (
        <AiMark className="mr-1 -mt-0.5" writing={play.view?.writing ?? false} />
      ) : (
        <PoMark className="mr-1 -mt-0.5" title={poTitle} />
      )}
      <LiveWords play={play} text={text} lang={lang} />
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
