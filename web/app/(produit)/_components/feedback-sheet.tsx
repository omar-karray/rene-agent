"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, ExternalLink, X } from "lucide-react";
import { useLocale } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { Sheet, SheetClose, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Skeleton } from "@/components/ui/skeleton";
import { api, type FeedbackFilter } from "@/lib/api";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES, formatDate, formatDateTime, formatEuros, formatNumber, type Locale } from "@/lib/i18n/locale";
import type { FeedbackDetail, FeedbackItem, Quote } from "@/lib/product";
import { cn } from "@/lib/utils";
import { useChatSelection } from "./chat/chat-context";
import { ErrorNote } from "./error-note";
import { SignalBadge } from "./status";
import { Num, SectionLabel } from "./text";

/*
 * The side sheet behind every « #123 » (T7.1): the PO opens a feedback where it is cited and sees the customer's
 * own words with their facts, without leaving the screen. One sheet per page, two levels at most: a list (a
 * theme's feedback, the evidence of a score) or a panel (« Pourquoi ? »), then one feedback, with « Revenir »
 * back to where it was opened from. A panel is a view of this same sheet, never a dialog inside a dialog.
 */

export type SheetView =
  | { kind: "feedback"; id: number }
  | { kind: "list"; title: string; description?: string; filter: FeedbackFilter; quotes?: Quote[] }
  | { kind: "panel"; title: string; description?: string; content: ReactNode };

type SheetState = { view: SheetView; parent: SheetView | null } | null;
type SheetApi = { open: (view: SheetView) => void; openFeedback: (id: number) => void };

const SheetContext = createContext<SheetApi | null>(null);

export function useFeedbackSheet(): SheetApi | null {
  return useContext(SheetContext);
}

export function FeedbackSheetProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<SheetState>(null);
  const api = useMemo<SheetApi>(
    () => ({
      open: (view) => setState({ view, parent: null }),
      // From a list or a panel: one level down, « Revenir » goes back. From the page: a fresh sheet.
      openFeedback: (id) =>
        setState((current) => ({
          view: { kind: "feedback", id },
          parent: current && current.view.kind !== "feedback" ? current.view : null,
        })),
    }),
    [],
  );
  const back = useCallback(
    () => setState((current) => (current?.parent ? { view: current.parent, parent: null } : current)),
    [],
  );
  return (
    <SheetContext.Provider value={api}>
      {children}
      <Sheet open={state !== null} onOpenChange={(open) => !open && setState(null)}>
        <SheetContent
          side="right"
          showCloseButton={false}
          // Beside the docked assistant panel, not over it (`--chat-offset`, chat/chat-context.tsx).
          className="w-full gap-0 p-0 data-[side=right]:right-[var(--chat-offset,0px)] data-[side=right]:sm:max-w-xl"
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
  const key = view.kind === "feedback" ? `f${view.id}` : `${view.kind}:${view.title}`;
  useEffect(() => heading.current?.focus(), [key]); // a new view: focus its title, so readers hear it
  // What the PO opened becomes the assistant's context: a feedback, or a theme's list.
  const themeId = view.kind === "list" && "theme" in view.filter ? view.filter.theme : null;
  useChatSelection("feedback", view.kind === "feedback" ? view.id : null);
  useChatSelection("theme", themeId);

  const title = view.kind === "feedback" ? t.feedback.title(view.id) : view.title;
  const description = view.kind === "feedback" ? undefined : view.description;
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
          ) : (
            title
          )}
        </SheetTitle>
        {description ? (
          <SheetDescription>{description}</SheetDescription>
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

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-0.5">
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="text-sm">{children}</dd>
    </div>
  );
}

