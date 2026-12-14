"use client";

import { createContext, useCallback, useContext, useMemo, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import ReactMarkdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import { useT } from "@/components/locale";
import {
  isRefHref,
  isSection,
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
import { keyState, loadingShape, writtenKeys } from "@/lib/reveal";
import type { BacklogView } from "@/lib/flux";
import type { Theme } from "@/lib/product";
import { cn } from "@/lib/utils";
import { sectionKey, themeView, useRefName } from "../catalog";
import { useFeedbackSheet } from "../feedback-sheet";
import { CHIP, KeyTitle, ObjectChip } from "../object-chip";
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
 * Where a ref leads, without leaving the PO's flow: a feedback, a request, a theme and a story open in the side sheet,
 * beside René's window (which stays where it is; on Stories a story goes to its editor, feedback-sheet.tsx `show`);
 * a backlog item opens in Plane, in a new tab, at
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
      // A story opens in the panel; on Stories, where `?story=` is the editor's, the panel sends it to the editor.
      sheet?.open({ kind: "story", id: ref.id });
    },
    [sheet, router, queryClient, yieldToPage, links, t],
  );
}

/**
 * The words beside a ref's key, from code only: the catalogue (a request's or a story's title, a theme's name, a work
 * item's title, a section's heading), else what the thread's tools labelled it (a feedback's account), else
 * `fallback` (a focus card's label). Never the model's words. `mark`: the words are René's (the catalogue says so), so
 * they carry his mark; `po`: the PO's (the PO's mark); a thread label or a fallback carries none (who wrote it is not
 * known).
 */
export function useRefFace(
  ref: Ref | null,
  fallback: string | null = null,
): { title: string | null; mark: boolean; po: boolean } {
  const { labels } = useContext(ThreadRefsContext);
  const name = useRefName(ref);
  if (name.title !== null) return { title: name.title, mark: name.byRene, po: name.byPo ?? false };
  return { title: (ref ? labelOf(labels, ref) : null) ?? fallback, mark: false, po: false };
}

/** The words of `useRefFace`, alone (a tooltip, a sentence). */
export function useRefWords(ref: Ref | null, fallback: string | null = null): string | null {
  return useRefFace(ref, fallback).title;
}

/** The refs that open in the side panel (`useOpenRef`). */
const PANEL_REFS: ReadonlySet<RefType> = new Set<RefType>(["feedback", "request", "theme", "story"]);

/**
 * A ref as a chip (object-chip.tsx: its key, René's mark, its title; its card on hover and focus); a click opens it
 * (`useOpenRef`), when it leads somewhere. The card's last line says where a click goes.
 */
export function RefChip({
  value,
  label = null,
  bare = false,
  className,
}: {
  value: Ref;
  label?: string | null;
  /** The key alone: the sentence around the chip already says its title. */
  bare?: boolean;
  className?: string;
}) {
  const t = useT();
  const openRef = useOpenRef();
  const { title, mark, po } = useRefFace(value, label);
  const leads = opens(value);
  return (
    <ObjectChip
      value={value}
      title={bare ? null : title}
      mark={bare ? false : mark}
      po={!bare && po}
      onOpen={leads ? () => openRef(value) : undefined}
      hint={t.chat.refTitles[value.type](value.id)}
      panelTrigger={PANEL_REFS.has(value.type)}
      className={className}
    />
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

/** The refs whose chip carries a title from the catalogue, once it is loaded (catalog.ts `useRefName`). */
const TITLED: ReadonlySet<RefType> = new Set<RefType>(["request", "theme", "story", "backlog", "wiki", "doc"]);

/**
 * A key a streamed answer wrote, before the API checked the answer's refs: the chip it will be, at its width (its key,
 * then its title under a shimmer, or a fixed slot while the catalogue still has to name it), not a link yet. Once the
 * answer lands it becomes that chip, or plain text if the key is not one of the answer's refs (`keyState`).
 */
export function LoadingChip({ value, className }: { value: Ref; className?: string }) {
  const { title, mark } = useRefFace(value);
  const shape = loadingShape(title, TITLED.has(value.type));
  return (
    <span aria-busy className={cn(CHIP, "align-baseline", className)}>
      <KeyTitle value={value} title={shape === "title" ? title : null} mark={mark} loading />
      {shape === "slot" && <span aria-hidden className="chip-shimmer h-3.5 w-14 self-center rounded-sm" />}
    </span>
  );
}

/** Only ref targets survive: any other URL becomes empty, and its link is drawn as plain text. */
const keepRefs = (url: string) => (isRefHref(url) ? url : "");

/**
 * An answer's Markdown, defused: no HTML, no images (their alt text stays), no link but to a ref the API checked
 * (`allowed`, the answer's own refs). Each checked ref, linked or written as a key in the text, is drawn as its chip
 * (key and title from code, never the model's words). `pending` (the answer still streams, nothing is checked yet):
 * each whole key written is a loading chip (`LoadingChip`), which the checked answer turns into its chip or plain text.
 * Without `allowed` and not pending (a stopped answer), keys and links stay plain text.
 */
export function AnswerMarkdown({
  text,
  allowed,
  pending = false,
}: {
  text: string;
  allowed: readonly Ref[] | null;
  pending?: boolean;
}) {
  const checked = useMemo(() => (pending ? null : new Set((allowed ?? []).map(refKey))), [allowed, pending]);
  const written = useMemo(
    () => (pending ? new Set(writtenKeys(text)) : new Set((allowed ?? []).map(refLabel))),
    [text, allowed, pending],
  );
  const shown = useMemo(() => (allowed || pending ? linkKeys(text, written) : text), [text, written, allowed, pending]);
  const components = useMemo<Components>(
    () => ({
      a: ({ href, children }: { href?: string; children?: ReactNode }) => {
        const ref = parseRefHref(href);
        if (ref === null) return <>{children}</>;
        const state = keyState(refKey(ref), checked);
        if (state === "loading") return <LoadingChip value={ref} className="mx-0.5" />;
        if (state === "plain") return <>{children}</>;
        return <RefChip value={ref} className="mx-0.5" />;
      },
      img: ({ alt }: { alt?: string }) => <>{alt ?? ""}</>,
    }),
    [checked],
  );
  return (
    <div className="md text-sm">
      <ReactMarkdown remarkPlugins={[remarkGfm]} urlTransform={keepRefs} skipHtml components={components}>
        {shown}
      </ReactMarkdown>
    </div>
  );
}

const TEXT_KEY = /\b(FB|REQ)-(\d{1,9})\b/g;

/**
 * A line of code's words with its feedback and request keys as chips, as in René's answers: each opens in the side
 * panel. `bare`: the chips show their key alone (the line already names the title after it).
 */
export function KeyedText({ text, bare = false }: { text: string; bare?: boolean }) {
  const parts: ReactNode[] = [];
  let last = 0;
  for (const match of text.matchAll(TEXT_KEY)) {
    const at = match.index ?? 0;
    if (at > last) parts.push(text.slice(last, at));
    const type = match[1] === "FB" ? "feedback" : "request";
    parts.push(<RefChip key={at} value={{ type, id: Number(match[2]) }} bare={bare} className="mx-0.5 align-baseline" />);
    last = at + match[0].length;
  }
  parts.push(text.slice(last));
  return <>{parts}</>;
}
