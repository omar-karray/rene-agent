"use client";

import { useState } from "react";
import {
  Activity,
  AlertTriangle,
  ArrowUpDown,
  Ban,
  BookMarked,
  BookOpen,
  Boxes,
  Bug,
  Building2,
  Check,
  CheckCheck,
  ChevronRight,
  Copy,
  FileSearch,
  FileText,
  FlaskConical,
  FolderInput,
  GitMerge,
  Hammer,
  Hash,
  HelpCircle,
  KanbanSquare,
  Layers,
  ListOrdered,
  Loader2,
  PencilLine,
  RotateCcw,
  Scale,
  Search,
  Wrench,
  type LucideIcon,
} from "lucide-react";
import { useLocale } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { refLabel, type ChatEntry, type Ref, type RefType, type ToolSummary } from "@/lib/assistant";
import { answerParts, toolLabel, type OtherEntry, type ToolEntry } from "@/lib/chat-view";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES, formatDateTime, formatLatency, formatTime, type Locale } from "@/lib/i18n/locale";
import { renderable } from "@/lib/reveal";
import { storyLineOf, storyLineText } from "@/lib/story-lines";
import { cn } from "@/lib/utils";
import { VoiceRule } from "@/components/kit/card/voice-rule";
import { AiBlock, AiChip } from "../ai";
import { AfterLine } from "./after-lines";
import { GuidedStep, type OnGuided } from "./guided-step";
import { AnswerMarkdown, RefChips, useRefWords } from "./refs";
import { MovesList } from "./moves-list";
import { ProposalCard } from "./proposal-card";
import { BugSheetCard } from "./bug-sheet-card";
import { StoryCard } from "./story-card";
import { StoryProposalCard } from "./story-proposal-card";
import { Typed, TypingItem, cardId } from "./typing";
import { WorkingRow, type WorkStatus } from "./writing-status";
import type { RevealView } from "./use-reveal";

/** An answer being let out (use-reveal.ts), and what the turn does meanwhile, in its footer's place. */
export type Streaming = RevealView & {
  status: WorkStatus | null;
  /** Code's sentence for the turn's cards, before the model's why (René logic 1); null: none. */
  line?: string | null;
};

const TOOL_ICONS: Record<string, LucideIcon> = {
  get_items: FileSearch, // tool set v2 (ADR-068)
  list_items: ListOrdered,
  count_items: Hash,
  search: Search,
  get_activity: Activity,
  search_feedback: Search,
  count_feedback: Hash,
  get_themes: Layers,
  get_ranking: ListOrdered,
  get_object: FileSearch,
  search_backlog: KanbanSquare,
  search_wiki: BookOpen,
  search_docs: BookMarked,
  get_product_modules: Boxes,
  list_accounts: Building2,
  explain_item: HelpCircle, // replaced by get_object (ADR-054): kept for the chips of older conversations
  get_bug_triage: Bug,
  get_method: Scale, // lane C1: the rules and numbers the code applies
  draft_story: FileText,
  draft_bug_sheet: Bug, // a bug's sheet (rev 2 layer 4b): its card follows
  propose_rename: PencilLine, // a change René proposes (ADR-063): its card follows
  decide_proposal: CheckCheck, // the PO's typed « oui » / « non », read by code
  simulate_ranking: FlaskConical, // a what-if on the plan (René v2.3): its moves follow, nothing changes
  propose_priority: ArrowUpDown, // the other proposals (René v2.3): one card for all of them
  propose_merge: GitMerge,
  propose_move: FolderInput,
  propose_delete: Ban,
};
const REF_ORDER: readonly RefType[] = ["feedback", "theme", "request", "story", "backlog", "account", "run", "wiki", "doc"];
const ANSWER_PROMPTS = ["assistant_system", "assistant_answer"]; // api/app/assistant/views.py

/** A call's filters in the PO's words (lane E3b): the period, the channel, the theme… */
function filterWords(filters: Record<string, string | number | boolean>, t: Dictionary): string[] {
  const f = t.chat.toolFilters;
  const words: Record<string, Record<string, string>> = {
    channel: t.common.channels,
    segment: t.common.segments,
    kind: t.feedback.kinds,
  };
  return Object.entries(filters).map(([name, value]) => {
    if (name === "days" && typeof value === "number") return f.days(value);
    if (name === "subject") return f.subject(String(value));
    if (name === "by_rene") return value ? f.byRene : f.notByRene; // the six's backlog filter (lane E5)
    return f.pair(f.names[name] ?? name, words[name]?.[String(value)] ?? String(value));
  });
}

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

