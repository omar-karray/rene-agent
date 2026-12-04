"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode, type RefObject } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, X } from "lucide-react";
import { useLocale } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { Sheet, SheetClose, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Skeleton } from "@/components/ui/skeleton";
import { api, type FeedbackFilter } from "@/lib/api";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES, formatDate, type Locale } from "@/lib/i18n/locale";
import type { FeedbackItem, GeneratedBy, Quote } from "@/lib/product";
import { cn } from "@/lib/utils";
import { AiChip } from "./ai";
import { useChat, useChatSelection } from "./chat/chat-context";
import { FeedbackFacts } from "./feedback-detail";
import { ErrorNote } from "./error-note";
import { RequestTitle, RequestView } from "./request-detail";
import { SignalBadge } from "./status";
import { Num, SectionLabel } from "./text";

/*
 * The side sheet behind every « #123 » (T7.1): the PO opens a feedback where it is cited and sees the customer's
 * own words with their facts, without leaving the screen. One sheet per page, two levels at most: a list (a
 * theme's feedback, the evidence of a score) or a panel (« Pourquoi ? »), then one feedback, with « Revenir »
 * back to where it was opened from. A panel is a view of this same sheet, never a dialog inside a dialog.
 *
 * The sheet is not modal, so René's window stays usable with it: the window sits above the sheet (docked on the
 * left, or floating wherever the PO put it), the sheet above the page. The sheet draws its own dimmed backdrop (a
 * click there still closes it) and leaves the window's clicks and Esc to the window; opening a view never moves,
 * reduces or hides the window. Docked, the sheet never slides under the panel.
 */

export type SheetView =
  | { kind: "feedback"; id: number }
  /** A feature request (« demande »): what Priorisation ranks and what becomes a story (request-detail.tsx). */
  | { kind: "request"; id: number }
  | {
      kind: "list";
      title: string;
      description?: string;
      filter: FeedbackFilter;
      quotes?: Quote[];
      /** The title and description are the model's (a theme's name and problem): the run that wrote them. */
      by?: GeneratedBy | null;
    }
  | { kind: "panel"; title: string; description?: string; content: ReactNode };

type SheetState = { view: SheetView; parent: SheetView | null } | null;
type SheetApi = {
  /** A fresh sheet on this view. */
  open: (view: SheetView) => void;
  /** One level down from the open view (« Revenir » goes back to it); a fresh sheet when none is open. */
  push: (view: SheetView) => void;
  openFeedback: (id: number) => void;
  /** A sheet is open: René's pill keeps to its left. */
  shown: boolean;
};

const SheetContext = createContext<SheetApi | null>(null);

/** Whether an event's target sits inside René's window (its root element). */
function isInside(root: RefObject<HTMLElement | null> | undefined, target: EventTarget | null): boolean {
  return target instanceof Node && (root?.current?.contains(target) ?? false);
}

export function useFeedbackSheet(): SheetApi | null {
  return useContext(SheetContext);
}

export function FeedbackSheetProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<SheetState>(null);
  const shown = state !== null;
  const api = useMemo<SheetApi>(
    () => ({
      shown,
      open: (view) => setState({ view, parent: null }),
      push: (view) => setState((current) => ({ view, parent: current?.view ?? null })),
      // From a list or a panel: one level down, « Revenir » goes back. From the page: a fresh sheet.
      openFeedback: (id) =>
        setState((current) => ({
          view: { kind: "feedback", id },
          parent: current && current.view.kind !== "feedback" ? current.view : null,
        })),
    }),
    [shown],
  );
  const back = useCallback(
    () => setState((current) => (current?.parent ? { view: current.parent, parent: null } : current)),
    [],
  );
  const chat = useChat();
  const chatRoot = chat?.root;
  const inChat = (target: EventTarget | null) => isInside(chatRoot, target);
  // Radix judges a click outside when the click lands, after the chat may have re-rendered its target away (the pill
  // that opens the window, a swapped icon): where the pointer went down is recorded as it happens.
  const downInChat = useRef(false);
  useEffect(() => {
    const onDown = (e: PointerEvent) => {
      downInChat.current = isInside(chatRoot, e.target);
    };
    document.addEventListener("pointerdown", onDown, true);
    return () => document.removeEventListener("pointerdown", onDown, true);
  }, [chatRoot]);
  // Docked, René's panel holds the left edge: the sheet keeps to the room beside it.
  const dock = chat?.layout.kind === "docked" ? chat.layout.width : 0;
  return (
    <SheetContext.Provider value={api}>
      {children}
      {shown && (
        <div
          aria-hidden
          className="fixed inset-0 z-50 bg-black/10 duration-100 dark:bg-black/50 animate-in fade-in-0 supports-backdrop-filter:backdrop-blur-xs"
        />
      )}
      <Sheet open={shown} onOpenChange={(next) => !next && setState(null)} modal={false}>
        <SheetContent
          side="right"
          showCloseButton={false}
          // The assistant's window stays usable beside the sheet: its clicks and its Esc are its own.
          onPointerDownOutside={(e) => downInChat.current && e.preventDefault()}
          onFocusOutside={(e) => inChat(e.target) && e.preventDefault()}
          onEscapeKeyDown={(e) => inChat(document.activeElement) && e.preventDefault()}
          style={dock ? { maxWidth: `min(36rem, calc(100vw - ${dock}px))` } : undefined}
          className="w-full gap-0 p-0 data-[side=right]:sm:max-w-xl"
        >
          {state && <SheetBody view={state.view} onBack={state.parent ? back : null} />}
        </SheetContent>
      </Sheet>
    </SheetContext.Provider>
  );
}

