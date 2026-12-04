"use client";

import { useCallback, useMemo, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import ReactMarkdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import { useT } from "@/components/locale";
import { parseRefHref, refKey, type Ref } from "@/lib/assistant";
import { cn } from "@/lib/utils";
import { useFeedbackSheet } from "../feedback-sheet";
import { useChat } from "./chat-context";

/**
 * Where a ref leads, without leaving the PO's flow: a feedback and a theme's feedback open in the page's side sheet;
 * a request opens its « Pourquoi ? » on the ranking, a story the editor. In overlay mode the panel closes first, so the
 * page it leads to is seen.
 */
export function useOpenRef(): (ref: Ref) => void {
  const sheet = useFeedbackSheet();
  const router = useRouter();
  const chat = useChat();
  const docked = chat?.docked ?? true;
  const setOpen = chat?.setOpen;
  const t = useT();
  // Stable while the panel streams: the answer's links are not redrawn on every token.
  return useCallback(
    (ref: Ref) => {
      if (ref.type === "feedback") return sheet?.openFeedback(ref.id);
      if (ref.type === "theme") {
        return sheet?.open({ kind: "list", title: t.chat.themeSheet(ref.id), filter: { theme: ref.id } });
      }
      if (!docked) setOpen?.(false);
      router.push(ref.type === "request" ? `/priorisation?request=${ref.id}` : `/stories?story=${ref.id}`);
    },
    [sheet, router, docked, setOpen, t],
  );
}

/** One ref as a mono chip (« #101 », « Demande 12 »). */
export function RefChip({ value }: { value: Ref }) {
  const t = useT();
  const openRef = useOpenRef();
  return (
    <button
      type="button"
      onClick={() => openRef(value)}
      title={t.chat.refTitles[value.type](value.id)}
      className={cn(
        "inline-flex items-center rounded border bg-muted/50 px-1 font-mono text-xs tabular-nums text-foreground",
        "transition-colors outline-none hover:border-foreground/40 hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50",
      )}
    >
      {t.chat.refs[value.type](value.id)}
    </button>
  );
}

export function RefChips({ refs, className }: { refs: readonly Ref[]; className?: string }) {
  if (refs.length === 0) return null;
  return (
    <span className={cn("inline-flex flex-wrap gap-1", className)}>
      {refs.map((r) => (
        <RefChip key={refKey(r)} value={r} />
      ))}
    </span>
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
        return (
          <button
            type="button"
            onClick={() => openRef(ref)}
            title={t.chat.refTitles[ref.type](ref.id)}
            className="cursor-pointer font-medium underline decoration-ring underline-offset-3 hover:decoration-current"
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
