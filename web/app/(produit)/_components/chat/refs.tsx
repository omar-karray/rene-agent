"use client";

import { useCallback, useMemo, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import ReactMarkdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import { useT } from "@/components/locale";
import { parseRefHref, REF_HREF, refKey, type Ref, type RefType } from "@/lib/assistant";
import type { BacklogView } from "@/lib/flux";
import type { Theme } from "@/lib/product";
import { cn } from "@/lib/utils";
import { themeView, useBacklogItem, useRefTitle } from "../catalog";
import { useFeedbackSheet } from "../feedback-sheet";
import { RequestTag } from "../request-detail";
import { useChat } from "./chat-context";

/**
 * The refs that lead somewhere today. An account, a wiki or a docs section is named by the grammar (ADR-054) but has
 * no page yet (lanes B2, B3): its chip is a plain label until then.
 */
const OPENABLE: ReadonlySet<RefType> = new Set<RefType>(["feedback", "request", "theme", "story", "backlog"]);

export function opens(ref: Ref): boolean {
  return OPENABLE.has(ref.type);
}

/**
 * Where a ref leads, without leaving the PO's flow: a feedback, a request and a theme open in the side sheet, beside
 * René's window (which stays where it is); a story opens the editor; a backlog item opens in Plane, in a new tab (Flux
 * when the snapshot does not hold it). On a phone the window is a bottom sheet over the page: it steps down to its
 * pill first, so what opens is seen.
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
      if (!opens(ref)) return;
      if (ref.type === "backlog") {
        const item = queryClient.getQueryData<BacklogView>(["backlog"])?.items.find((i) => i.sequence_id === ref.id);
        if (item) return void window.open(item.url, "_blank", "noopener,noreferrer");
        return router.push("/flux");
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
    [sheet, router, queryClient, yieldToPage, t],
  );
}

/**
 * One ref as a chip: « #101 » for a feedback; a request as its title with a neutral « Demande » tag and its number
 * (the title from `GET /requests`, never the model's words); a theme by its name when known; a backlog item by its
 * Plane reference (CAD-17, from `GET /backlog`). A ref with nowhere to go yet is a plain label.
 */
export function RefChip({ value }: { value: Ref }) {
  const t = useT();
  const openRef = useOpenRef();
  const title = useRefTitle(value);
  const item = useBacklogItem(value);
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
    ) : item ? (
      item.ref
    ) : (
      t.chat.refs[value.type](value.id)
    );
  if (!opens(value)) {
    return (
      <span
        title={t.chat.refTitles[value.type](value.id)}
        className="inline-flex max-w-full items-center gap-1 rounded border bg-muted/50 px-1 font-mono text-xs tabular-nums text-muted-foreground"
      >
        {label}
      </span>
    );
  }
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
        if (ref === null || !keys.has(refKey(ref)) || !opens(ref)) return <>{children}</>;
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
