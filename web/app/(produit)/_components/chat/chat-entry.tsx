"use client";

import { useState } from "react";
import {
  AlertTriangle,
  Bug,
  Check,
  ChevronRight,
  Copy,
  FileSearch,
  FileText,
  HelpCircle,
  Layers,
  ListOrdered,
  Loader2,
  RotateCcw,
  Search,
  Wrench,
  type LucideIcon,
} from "lucide-react";
import { useLocale } from "@/components/locale";
import { Button } from "@/components/ui/button";
import type { ChatEntry, Ref, RefType, ToolSummary } from "@/lib/assistant";
import { DICTIONARIES, formatDateTime, formatLatency, formatTime, type Locale } from "@/lib/i18n/locale";
import { cn } from "@/lib/utils";
import { AiBlock, AiChip } from "../ai";
import { AnswerMarkdown, RefChips } from "./refs";
import { StoryCard } from "./story-card";

const TOOL_ICONS: Record<string, LucideIcon> = {
  search_feedback: Search,
  get_themes: Layers,
  get_ranking: ListOrdered,
  get_object: FileSearch,
  explain_item: HelpCircle, // replaced by get_object (ADR-054): kept for the chips of older conversations
  get_bug_triage: Bug,
  draft_story: FileText,
};
const REF_ORDER: readonly RefType[] = ["feedback", "theme", "request", "story", "backlog", "account", "wiki", "doc"];
const ANSWER_PROMPTS = ["assistant_system", "assistant_answer"]; // api/app/graphs/assistant.py

function refsOf(summary: ToolSummary | null): Ref[] {
  if (!summary) return [];
  return REF_ORDER.flatMap((type) => (summary.ids[type] ?? []).map((id) => ({ type, id })));
}

function Time({ at, locale }: { at: string | null; locale: Locale }) {
  const short = formatTime(at, locale);
  if (!short || !at) return null;
  return (
    <time dateTime={at} title={formatDateTime(at, locale) ?? undefined} className="tabular-nums">
      {short}
    </time>
  );
}

/** One line of the thread. `onRetry` resends a question whose turn failed. */
export function Entry({ entry, onRetry }: { entry: ChatEntry; onRetry: (question: string) => void }) {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  switch (entry.kind) {
    case "user":
      return (
        <div className="flex flex-col items-end gap-1">
          <p className="max-w-[85%] rounded-2xl rounded-br-md bg-foreground px-3 py-2 text-sm whitespace-pre-wrap text-background">
            {entry.text}
          </p>
          <span className="text-[11px] text-muted-foreground">
            {entry.pending ? t.chat.sending : <Time at={entry.at} locale={locale} />}
          </span>
        </div>
      );
    case "tool":
      return <ToolChip entry={entry} locale={locale} />;
    case "answer":
      return <Answer entry={entry} locale={locale} />;
    case "stopped":
      return (
        <div className="space-y-1">
          {entry.partial && (
            <AiBlock className="opacity-60">
              <AnswerMarkdown text={entry.partial} allowed={null} />
            </AiBlock>
          )}
          <p className="text-xs text-muted-foreground italic">{t.chat.stopped}</p>
        </div>
      );
    case "error":
      return (
        <div role="alert" className="flex flex-col gap-2 rounded-lg border border-bad-line bg-bad-subtle px-3 py-2 text-sm text-bad">
          <p className="flex items-center gap-1.5 font-medium">
            <AlertTriangle className="size-4" aria-hidden />
            {t.chat.failed}
          </p>
          <p className="text-xs opacity-75" lang="en">
            {t.common.technicalDetail} {entry.detail}
          </p>
          {entry.retryable && entry.question && (
            <Button size="sm" variant="outline" className="w-fit" onClick={() => onRetry(entry.question as string)}>
              <RotateCcw aria-hidden />
              {t.chat.retry}
            </Button>
          )}
        </div>
      );
  }
}

