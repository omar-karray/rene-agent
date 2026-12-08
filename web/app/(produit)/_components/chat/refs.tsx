"use client";

import { createContext, useCallback, useContext, useMemo, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import ReactMarkdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import { useT } from "@/components/locale";
import { ObjectKey } from "@/components/object-key";
import {
  isRefHref,
  isSection,
  keyTypeOf,
  parseRefHref,
  refKey,
  refLabel,
  refLinks,
  type ChatEntry,
  type KnowledgeSection,
  type Ref,
  type RefType,
} from "@/lib/assistant";
import { labelOf, linkKeys, threadLabels } from "@/lib/chat-view";
import type { BacklogView } from "@/lib/flux";
import type { Theme } from "@/lib/product";
import { cn } from "@/lib/utils";
import { sectionKey, themeView, useBacklogItem, useRefTitle } from "../catalog";
import { useFeedbackSheet } from "../feedback-sheet";
import { useChat } from "./chat-context";

/**
 * The refs that lead somewhere today. An account is named by the grammar (ADR-054) but stays a label, its key ACC-05
 * (lane B3): Flux cannot filter by account yet (`GET /feed` has no account filter), so there is nowhere honest to send it.
 * A run (RUN-746, ADR-072) opens the console's run page, the one place a run is shown whole (its steps, its model calls,
 * what it produced): René App has no run screen, and the nav already links the console.
 */
const OPENABLE: ReadonlySet<RefType> = new Set<RefType>([
  "feedback",
  "request",
  "theme",
  "story",
  "backlog",
  "run",
  "wiki",
  "doc",
]);

/** A run's page in the console's Runs tab (the console's `runHref`, app/console/_lib/api.ts). */
export function runPage(id: number): string {
  return `/console/runs?${new URLSearchParams({ run: String(id) })}`;
}

export function opens(ref: Ref): boolean {
  return OPENABLE.has(ref.type);
}

type ThreadRefs = { links: ReadonlyMap<string, string>; labels: ReadonlyMap<string, string> };
const ThreadRefsContext = createContext<ThreadRefs>({ links: new Map(), labels: new Map() });

/**
 * What the thread's tools gave for its refs: the pages a chip opens (`refLinks`: a backlog item in Plane) and the words
 * beside each key (`threadLabels`: a title, a name, an account), both read by code from the tools' rows.
 */
export function RefLinks({ entries, children }: { entries: readonly ChatEntry[]; children: ReactNode }) {
  const value = useMemo(() => ({ links: refLinks(entries), labels: threadLabels(entries) }), [entries]);
  return <ThreadRefsContext.Provider value={value}>{children}</ThreadRefsContext.Provider>;
}

/**
 * Where a ref leads, without leaving the PO's flow: a feedback, a request and a theme open in the side sheet, beside
 * René's window (which stays where it is); a story opens the editor; a backlog item opens in Plane, in a new tab, at
 * the page the tool that showed it gave (`RefLinks`), else the one Flux's backlog list gives, else Flux itself; a wiki
 * or docs section opens its public page at the section, in a new tab, from the tool's link or the section its chip
 * read (`GET /knowledge/chunks/{id}`); a run opens its console page in a new tab (`runPage`). On a phone the window is
 * a bottom sheet over the page: it steps down to its pill first, so what opens is seen.
 */
export function useOpenRef(): (ref: Ref) => void {
  const sheet = useFeedbackSheet();
  const router = useRouter();
  const queryClient = useQueryClient();
  const yieldToPage = useChat()?.yieldToPage;
  const { links } = useContext(ThreadRefsContext);
  const t = useT();
  // Stable while the panel streams: the answer's links are not redrawn on every token.
  return useCallback(
    (ref: Ref) => {
      if (!opens(ref)) return;
      if (ref.type === "run") return void window.open(runPage(ref.id), "_blank", "noopener,noreferrer");
      if (ref.type === "backlog") {
        const url =
          links.get(refKey(ref)) ??
          queryClient.getQueryData<BacklogView>(["backlog"])?.items.find((i) => i.sequence_id === ref.id)?.url;
        if (url) return void window.open(url, "_blank", "noopener,noreferrer");
        return router.push("/flux");
      }
      if (isSection(ref)) {
        const url =
          links.get(refKey(ref)) ?? queryClient.getQueryData<KnowledgeSection>(sectionKey(ref.id))?.url;
        if (url) window.open(url, "_blank", "noopener,noreferrer");
        return;
      }
      yieldToPage?.();
      if (ref.type === "feedback") return sheet?.openFeedback(ref.id);
      if (ref.type === "request") return sheet?.open({ kind: "request", id: ref.id });
      if (ref.type === "theme") {
        // The chips already loaded the themes (their names): the sheet shows the theme as Insights does.
        const theme = queryClient.getQueryData<Theme[]>(["themes"])?.find((th) => th.id === ref.id);
        return sheet?.open(
          theme ? themeView(theme) : { kind: "list", title: t.chat.themeSheet(ref.id), filter: { theme: ref.id } },
        );
      }
      router.push(`/stories?story=${ref.id}`);
    },
    [sheet, router, queryClient, yieldToPage, links, t],
  );
}

/**
 * The words beside a ref's key, from code only: the catalogue (a request's title, a theme's name, a work item's title,
 * a section's heading), else what the thread's tools labelled it (a feedback's account, a story's title), else
 * `fallback` (a focus card's label). Never the model's words.
 */
export function useRefWords(ref: Ref | null, fallback: string | null = null): string | null {
  const { labels } = useContext(ThreadRefsContext);
  const title = useRefTitle(ref);
  return title ?? (ref ? labelOf(labels, ref) : null) ?? fallback;
}

/**
 * An object as the chat shows it, everywhere (answers, sources, the subject, the tool details): its key, small, in its
 * type's ink (IBM Plex Mono, ObjectKey), then its title, first in weight; one block that never breaks across lines,
 * the title cut with an ellipsis (whole in the tooltip). A section has no key: its « Wiki » / « Doc » tag stands in.
 */
export function KeyTitle({ value, title }: { value: Ref; title: string | null }) {
  const t = useT();
  const item = useBacklogItem(value);
  const keyType = keyTypeOf(value.type);
  const words = title ?? (isSection(value) ? refLabel(value) : null); // a section without its heading: wiki:123
  return (
    <>
      {isSection(value) ? (
        <span className="shrink-0 font-sans text-[11px] text-muted-foreground">{t.chat.sectionTag[value.type]}</span>
      ) : keyType !== null && item?.ref ? (
        <ObjectKey type={keyType} label={item.ref} className="shrink-0 text-[11px]" />
      ) : (
        keyType !== null && <ObjectKey type={keyType} id={value.id} className="shrink-0 text-[11px]" />
      )}
      {words && (
        <span className="min-w-0 truncate font-sans font-medium text-foreground" lang="fr">
          {words}
        </span>
      )}
    </>
  );
}

const CHIP =
  "inline-flex h-5 max-w-64 min-w-0 shrink-0 items-baseline gap-1 rounded-md border bg-muted/40 px-1.5 text-xs leading-5 whitespace-nowrap";

/** A ref as a chip: its key and title (`KeyTitle`); a click opens it (`useOpenRef`), when it leads somewhere. */
export function RefChip({ value, label = null, className }: { value: Ref; label?: string | null; className?: string }) {
  const t = useT();
  const openRef = useOpenRef();
  const title = useRefWords(value, label);
  const named = t.chat.refTitles[value.type](value.id);
  const tooltip = title ? `${named} — ${title}` : named;
  if (!opens(value)) {
    return (
      <span title={tooltip} className={cn(CHIP, "align-baseline", className)}>
        <KeyTitle value={value} title={title} />
      </span>
    );
  }
  return (
    <button
      type="button"
      onClick={() => openRef(value)}
      title={tooltip}
      className={cn(
        CHIP,
        "cursor-pointer align-baseline transition-colors outline-none hover:border-foreground/40 hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50",
        className,
      )}
    >
      <KeyTitle value={value} title={title} />
    </button>
  );
}

export function RefChips({ refs, className }: { refs: readonly Ref[]; className?: string }) {
  if (refs.length === 0) return null;
  return (
    <span className={cn("flex max-w-full flex-wrap gap-1", className)}>
      {refs.map((r) => (
        <RefChip key={refKey(r)} value={r} />
      ))}
    </span>
  );
}

/** Only ref targets survive: any other URL becomes empty, and its link is drawn as plain text. */
const keepRefs = (url: string) => (isRefHref(url) ? url : "");

/**
 * An answer's Markdown, defused: no HTML, no images (their alt text stays), no link but to a ref the API checked
 * (`allowed`, the answer's own refs). Each checked ref, linked or written as a key in the text, is drawn as its chip
 * (key and title from code, never the model's words). While streaming nothing is checked yet: links stay plain text.
 */
export function AnswerMarkdown({ text, allowed }: { text: string; allowed: readonly Ref[] | null }) {
  const keys = useMemo(() => new Set((allowed ?? []).map(refKey)), [allowed]);
  const written = useMemo(() => new Set((allowed ?? []).map(refLabel)), [allowed]);
  const shown = useMemo(() => (allowed ? linkKeys(text, written) : text), [text, written, allowed]);
  const components = useMemo<Components>(
    () => ({
      a: ({ href, children }: { href?: string; children?: ReactNode }) => {
        const ref = parseRefHref(href);
        if (ref === null || !keys.has(refKey(ref))) return <>{children}</>;
        return <RefChip value={ref} className="mx-0.5" />;
      },
      img: ({ alt }: { alt?: string }) => <>{alt ?? ""}</>,
    }),
    [keys],
  );
  return (
    <div className="md text-sm">
      <ReactMarkdown remarkPlugins={[remarkGfm]} urlTransform={keepRefs} skipHtml components={components}>
        {shown}
      </ReactMarkdown>
    </div>
  );
}