/**
 * One line of the thread (the tool calls are `ToolGroup`'s). `onRetry` resends a question whose turn failed;
 * `onGuided` sends the answer a guided entry's button gives (TC.37); none, its buttons do not show.
 */
export function Entry({
  entry,
  onRetry,
  onGuided,
  latest,
  skillLine,
  streaming,
}: {
  entry: OtherEntry;
  onRetry: (question: string) => void;
  onGuided?: OnGuided;
  /** The thread's latest entry: only there does René's question still wait for its answer. */
  latest?: boolean;
  /** A skill change's line in the PO's locale (`switchLines`); none: the PO's own change, nothing to say. */
  skillLine?: string | null;
  /** The answer is still being let out: drawn as it will stay, its footer once it is whole. */
  streaming?: Streaming;
}) {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  switch (entry.kind) {
    case "user":
      return <UserMessage entry={entry} locale={locale} />;
    case "answer":
      return <Answer entry={entry} locale={locale} onGuided={onGuided} latest={latest} streaming={streaming} />;
    case "stopped":
      // What the stream had brought, as it was drawn (its open marks closed), its keys unchecked: plain text.
      return (
        <div className="space-y-1">
          {entry.partial && (
            <AiBlock>
              <AnswerMarkdown text={renderable(entry.partial, entry.partial.length, false).text} allowed={null} />
            </AiBlock>
          )}
          <p className="text-xs text-muted-foreground italic">{t.chat.stopped}</p>
        </div>
      );
    case "error":
      return <TurnFailed entry={entry} t={t} onRetry={onRetry} />;
    case "after":
      return <AfterLine heard={entry.heard} t={t} />;
    case "skill":
      return skillLine ? <SwitchLine line={skillLine} /> : null;
  }
}

/**
 * René's switch line (rev 2 L6.5): his code changed the thread's skill, or stayed in a pinned one. Code wrote it, in the
 * PO's locale: René's rule (`VoiceRule`) like the « after » lines, muted ink; never a message bubble, no model chip.
 */
function SwitchLine({ line }: { line: string }) {
  return (
    <VoiceRule>
      <p role="status" className="text-sm leading-relaxed text-muted-foreground">
        <Typed at="000" text={line} />
      </p>
    </VoiceRule>
  );
}

/**
 * A failed turn (ADR-081): the short line code wrote first, the technical detail folded under its toggle, and
 * « Réessayer » when trying again may help. The thread keeps it: a reload shows it where the live stream did.
 */