/** A feedback id as a mono chip that opens it. Outside a provider it is plain text. */
export function FeedbackRef({ id, className }: { id: number | string; className?: string }) {
  const sheet = useFeedbackSheet();
  const locale = useLocale();
  const n = Number(id);
  if (!sheet || !Number.isInteger(n)) return <Num className={className}>#{id}</Num>;
  return (
    <button
      type="button"
      aria-haspopup="dialog"
      aria-label={DICTIONARIES[locale].feedback.open(n)}
      onClick={() => sheet.openFeedback(n)}
      className={cn(
        "inline-flex items-center rounded border bg-muted/50 px-1 font-mono text-xs tabular-nums text-foreground",
        "transition-colors hover:border-foreground/40 hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50",
        "outline-none",
        className,
      )}
    >
      #{id}
    </button>
  );
}

/** Several ids as chips, in the order given (an evidence list). */
export function FeedbackRefs({ ids, className }: { ids: readonly (number | string)[]; className?: string }) {
  if (ids.length === 0) return null;
  return (
    <span className={cn("inline-flex flex-wrap gap-1", className)}>
      {ids.map((id) => (
        <FeedbackRef key={id} id={id} />
      ))}
    </span>
  );
}

// ── The sheet's body ────────────────────────────────────────────────────────────────────────────────

function SheetBody({ view, onBack }: { view: SheetView; onBack: (() => void) | null }) {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const heading = useRef<HTMLHeadingElement>(null);
  const key = view.kind === "feedback" || view.kind === "request" ? `${view.kind}:${view.id}` : `${view.kind}:${view.title}`;
  useEffect(() => heading.current?.focus(), [key]); // a new view: focus its title, so readers hear it
  // What the PO opened becomes the assistant's context: a feedback, a request, or a theme's list.
  const themeId = view.kind === "list" && "theme" in view.filter ? view.filter.theme : null;
  useChatSelection("feedback", view.kind === "feedback" ? view.id : null);
  useChatSelection("request", view.kind === "request" ? view.id : null);
  useChatSelection("theme", themeId);

  const title =
    view.kind === "feedback"
      ? t.feedback.title(view.id)
      : view.kind === "request"
        ? t.chat.refs.request(view.id)
        : view.title;
  const description = view.kind === "feedback" || view.kind === "request" ? undefined : view.description;
  return (
    <>
      <SheetHeader className="gap-2 border-b p-5 pr-14">
        {onBack && (
          <Button variant="ghost" size="sm" className="-ml-2 w-fit" onClick={onBack}>
            <ArrowLeft aria-hidden />
            {t.feedback.back}
          </Button>
        )}
        <SheetTitle
          ref={heading}
          tabIndex={-1}
          className="text-lg font-semibold outline-none"
        >
          {view.kind === "feedback" ? (
            <>
              {t.feedback.label} <Num>#{view.id}</Num>
            </>
          ) : view.kind === "request" ? (
            <RequestTitle id={view.id} t={t} />
          ) : (
            title
          )}
        </SheetTitle>
        {view.kind === "list" && view.by !== undefined && <AiChip by={view.by} className="w-fit" />}
        {description ? (
          <SheetDescription lang={view.kind === "list" && view.by !== undefined ? "fr" : undefined}>
            {description}
          </SheetDescription>
        ) : (
          <SheetDescription className="sr-only">{title}</SheetDescription>
        )}
        <SheetClose asChild>
          <Button variant="ghost" size="icon-sm" className="absolute top-4 right-4" aria-label={t.feedback.close}>
            <X aria-hidden />
          </Button>
        </SheetClose>
      </SheetHeader>
      <div className="flex-1 overflow-y-auto p-5">
        {view.kind === "feedback" ? (
          <FeedbackView id={view.id} locale={locale} t={t} />
        ) : view.kind === "request" ? (
          <RequestView id={view.id} locale={locale} t={t} />
        ) : view.kind === "list" ? (
          <ListView filter={view.filter} quotes={view.quotes} locale={locale} t={t} />
        ) : (
          view.content
        )}
      </div>
    </>
  );
}