function ToolChip({ entry, locale }: { entry: Extract<ChatEntry, { kind: "tool" }>; locale: Locale }) {
  const t = DICTIONARIES[locale];
  const [open, setOpen] = useState(false);
  const Icon = TOOL_ICONS[entry.name] ?? Wrench;
  const running = entry.summary === null;
  const found = refsOf(entry.summary);
  const args = Object.entries(entry.args);
  const label = t.chat.tools[entry.name] ?? entry.name;
  return (
    <div className="flex flex-col gap-2">
      <div className="rounded-lg border bg-muted/30 text-xs">
        <button
          type="button"
          onClick={() => setOpen(!open)}
          aria-expanded={open}
          disabled={running}
          className="flex w-full items-center gap-2 px-2.5 py-1.5 text-left outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
        >
          {running ? <Loader2 className="size-3.5 animate-spin" aria-hidden /> : <Icon className="size-3.5" aria-hidden />}
          <span className="font-medium">{label}</span>
          {entry.auto && (
            <span title={t.chat.foundByReneHint} className="rounded border px-1 text-[10px] text-muted-foreground">
              {t.chat.foundByRene}
            </span>
          )}
          <span className={cn("ml-auto text-muted-foreground", entry.error && "text-warn")}>
            {running
              ? t.chat.toolRunning
              : entry.error
                ? t.chat.toolRefused
                : t.chat.toolResults(entry.summary?.count ?? 0)}
          </span>
          {!running && (
            <ChevronRight className={cn("size-3.5 text-muted-foreground transition-transform", open && "rotate-90")} aria-hidden />
          )}
        </button>
        {open && !running && (
          <div className="space-y-2 border-t px-2.5 py-2">
            {args.length > 0 && (
              <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 font-mono text-[11px]">
                <dt className="col-span-2 font-sans text-muted-foreground">{t.chat.toolArgs}</dt>
                {args.map(([key, value]) => (
                  <div key={key} className="contents">
                    <dt className="text-muted-foreground">{key}</dt>
                    <dd className="break-all" lang="fr">
                      {typeof value === "string" ? value : JSON.stringify(value)}
                    </dd>
                  </div>
                ))}
              </dl>
            )}
            {entry.error ? (
              <p className="text-warn" lang="fr">
                {entry.error}
              </p>
            ) : (
              <div className="space-y-1">
                <p className="text-muted-foreground">
                  {t.chat.toolFound}
                  {entry.ms !== undefined && ` · ${formatLatency(entry.ms, locale)}`}
                </p>
                {found.length > 0 ? <RefChips refs={found} /> : <p>{t.chat.toolNothing}</p>}
              </div>
            )}
          </div>
        )}
      </div>
      {entry.story_id !== undefined && <StoryCard storyId={entry.story_id} />}
    </div>
  );
}

function Answer({ entry, locale }: { entry: Extract<ChatEntry, { kind: "answer" }>; locale: Locale }) {
  const t = DICTIONARIES[locale];
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(entry.text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      // clipboard refused (permissions): nothing to do
    }
  };
  const took = entry.seconds !== null ? formatLatency(entry.seconds * 1000, locale) : undefined;
  // A fallback is code's: the tools' results, laid out without the model. No violet, no chip.
  const by = entry.fallback
    ? null
    : { provider: entry.provider, model: entry.model, run_id: entry.run_id ?? null, at: entry.at, prompts: ANSWER_PROMPTS };
  const Body = entry.fallback ? "div" : AiBlock;
  return (
    <div className="group flex flex-col gap-2">
      {entry.fallback && (
        <p className="rounded-md border border-warn-line bg-warn-subtle px-2 py-1.5 text-xs text-warn">{t.chat.fallback}</p>
      )}
      <Body lang="fr">
        <AnswerMarkdown text={entry.text} allowed={entry.refs} />
      </Body>
      {entry.refs.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5 text-xs">
          <span className="text-muted-foreground">{t.chat.sources}</span>
          <RefChips refs={entry.refs} />
        </div>
      )}
      <div className="flex items-center gap-2 text-[11px] text-muted-foreground">
        {by && <AiChip by={by} />}
        <span title={took}>
          <Time at={entry.at} locale={locale} />
        </span>
        <Button
          variant="ghost"
          size="icon-xs"
          onClick={copy}
          aria-label={copied ? t.chat.copied : t.chat.copy}
          title={copied ? t.chat.copied : t.chat.copy}
          className="opacity-60 group-hover:opacity-100 focus-visible:opacity-100"
        >
          {copied ? <Check aria-hidden /> : <Copy aria-hidden />}
        </Button>
      </div>
    </div>
  );
}