function TurnFailed({
  entry,
  t,
  onRetry,
}: {
  entry: Extract<ChatEntry, { kind: "error" }>;
  t: Dictionary;
  onRetry: (question: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const { question } = entry;
  return (
    <div role="alert" className="flex flex-col gap-2 rounded-lg border border-bad-line bg-bad-subtle px-3 py-2 text-sm text-bad">
      <p className="flex items-start gap-1.5">
        <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden />
        <span>
          <span className="font-medium">{t.chat.failed}</span>
          {entry.summary && (
            <>
              {" "}
              <span lang="fr">{entry.summary}</span>
            </>
          )}
        </span>
      </p>
      <div className="text-xs">
        <button
          type="button"
          onClick={() => setOpen(!open)}
          aria-expanded={open}
          className="flex items-center gap-1 opacity-75 outline-none hover:opacity-100 focus-visible:ring-3 focus-visible:ring-ring/50"
        >
          <ChevronRight className={cn("size-3 transition-transform", open && "rotate-90")} aria-hidden />
          {t.chat.technicalDetail}
        </button>
        {open && (
          <p className="mt-1 font-mono break-all opacity-75" lang="en">
            {entry.detail}
          </p>
        )}
      </div>
      {entry.retryable && question && (
        <Button size="sm" variant="outline" className="w-fit" onClick={() => onRetry(question)}>
          <RotateCcw aria-hidden />
          {t.chat.retry}
        </Button>
      )}
    </div>
  );
}

/** The PO's message, its time, and the object that was open on screen when it was sent (« depuis REQ-12 »). */
function UserMessage({ entry, locale }: { entry: Extract<ChatEntry, { kind: "user" }>; locale: Locale }) {
  const t = DICTIONARIES[locale];
  const from = entry.context?.selection ?? null;
  return (
    <div className="flex flex-col items-end gap-1">
      <p className="max-w-[85%] rounded-2xl rounded-br-md bg-bubble-user px-3 py-2 text-sm whitespace-pre-wrap text-foreground">
        {entry.text}
      </p>
      <span className="flex items-center gap-1 text-[11px] text-muted-foreground">
        {entry.pending ? t.chat.sending : <Time at={entry.at} locale={locale} />}
        {from && <SentFrom value={from} t={t} />}
      </span>
    </div>
  );
}

function SentFrom({ value, t }: { value: Ref; t: Dictionary }) {
  const words = useRefWords(value);
  const named = t.chat.refTitles[value.type](value.id);
  return (
    <span title={words ? `${named} — ${words}` : named}>
      · {t.chat.sentFrom} <span className="font-mono tabular-nums">{refLabel(value)}</span>
    </span>
  );
}

/**
 * The tool calls of a turn in one row, as in Claude or Copilot (« René a utilisé 3 outils »), collapsed: a hammer that
 * taps while `working`, a still check once done; expanded, every call with its arguments and what it found. The cards
 * the calls brought are drawn under the turn's answer (`TurnCards`, René logic 1).
 */
export function ToolGroup({ tools, working }: { tools: readonly ToolEntry[]; working: boolean }) {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const [open, setOpen] = useState(false);
  const refused = tools.filter((e) => e.error).length;
  const filtered = tools.filter((e) => e.summary?.filters !== undefined);
  return (
    <div className="flex flex-col gap-2">
      <div className="rounded-lg border bg-muted/30 text-xs">
        <button
          type="button"
          onClick={() => setOpen(!open)}
          aria-expanded={open}
          className="flex w-full items-center gap-2 px-2.5 py-1.5 text-left outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
        >
          {working ? (
            <Hammer className="tool-tap size-3.5 text-muted-foreground" aria-hidden />
          ) : (
            <Check className="size-3.5 text-muted-foreground" aria-hidden />
          )}
          <span className="font-medium">{working ? t.chat.toolGroup.working(tools.length) : t.chat.toolGroup.done(tools.length)}</span>
          {refused > 0 && <span className="text-warn">· {t.chat.toolGroup.refused(refused)}</span>}
          <ChevronRight className={cn("ml-auto size-3.5 text-muted-foreground transition-transform", open && "rotate-90")} aria-hidden />
        </button>
        {filtered.length > 0 && (
          <ul aria-label={t.chat.toolFilters.label} className="space-y-0.5 border-t px-2.5 py-1.5 text-[11px] text-muted-foreground">
            {filtered.map((entry) => (
              <li key={entry.id}>
                <span className="text-foreground/80">{toolLabel(entry.name, entry.args, t.chat.tools)}</span>
                {" · "}
                {filterWords(entry.summary?.filters ?? {}, t).join(" · ") || t.chat.toolFilters.none}
              </li>
            ))}
          </ul>
        )}
        {open && (
          <ol className="divide-y border-t">
            {tools.map((entry) => (
              <ToolCall key={entry.id} entry={entry} locale={locale} />
            ))}
          </ol>
        )}
      </div>
    </div>
  );
}

/**
 * The cards a turn's tools brought (René logic 1, the owner's pick of 2026-12-12): right under René's words, nothing of
 * the turn under them; René writes them once his answer is out (typing.tsx), then they stay open: the PO acts on them.
 */
export function TurnCards({ tools }: { tools: readonly ToolEntry[] }) {
  return (
    <div className="flex flex-col gap-2">
      {tools.map((entry) => (
        <TypingItem key={entry.id} id={cardId(entry.id)}>
          {entry.story_id !== undefined && (
            // the card's line, by code (rev 2 layer 4b); code's own answer says it already after a « oui »
            <StoryCard storyId={entry.story_id} line={entry.auto ? undefined : storyLineOf(entry.story_line)} />
          )}
          {entry.story_proposal !== undefined && <StoryProposalCard raw={entry.story_proposal} />}
          {entry.bug_sheet_id !== undefined && <BugSheetCard sheetId={entry.bug_sheet_id} />}
          {entry.proposal_id != null && <ProposalCard proposalId={entry.proposal_id} preview={entry.preview} />}
          {/* A simulation changes nothing: its moves alone, labelled so, with no card and no button. */}
          {entry.proposal_id == null && entry.preview && !entry.error && <MovesList preview={entry.preview} simulation />}
        </TypingItem>
      ))}
    </div>
  );
}

/** One call of the group, expanded: its name, its arguments, what it found (or why it was refused), its time. */
function ToolCall({ entry, locale }: { entry: ToolEntry; locale: Locale }) {
  const t = DICTIONARIES[locale];
  const Icon = TOOL_ICONS[entry.name] ?? Wrench;
  const running = entry.summary === null;
  const found = refsOf(entry.summary);
  const args = Object.entries(entry.args);
  return (
    <li className="space-y-1.5 px-2.5 py-2">
      <p className="flex items-center gap-2">
        {running ? <Loader2 className="size-3.5 animate-spin" aria-hidden /> : <Icon className="size-3.5" aria-hidden />}
        <span className="font-medium">{toolLabel(entry.name, entry.args, t.chat.tools)}</span>
        {entry.auto && (
          <span title={t.chat.foundByReneHint} className="rounded border px-1 text-[10px] text-muted-foreground">
            {t.chat.foundByRene}
          </span>
        )}
        <span className={cn("ml-auto text-muted-foreground", entry.error && "text-warn")}>
          {running ? t.chat.toolRunning : entry.error ? t.chat.toolRefused : t.chat.toolResults(entry.summary?.count ?? 0)}
          {entry.ms !== undefined && ` · ${formatLatency(entry.ms, locale)}`}
        </span>
      </p>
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
        !running && (found.length > 0 ? <RefChips refs={found} /> : <p className="text-muted-foreground">{t.chat.toolNothing}</p>)
      )}
    </li>
  );
}