function FeedbackView({ id, locale, t }: { id: number; locale: Locale; t: Dictionary }) {
  const query = useQuery({ queryKey: ["feedback", id], queryFn: () => api.feedback(id) });
  if (query.isPending) return <Skeleton className="h-72 w-full rounded-lg" />;
  if (query.isError) return <ErrorNote error={query.error} byStatus={{ 404: t.feedback.notFound }} />;
  return <FeedbackFacts feedback={query.data} locale={locale} t={t} />;
}

function ListView({
  filter,
  quotes,
  locale,
  t,
}: {
  filter: FeedbackFilter;
  quotes?: Quote[];
  locale: Locale;
  t: Dictionary;
}) {
  const query = useQuery({ queryKey: ["feedback-list", filter], queryFn: () => api.feedbackList(filter) });
  return (
    <div className="flex flex-col gap-6">
      {quotes && quotes.length > 0 && (
        <section aria-labelledby="list-quotes" className="flex flex-col gap-2">
          <SectionLabel id="list-quotes">{t.themes.quotes}</SectionLabel>
          <ul className="flex flex-col gap-2">
            {quotes.map((q) => (
              <li key={q.feedback_id} className="flex flex-col gap-1 border-l-2 border-foreground/20 pl-3 text-sm">
                <q lang="fr">{q.text}</q>
                <span className="flex items-center gap-2 text-xs text-muted-foreground">
                  <FeedbackRef id={q.feedback_id} />
                  {t.common.channels[q.channel]}
                  {q.segment && ` · ${t.common.segments[q.segment]}`}
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}
      <section aria-labelledby="list-all" className="flex flex-col gap-2">
        {query.isSuccess && <SectionLabel id="list-all">{t.themes.allFeedback(query.data.length)}</SectionLabel>}
        {query.isPending ? (
          <Skeleton className="h-64 w-full rounded-lg" />
        ) : query.isError ? (
          <ErrorNote error={query.error} />
        ) : query.data.length === 0 ? (
          <p className="text-sm text-muted-foreground">{t.feedback.empty}</p>
        ) : (
          <ul className="flex flex-col divide-y rounded-lg border">
            {query.data.map((item) => (
              <ListRow key={item.id} item={item} locale={locale} t={t} />
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}

function ListRow({ item, locale, t }: { item: FeedbackItem; locale: Locale; t: Dictionary }) {
  const sheet = useFeedbackSheet();
  return (
    <li>
      <button
        type="button"
        onClick={() => sheet?.openFeedback(item.id)}
        aria-label={t.feedback.open(item.id)}
        className="flex w-full flex-col gap-1 p-3 text-left transition-colors outline-none hover:bg-muted/40 focus-visible:bg-muted/60 focus-visible:ring-3 focus-visible:ring-ring/50"
      >
        <span className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted-foreground">
          <Num className="text-foreground">#{item.id}</Num>
          <Num>{formatDate(item.received_at, locale)}</Num>
          <span>{t.common.channels[item.channel]}</span>
          {item.account && (
            <span>
              · {item.account.name} ({t.common.segments[item.account.segment]})
            </span>
          )}
          {item.suspicious_instruction && <SignalBadge signal="attention">{t.themes.flagged}</SignalBadge>}
          {item.internal_author && <SignalBadge signal="neutral">{t.ranking.relayed}</SignalBadge>}
        </span>
        <span className="line-clamp-2 text-sm" lang="fr">
          {item.quote}
        </span>
      </button>
    </li>
  );
}
