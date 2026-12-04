"use client";

import { useCallback, useMemo, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import ReactMarkdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import { useT } from "@/components/locale";
import { parseRefHref, refKey, type Ref } from "@/lib/assistant";
import type { Theme } from "@/lib/product";
import { cn } from "@/lib/utils";
import { themeView, useRefTitle } from "../catalog";
import { useFeedbackSheet } from "../feedback-sheet";
import { RequestTag } from "../request-detail";
import { useChat } from "./chat-context";

/**
 * Where a ref leads, without leaving the PO's flow: a feedback, a request and a theme open in the side sheet, beside
 * René's window (which stays where it is); a story opens the editor. On a phone the window is a bottom sheet over
 * the page: it steps down to its pill first, so what opens is seen.
 */
export function useOpenRef(): (ref: Ref) => void {
  const sheet = useFeedbackSheet();
  const router = useRouter();
  const queryClient = useQueryClient();
  const yieldToPage = useChat()?.yieldToPage;
  const t = useT();
  // Stable while the panel streams: the answer's links are not redrawn on every token.
  return useCallback(
    (ref: Ref) => {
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
    [sheet, router, queryClient, yieldToPage, t],
  );
}

/**
 * One ref as a chip: « #101 » for a feedback; a request as its title with a neutral « Demande » tag and its number
 * (the title from `GET /features`, never the model's words); a theme by its name when known.
 */
export function RefChip({ value }: { value: Ref }) {
  const t = useT();
  const openRef = useOpenRef();
  const title = useRefTitle(value);
  const label =
    value.type === "request" ? (
      <>
        <RequestTag t={t} />
        <span className="font-mono tabular-nums">#{value.id}</span>
        {title && (
          <span className="min-w-0 truncate font-sans" lang="fr">
            {title}
          </span>
        )}
      </>
    ) : value.type === "theme" && title ? (
      <span className="min-w-0 truncate font-sans" lang="fr">
        {t.chat.contextItem.theme(value.id, title)}
      </span>
    ) : (
      t.chat.refs[value.type](value.id)
    );
  return (
    <button
      type="button"
      onClick={() => openRef(value)}
      title={title ? `${t.chat.refTitles[value.type](value.id)} — ${title}` : t.chat.refTitles[value.type](value.id)}
      className={cn(
        "inline-flex max-w-full items-center gap-1 rounded border bg-muted/50 px-1 font-mono text-xs tabular-nums text-foreground",
        value.type === "request" && "max-w-80 py-px pl-0.5",
        "transition-colors outline-none hover:border-foreground/40 hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50",
      )}
    >
      {label}
    </button>
  );
}

export function RefChips({ refs, className }: { refs: readonly Ref[]; className?: string }) {
  if (refs.length === 0) return null;
  return (
    <span className={cn("inline-flex max-w-full flex-wrap gap-1", className)}>
      {refs.map((r) => (
        <RefChip key={refKey(r)} value={r} />
      ))}
    </span>
  );
}

/** A request named in an answer's sentence: the « Demande » tag, its number and its title, as a link. */
function RequestLink({ value, fallback, onOpen }: { value: Ref; fallback: ReactNode; onOpen: () => void }) {
  const t = useT();
  const title = useRefTitle(value);
  return (
    <button
      type="button"
      onClick={onOpen}
      title={t.chat.refTitles.request(value.id)}
      className="inline cursor-pointer text-left font-medium underline decoration-ring underline-offset-3 hover:decoration-current"
    >
      <RequestTag t={t} className="mr-1 -translate-y-px align-middle no-underline" />
      <span className="font-mono text-[0.9em] tabular-nums">#{value.id}</span> {title ?? fallback}
    </button>
  );
}

const REF_HREF = /^(fb|request|theme|story):\d+$/;
/** Only ref targets survive: any other URL becomes empty, and its link is drawn as plain text. */
const keepRefs = (url: string) => (REF_HREF.test(url) ? url : "");

/**
 * An answer's Markdown, defused: no HTML, no images (their alt text stays), no link but to a ref the API checked
 * (`allowed`, the answer's own refs). While streaming nothing is checked yet: links stay plain text.
 */
export function AnswerMarkdown({ text, allowed }: { text: string; allowed: readonly Ref[] | null }) {
  const openRef = useOpenRef();
  const t = useT();
  const keys = useMemo(() => new Set((allowed ?? []).map(refKey)), [allowed]);
  const components = useMemo<Components>(
    () => ({
      a: ({ href, children }: { href?: string; children?: ReactNode }) => {
        const ref = parseRefHref(href);
        if (ref === null || !keys.has(refKey(ref))) return <>{children}</>;
        if (ref.type === "request") return <RequestLink value={ref} fallback={children} onOpen={() => openRef(ref)} />;
        return (
          <button
            type="button"
            onClick={() => openRef(ref)}
            title={t.chat.refTitles[ref.type](ref.id)}
            className="inline cursor-pointer text-left font-medium underline decoration-ring underline-offset-3 hover:decoration-current"
          >
            {children}
          </button>
        );
      },
      img: ({ alt }: { alt?: string }) => <>{alt ?? ""}</>,
    }),
    [keys, openRef, t],
  );
  return (
    <div className="md text-sm">
      <ReactMarkdown remarkPlugins={[remarkGfm]} urlTransform={keepRefs} skipHtml components={components}>
        {text}
      </ReactMarkdown>
    </div>
  );
}