/** « Sources (n) » under an answer, folded by default; a clarifying question's candidates stay open (the PO picks one). */
function Sources({ refs, candidates, t }: { refs: readonly Ref[]; candidates: boolean; t: Dictionary }) {
  const [open, setOpen] = useState(false);
  if (refs.length === 0) return null;
  if (candidates) {
    return (
      <div className="flex flex-wrap items-center gap-1.5 text-xs">
        <span className="text-muted-foreground">{t.chat.candidates}</span>
        <RefChips refs={refs} />
      </div>
    );
  }
  return (
    <div className="flex flex-col gap-1.5 text-xs">
      <button
        type="button"
        onClick={() => setOpen(!open)}
        aria-expanded={open}
        className="flex w-fit items-center gap-1 rounded text-muted-foreground outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50"
      >
        <ChevronRight className={cn("size-3.5 transition-transform", open && "rotate-90")} aria-hidden />
        {t.chat.sources(refs.length)}
      </button>
      {open && <RefChips refs={refs} />}
    </div>
  );
}

function Answer({
  entry,
  locale,
  onGuided,
  latest,
  streaming,
}: {
  entry: Extract<ChatEntry, { kind: "answer" }>;
  locale: Locale;
  onGuided?: OnGuided;
  latest?: boolean;
  streaming?: Streaming;
}) {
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
  // A fallback is code's: the tools' results, laid out without the model, its warning first. So is a clarifying
  // question (a number that names several objects), and a step of the guided analysis (TC.37), drawn from its data:
  // no violet, no chip, and no warning either, nothing failed; René's rule all the same (`VoiceRule`): he says it.
  // Code's own answer after its draft on a « oui » (rev 2 L5.1): the card's line, written in the PO's locale.
  const storyLine = storyLineOf(entry.story_line);
  // René logic 1: code's sentence for the turn's cards first, neutral; the model's why under it, violet. Live, the
  // sentence came before the tokens (`line`); the reveal lets out the why only (use-reveal.ts).
  const { line, why } = answerParts(entry);
  const shownLine = line ?? streaming?.line ?? null;
  const shownWhy = streaming ? streaming.text : why;
  // code's confirmation after a decided card, or its sentence alone once the model's why was refused: no model
  const codeOnly = entry.noted === true || (shownLine !== null && shownWhy === "" && !streaming);
  const byCode = entry.fallback || entry.clarify === true || entry.guided !== undefined || storyLine !== null || codeOnly;
  const by = byCode
    ? null
    : { provider: entry.provider, model: entry.model, run_id: entry.run_id ?? null, at: entry.at, prompts: ANSWER_PROMPTS };
  const Body = byCode ? VoiceRule : AiBlock;
  return (
    <div className="group flex flex-col gap-2">
      {entry.fallback && (
        <p role="status" className="flex gap-1.5 rounded-md border border-warn-line bg-warn-subtle px-2 py-1.5 text-xs text-warn">
          <AlertTriangle className="mt-px size-3.5 shrink-0" aria-hidden />
          {/* René v2.3: a fallback with `tools` is a question code asks; an older one lists the tools in its text */}
          {entry.tools !== undefined ? t.chat.fallbackQuestion : t.chat.fallback}
        </p>
      )}
      {/* code's sentence: its keys and titles as written (a chip would say the title twice), neutral ink */}
      {shownLine !== null && (
        <VoiceRule lang="fr" className="text-sm leading-relaxed">
          <AnswerMarkdown text={shownLine} allowed={null} />
        </VoiceRule>
      )}
      {entry.guided ? (
        <GuidedStep step={entry.guided} onGuided={onGuided} latest={latest} />
      ) : shownLine !== null && shownWhy === "" && !streaming?.held ? null : (
        // One look from the first token to the last word: the same Markdown, its keys loading chips until the refs
        // are checked; a draft code refused is faded until its correction starts.
        <Body lang={storyLine ? locale : "fr"} className={cn("transition-opacity", streaming?.held && "opacity-50")}>
          <AnswerMarkdown
            text={streaming ? streaming.text : storyLine ? storyLineText(storyLine, t.chat.storyLines) : shownWhy}
            // code's confirmation names the title applied itself: a chip would add the thread's older label
            allowed={(streaming && !streaming.checked) || entry.noted ? null : entry.refs}
            pending={streaming !== undefined && !streaming.checked}
          />
        </Body>
      )}
      {streaming ? <StreamFooter status={streaming.status} turn={streaming.turn} t={t} /> : <AnswerFooter entry={entry} by={by} took={took} copied={copied} copy={copy} locale={locale} t={t} />}
    </div>
  );
}