function FeedbackFacts({ feedback: f, locale, t }: { feedback: FeedbackDetail; locale: Locale; t: Dictionary }) {
  const ft = t.feedback;
  return (
    <div className="flex flex-col gap-6">
      {f.suspicious_instruction && (
        <div className="flex flex-col gap-1.5 rounded-lg border border-amber-300 bg-amber-50 p-3">
          <SignalBadge signal="attention" className="w-fit">
            {t.themes.flagged}
          </SignalBadge>
          <p className="text-xs text-amber-900">{t.themes.flaggedWhy}</p>
        </div>
      )}
      {f.internal_author && (
        <p className="rounded-lg border border-amber-200 bg-amber-50/60 px-3 py-2 text-xs text-amber-900">
          {ft.relayed}
        </p>
      )}

      <section aria-labelledby="fb-facts" className="flex flex-col gap-2">
        <SectionLabel id="fb-facts">{ft.facts}</SectionLabel>
        <dl className="grid grid-cols-2 gap-x-6 gap-y-3 sm:grid-cols-3">
          <Fact label={ft.received}>
            <Num>{formatDateTime(f.received_at, locale) ?? "—"}</Num>
          </Fact>
          <Fact label={ft.channel}>{t.common.channels[f.channel]}</Fact>
          <Fact label={ft.kind}>{f.kind ? ft.kinds[f.kind] : ft.unknown}</Fact>
          <Fact label={ft.urgency}>{f.urgency ? <Num>{ft.urgencyValue(f.urgency)}</Num> : ft.unknown}</Fact>
          <Fact label={ft.sentiment}>
            {f.sentiment ? (
              <>
                {t.themes.sentiment.sides[f.sentiment.side]}{" "}
                <Num className="text-muted-foreground">({formatNumber(f.sentiment.value, locale, 2)})</Num>
              </>
            ) : (
              ft.unknown
            )}
          </Fact>
          <Fact label={ft.language}>{f.language ? <Num>{f.language}</Num> : ft.unknown}</Fact>
        </dl>
      </section>

      {f.key_quote && !f.suspicious_instruction && (
        <section aria-labelledby="fb-quote" className="flex flex-col gap-2">
          <SectionLabel id="fb-quote">{ft.keyQuote}</SectionLabel>
          <blockquote className="border-l-2 border-foreground/30 pl-3 text-sm italic" lang="fr">
            {f.key_quote}
          </blockquote>
        </section>
      )}

      <section aria-labelledby="fb-text" className="flex flex-col gap-2">
        <SectionLabel id="fb-text">{ft.text}</SectionLabel>
        {/* The customer's own words, escaped by React, line breaks kept. Read by the PO only. */}
        <p className="rounded-lg border bg-muted/30 p-4 text-sm leading-relaxed whitespace-pre-line" lang="fr">
          {f.text}
        </p>
        {f.truncated && <p className="text-xs text-muted-foreground">{ft.truncated}</p>}
      </section>

      <section aria-labelledby="fb-account" className="flex flex-col gap-2">
        <SectionLabel id="fb-account">{ft.account}</SectionLabel>
        {f.account ? (
          <div className="flex flex-col gap-2 rounded-lg border p-4">
            <p className="font-medium">
              {f.account.name} <Num className="text-xs text-muted-foreground">{f.account.id}</Num>
            </p>
            <dl className="grid grid-cols-3 gap-x-6">
              <Fact label={ft.segment}>{t.common.segments[f.account.segment]}</Fact>
              <Fact label={ft.plan}>{f.account.plan}</Fact>
              <Fact label={ft.arr}>
                <Num>{formatEuros(f.account.arr, locale)}</Num>
              </Fact>
            </dl>
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">{ft.noAccount}</p>
        )}
      </section>

      <div className="grid gap-6 sm:grid-cols-2">
        <section aria-labelledby="fb-themes" className="flex flex-col gap-2">
          <SectionLabel id="fb-themes">{ft.themes}</SectionLabel>
          {f.themes.length ? (
            <ul className="flex flex-col gap-1 text-sm" lang="fr">
              {f.themes.map((theme) => (
                <li key={theme.id}>{theme.label}</li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-muted-foreground">{ft.none}</p>
          )}
        </section>
        <section aria-labelledby="fb-requests" className="flex flex-col gap-2">
          <SectionLabel id="fb-requests">{ft.requests}</SectionLabel>
          {f.requests.length ? (
            <ul className="flex flex-col gap-1 text-sm">
              {f.requests.map((r) => (
                <li key={r.id} className="flex flex-wrap items-center gap-2">
                  <span lang="fr">{r.title}</span>
                  {r.kind === "bug" && <SignalBadge signal="S3">{ft.kinds.bug}</SignalBadge>}
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-muted-foreground">{ft.none}</p>
          )}
        </section>
      </div>

      <section aria-labelledby="fb-source" className="flex flex-col gap-2">
        <SectionLabel id="fb-source">{ft.source}</SectionLabel>
        {f.source.url ? (
          <a
            href={f.source.url}
            target="_blank"
            rel="noreferrer"
            className="inline-flex w-fit items-center gap-1 text-sm font-medium underline-offset-4 hover:underline"
          >
            {ft.openSource}
            <ExternalLink className="size-3.5" aria-hidden />
          </a>
        ) : (
          <p className="text-xs text-muted-foreground">{ft.sourceUnchecked}</p>
        )}
        <Num className="text-xs break-all text-muted-foreground">{f.source.ref}</Num>
      </section>
    </div>
  );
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