/**
 * The footer's row while the answer is let out: René writing (his phrases) or the step the turn is on
 * (« Vérification… »), at the height of the footer that replaces it, so nothing below moves when the answer is whole.
 */
function StreamFooter({ status, turn, t }: { status: WorkStatus | null; turn: number; t: Dictionary }) {
  if (status === null) return <p className="h-6" />;
  return <WorkingRow status={status} turn={turn} t={t} className="text-[11px]" />;
}

function AnswerFooter({
  entry,
  by,
  took,
  copied,
  copy,
  locale,
  t,
}: {
  entry: Extract<ChatEntry, { kind: "answer" }>;
  by: Parameters<typeof AiChip>[0]["by"] | null;
  took: string | undefined;
  copied: boolean;
  copy: () => Promise<void>;
  locale: Locale;
  t: Dictionary;
}) {
  return (
    <>
      {entry.tools !== undefined && entry.tools.length > 0 && (
        <details className="text-xs text-muted-foreground">
          <summary className="cursor-pointer select-none">{t.chat.fallbackTools(entry.tools.length)}</summary>
          <ul className="mt-1 list-disc pl-5 font-mono" lang="fr">
            {entry.tools.map((line, i) => (
              <li key={i}>{line}</li>
            ))}
          </ul>
        </details>
      )}
      {/* A guided step shows its feedback's key and its card: its refs are those, no list under it. */}
      {!entry.guided && <Sources refs={entry.refs} candidates={entry.clarify === true} t={t} />}
      <div className="flex min-h-6 items-center gap-2 text-[11px] text-muted-foreground">
        {by && <AiChip by={by} />}
        {/* René v2.3: code removed links to objects the turn never read; the words stayed, the PO is told */}
        {entry.dropped_links && entry.dropped_links.length > 0 && (
          <span title={entry.dropped_links.join(", ")}>{t.chat.droppedLinks(entry.dropped_links.length)}</span>
        )}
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
    </>
  );
}
