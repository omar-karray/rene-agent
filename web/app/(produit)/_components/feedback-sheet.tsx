"use client";

import {
  createContext,
  Fragment,
  useCallback,
  useContext,
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
  type ComponentProps,
  type KeyboardEvent,
  type ReactNode,
  type RefObject,
} from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, ArrowUpRight, Check, ChevronRight, Copy, ExternalLink, Mail, MailOpen, MoreHorizontal, X } from "lucide-react";
import { useLocale } from "@/components/locale";
import { ObjectKey } from "@/components/object-key";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Skeleton } from "@/components/ui/skeleton";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { api, type FeedbackFilter } from "@/lib/api";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES, formatDate, type Locale } from "@/lib/i18n/locale";
import { formatKey } from "@/lib/keys";
import { titleByPo } from "@/lib/written-by";
import { EVIDENCE_PAGE_SIZE, requestPath, useRequestDetail, useStoryDetail, useThemeDetail } from "@/lib/objects";
import type { FeedbackItem, GeneratedBy, Quote } from "@/lib/product";
import { cn } from "@/lib/utils";
import type { WhatIf } from "../priorisation/use-plan";
import { ReneIcon } from "@/components/kit/rene-mark";
import { AiChip, AiText } from "./ai";
import { useChat, useChatSelection } from "./chat/chat-context";
import { DoneLine, DoneScope } from "./edit/done";
import { useAnalysisSwitch } from "./edit/feedback-edit";
import { useTitleRename } from "./edit/title-edit";
import { PANEL_EDIT } from "./edit/need-edit";
import { ThemeActions } from "./edit/theme-edit";
import { ErrorNote } from "./error-note";
import { EVIDENCE_ANCHOR, EvidencePanel, Pager } from "./evidence-panel";
import { FeedbackBody, FeedbackSkeleton, type PageStatus } from "./feedback-detail";
import type { FluxBacklog } from "./feedback-route";
import { FadeRow } from "./fade-row";
import { CHIP, PanelChip } from "./object-chip";
import { ObjectHover } from "./object-hover";
import { RequestActions, RequestPanel } from "./request-detail";
import { StoryPanel } from "./story-detail";
import { SignalBadge } from "./status";
import { Num, SectionLabel } from "./text";
import { ThemePanel } from "./theme-detail";
import { ReneStrip } from "./live/rene-work";
import { useAnalyseFeedback, useFeedbackLive } from "./use-feedback-live";
import { useMarkSeen } from "./use-seen";
import { OnUrlSearch } from "./url-param";

/*
 * The side panel (T7.1, TU.3, TU.6): one panel for every object of the chain, so a list never sends the PO away from
 * the page. A row, a title or an id opens the object here, at the right edge; ↗ « Ouvrir la page » goes to its full
 * page (a theme, a request, a story) for deep work; ✕ or Esc closes it and gives the focus back to what opened it.
 * A link inside the panel (a request's theme, a theme's feedback, a chip) replaces the panel's content, and ← walks
 * the panel's own history back; the trail above the content shows that history and goes back to any step of it.
 *
 * Every object view has an address on the page it opens over, one at a time: `?feedback=397`, `?theme=1`,
 * `?request=1`, `?story=1`; so has a request's evidence (`?evidence=1`, TU.9: « Preuves de REQ-1 », 20 at a time).
 * Opening from the page adds one browser history entry (a row clicked while the panel is open replaces it), every
 * step inside the panel adds one, so the browser's back and forward walk the same steps as ←; a reload or a shared
 * link reopens the same view. On Stories, `?story=` is an old link to a story's page, which it redirects to
 * (/stories/{id}): never the panel's. A list (a theme's feedback opened from Accueil, a bug's reports) is a view
 * without an address: it carries what one id cannot say (a title, quotes), so it opens fresh, never deeper than an
 * addressed view (← and the browser's back would then disagree). The evidence is one request's, named by its id: it
 * has an address, and opens from inside the panel (a theme's requests, a request's newest evidence).
 *
 * TU.9's rule: in the product, the PO leaves a page only by the nav bar or this header's ↗ (a new tab); everything
 * else (a chip, a count of evidence, a rank) opens here, ← back.
 *
 * The panel is not modal, so the page and René's window stay usable beside it: the list it was opened from keeps its
 * selection, a click on another row switches the panel (rows are marked `data-panel-trigger`), a click elsewhere
 * closes it; René's window sits above it and keeps its own clicks and Esc, and never covers it (chat-window.tsx reads
 * `shown`). Tab and Shift+Tab loop inside the panel. A page can lend the panel its context (`usePanelPage`): Flux
 * its backlog links, Priorisation the lens of its plan and its what-if.
 */

/** The objects with an address and a panel view, in the chain's order. */
export const PANEL_OBJECTS = ["feedback", "theme", "request", "story"] as const;
export type PanelObject = (typeof PANEL_OBJECTS)[number];
/** Every panel parameter of an address: the objects, and a request's evidence. */
const PANEL_PARAMS = [...PANEL_OBJECTS, "evidence"] as const;
type PanelParam = (typeof PANEL_PARAMS)[number];

/** A need of a feedback to bring into view: its position in the reading (Flux's need chips). */
export type NeedFocus = { need: number };

export type SheetView =
  /** `focus`: scrolled to that need's card (a need chip clicked on Flux's row). */
  | { kind: "feedback"; id: number; focus?: NeedFocus }
  /** `focus: "feedback"`: scrolled to the theme's feedback list (« Voir les n retours »). */
  | { kind: "theme"; id: number; focus?: "feedback" }
  /** A feature request (« demande »). `focus: "why"`: scrolled to « Pourquoi ce rang ? ». */
  | { kind: "request"; id: number; focus?: "why" }
  | { kind: "story"; id: number }
  /** A request's evidence, whole, a page at a time (« Preuves de REQ-1 »); `id` is the request's. */
  | { kind: "evidence"; id: number }
  | {
      kind: "list";
      title: string;
      description?: string;
      filter: FeedbackFilter;
      quotes?: Quote[];
      /** The title and description are the model's (a theme's name and problem): the run that wrote them. */
      by?: GeneratedBy | null;
    };

/** What a page lends the panel while it is on screen. */
export type PanelPage = {
  /** Flux: a feedback's own backlog links (comments and Intake tickets included), shown in its panel. */
  feedbackBacklog?: (feedbackId: number) => FluxBacklog | undefined;
  /** Flux: the feedback's analysis state as its row says it (partial, out, another person's session). */
  feedbackStatus?: (feedbackId: number) => PageStatus | undefined;
  /**
   * Priorisation (and a request's page): the lens the plan is shown under, so a request's place and « Pourquoi ? »
   * follow it; on Priorisation, the page's what-if, which the request panel's « Simuler » fields feed.
   */
  plan?: { lens: string | null; whatIf?: WhatIf };
};

type SheetApi = {
  /** A fresh panel on this view, from the page (or René's window): the focus comes back to the caller on close. */
  open: (view: SheetView) => void;
  /** From inside the panel: this view replaces the content, ← comes back. A fresh panel when none is open. */
  push: (view: SheetView) => void;
  openFeedback: (id: number) => void;
  /** Closes the panel; its address leaves the page's. */
  close: () => void;
  /** A panel is open: René's pill keeps to its left. */
  shown: boolean;
  /** The view on screen (Flux keeps the row of the feedback shown selected). */
  view: SheetView | null;
};

const SheetContext = createContext<SheetApi | null>(null);
/** True inside the panel: links there push onto the panel's history instead of opening a fresh one. */
const InPanelContext = createContext(false);
const PanelPageContext = createContext<PanelPage | null>(null);
const PanelPageSetter = createContext<((update: (page: PanelPage | null) => PanelPage | null) => void) | null>(null);

/** The attribute that marks what opens the panel: a click there switches the panel instead of closing it. */
export const PANEL_TRIGGER = "data-panel-trigger";

const STORIES_PATH = "/stories";

/** On Stories, `?story=` is an old link to a story's page (it redirects to /stories/{id}): never the panel's. */
function pageOwns(pathname: string, kind: PanelParam): boolean {
  return kind === "story" && pathname === STORIES_PATH;
}

/** A view's address (« theme:1 »); "" for a list, which has none. */
function addressOf(view: SheetView | undefined): string {
  return view && view.kind !== "list" ? `${view.kind}:${view.id}` : "";
}

function viewFromUrl(params: URLSearchParams, pathname: string): SheetView | null {
  for (const kind of PANEL_PARAMS) {
    const value = params.get(kind);
    if (!pageOwns(pathname, kind) && value !== null && /^\d+$/.test(value)) return { kind, id: Number(value) };
  }
  return null;
}

/** Writes the view's address into the page's (the other panel parameters removed), as a new entry or in place. */
function writeAddress(view: SheetView | null, mode: "push" | "replace"): void {
  const url = new URL(window.location.href);
  for (const kind of PANEL_PARAMS) if (!pageOwns(url.pathname, kind)) url.searchParams.delete(kind);
  if (view && view.kind !== "list") url.searchParams.set(view.kind, String(view.id));
  if (url.href === window.location.href) return;
  // The Next.js router follows native history calls whose state is null (`useSearchParams` sees the new address).
  if (mode === "push") window.history.pushState(null, "", url);
  else window.history.replaceState(null, "", url);
}

/** Whether an event's target sits inside René's window (its root element). */
function isInside(root: RefObject<HTMLElement | null> | undefined, target: EventTarget | null): boolean {
  return target instanceof Node && (root?.current?.contains(target) ?? false);
}

function isTrigger(target: EventTarget | null): boolean {
  return target instanceof Element && target.closest(`[${PANEL_TRIGGER}]`) !== null;
}

/**
 * Whether an event's target is a link (the navigation, a tab, a « see all »). Closing the panel on its pointer-down
 * rewrites the address before the click lands, and the click is lost: the PO needed a second one. A link is left to
 * do its job in one click; leaving the page closes the panel anyway (`fromUrl`), and a link that stays on the page
 * keeps it open beside the new view.
 */
function isLink(target: EventTarget | null): boolean {
  return target instanceof Element && target.closest("a[href]") !== null;
}

/** Whether an element sits in a field the PO is editing in the panel (a need's sentence, a title). */
function isEditing(element: Element | null): boolean {
  return element?.closest(`[${PANEL_EDIT}]`) != null;
}

export function useFeedbackSheet(): SheetApi | null {
  return useContext(SheetContext);
}

/** Opens a view where the caller sits: fresh from the page, one step deeper from inside the panel. */
export function useOpenPanel(): ((view: SheetView) => void) | null {
  const sheet = useContext(SheetContext);
  const inPanel = useContext(InPanelContext);
  if (!sheet) return null;
  return inPanel ? sheet.push : sheet.open;
}

/** Lends the panel the page's context while the page is on screen. `page` must be stable (memoised). */
export function usePanelPage(page: PanelPage): void {
  const set = useContext(PanelPageSetter);
  useEffect(() => {
    if (!set) return;
    set(() => page);
    return () => set((current) => (current === page ? null : current));
  }, [set, page]);
}

export function usePanelPageContext(): PanelPage | null {
  return useContext(PanelPageContext);
}

/** One step of the panel's history; `pushed`: it added a browser history entry, so ← is the browser's back. */
type Entry = { view: SheetView; pushed: boolean };

export function FeedbackSheetProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const [stack, setStack] = useState<Entry[]>([]);
  // The handlers and the address reader decide from the latest stack, not the last render's.
  const stackRef = useRef<Entry[]>([]);
  const commit = useCallback((next: Entry[]) => {
    stackRef.current = next;
    setStack(next);
  }, []);
  const [page, setPage] = useState<PanelPage | null>(null);
  const contentRef = useRef<HTMLDivElement>(null);
  const returnTo = useRef<HTMLElement | null>(null);
  const pathnameRef = useRef<string | null>(null);

  const top = stack.at(-1);
  const shown = top !== undefined;

  const show = useCallback(
    (view: SheetView, deeper: boolean) => {
      // Stories is the story's page: a story opened there goes to its editor.
      if (view.kind === "story" && window.location.pathname === STORIES_PATH) {
        commit([]);
        router.push(`${STORIES_PATH}?story=${view.id}`);
        return;
      }
      const current = stackRef.current;
      const last = current.at(-1);
      if (deeper && last) {
        if (addressOf(view) === addressOf(last.view)) {
          commit([...current.slice(0, -1), { ...last, view }]); // the same object, another focus
          return;
        }
        commit([...current, { view, pushed: view.kind !== "list" }]);
        if (view.kind !== "list") writeAddress(view, "push");
        return;
      }
      // From the page: the focus comes back to what opened the panel (the row clicked, even while it was open).
      const active = document.activeElement;
      if (active instanceof HTMLElement && !contentRef.current?.contains(active)) returnTo.current = active;
      commit([{ view, pushed: false }]);
      writeAddress(view, last ? "replace" : "push");
    },
    [commit, router],
  );

  const close = useCallback(() => {
    if (stackRef.current.length === 0) return;
    commit([]);
    writeAddress(null, "replace");
  }, [commit]);

  const back = useCallback(() => {
    const current = stackRef.current;
    const last = current.at(-1);
    if (!last || current.length < 2) return;
    if (last.pushed) {
      window.history.back(); // the address reader pops the panel's history with the browser's
      return;
    }
    const next = current.slice(0, -1);
    commit(next);
    writeAddress(next.at(-1)?.view ?? null, "replace");
  }, [commit]);

  // The trail: back to any earlier step at once. Steps that added a browser history entry are walked back by the
  // browser (the address reader then cuts the panel's history to the address it lands on), the others by hand.
  const backTo = useCallback(
    (index: number) => {
      const current = stackRef.current;
      if (index < 0 || index >= current.length - 1) return;
      const pushed = current.slice(index + 1).filter((e) => e.pushed).length;
      if (pushed > 0 && addressOf(current[index].view) !== "") {
        window.history.go(-pushed);
        return;
      }
      const next = current.slice(0, index + 1);
      commit(next);
      writeAddress(next.at(-1)?.view ?? null, "replace");
    },
    [commit],
  );

  // The address leads: on arrival (a reload, a shared link, René's links), on back and forward, on a new page.
  const fromUrl = useCallback(
    (params: URLSearchParams, pathname: string) => {
      const wanted = viewFromUrl(params, pathname);
      const current = stackRef.current;
      const moved = pathnameRef.current !== null && pathnameRef.current !== pathname;
      pathnameRef.current = pathname;
      if (moved) {
        commit(wanted ? [{ view: wanted, pushed: false }] : []);
        return;
      }
      const key = addressOf(wanted ?? undefined);
      if (addressOf(current.at(-1)?.view) === key) return; // the panel wrote it, or nothing changed
      // Back, one step (←, the browser) or several (the trail): the panel's history down to the address landed on.
      const at = current.findLastIndex((e, i) => i < current.length - 1 && addressOf(e.view) === key);
      if (at >= 0) commit(current.slice(0, at + 1));
      else if (!wanted) commit([]);
      else if (current.length === 0) commit([{ view: wanted, pushed: false }]);
      else commit([...current, { view: wanted, pushed: true }]); // forward
    },
    [commit],
  );

  const value = useMemo<SheetApi>(
    () => ({
      shown,
      view: top?.view ?? null,
      open: (view) => show(view, false),
      push: (view) => show(view, true),
      openFeedback: (id) => show({ kind: "feedback", id }, false),
      close,
    }),
    [shown, top, show, close],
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
  // Docked, René's panel holds the left edge: the side panel keeps to the room beside it.
  const dock = chat?.layout.kind === "docked" ? chat.layout.width : 0;
  return (
    <SheetContext.Provider value={value}>
      <PanelPageSetter.Provider value={setPage}>
        <OnUrlSearch onSearch={fromUrl} />
        {children}
        <Sheet open={shown} onOpenChange={(next) => !next && close()} modal={false}>
          <SheetContent
            ref={contentRef}
            side="right"
            showCloseButton={false}
            // René's window, the rows that open the panel and links stay usable beside it: their clicks are their own.
            onPointerDownOutside={(e) => (downInChat.current || isTrigger(e.target) || isLink(e.target)) && e.preventDefault()}
            // Focus leaving is never the PO's click (a menu, a dialog, René's window taking it): only a click closes
            // the panel (ADR-127 rule 4).
            onFocusOutside={(e) => e.preventDefault()}
            // Esc in René's window is his; in a field the PO is editing (R5), it leaves the field, not the panel.
            onEscapeKeyDown={(e) => (inChat(document.activeElement) || isEditing(document.activeElement)) && e.preventDefault()}
            onCloseAutoFocus={(e) => {
              e.preventDefault();
              if (returnTo.current?.isConnected) returnTo.current.focus();
              returnTo.current = null;
            }}
            onKeyDown={loopFocus}
            style={dock ? { maxWidth: `min(36rem, calc(100vw - ${dock}px))` } : undefined}
            className="gap-0 p-0 shadow-xl data-[side=right]:w-full data-[side=right]:sm:max-w-xl"
          >
            {top && (
              <PanelPageContext.Provider value={page}>
                <InPanelContext.Provider value>
                  <DoneScope>
                    <SheetBody
                      view={top.view}
                      below={stack.at(-2)?.view ?? null}
                      trail={stack.map((e) => e.view)}
                      onBack={back}
                      onBackTo={backTo}
                      onClose={close}
                    />
                  </DoneScope>
                </InPanelContext.Provider>
              </PanelPageContext.Provider>
            )}
          </SheetContent>
        </Sheet>
      </PanelPageSetter.Provider>
    </SheetContext.Provider>
  );
}

const TABBABLE = 'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

/** Tab and Shift+Tab loop inside the panel (the page and René's window stay reachable by pointer and shortcut). */
function loopFocus(event: KeyboardEvent<HTMLDivElement>) {
  if (event.key !== "Tab" || event.defaultPrevented) return;
  const items = [...event.currentTarget.querySelectorAll<HTMLElement>(TABBABLE)].filter((el) => el.offsetParent !== null);
  const first = items[0];
  const last = items.at(-1);
  if (!first || !last) return;
  const active = document.activeElement;
  if (event.shiftKey && (active === first || !items.includes(active as HTMLElement))) {
    event.preventDefault();
    last.focus();
  } else if (!event.shiftKey && active === last) {
    event.preventDefault();
    first.focus();
  }
}

/** A feedback as its key (FB-382), a mono chip that opens it. Outside a provider it is plain text. */
export function FeedbackRef({ id, className }: { id: number | string; className?: string }) {
  const openPanel = useOpenPanel();
  const locale = useLocale();
  const n = Number(id);
  if (!Number.isInteger(n)) return <Num className={className}>{id}</Num>;
  // Its card on hover and focus, as every object chip (TU.9): channel, date, account, the first words of the text.
  const value = { type: "feedback", id: n } as const;
  if (!openPanel) {
    return (
      <ObjectHover value={value}>
        <span tabIndex={0} className={cn("rounded outline-none focus-visible:ring-3 focus-visible:ring-ring/50", className)}>
          <ObjectKey type="feedback" id={n} />
        </span>
      </ObjectHover>
    );
  }
  return (
    <ObjectHover value={value}>
      <button
        type="button"
        aria-haspopup="dialog"
        aria-label={DICTIONARIES[locale].feedback.open(n)}
        onClick={() => openPanel({ kind: "feedback", id: n })}
        {...{ [PANEL_TRIGGER]: "" }}
        className={cn(
          "inline-flex items-center rounded border bg-muted/50 px-1 font-mono text-xs tabular-nums text-foreground",
          "transition-colors hover:border-foreground/40 hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50",
          "outline-none",
          className,
        )}
      >
        <ObjectKey type="feedback" id={n} />
      </button>
    </ObjectHover>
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

/**
 * A button that opens an object in the panel: fresh from the page, one step deeper from inside the panel. Outside a
 * provider it renders its children plain.
 */
export function PanelLink({
  to,
  className,
  children,
  onClick,
  ...props
}: { to: SheetView } & Omit<ComponentProps<"button">, "type">) {
  const openPanel = useOpenPanel();
  if (!openPanel) return <span className={className}>{children}</span>;
  return (
    <button
      type="button"
      aria-haspopup="dialog"
      {...props}
      {...{ [PANEL_TRIGGER]: "" }}
      onClick={(e) => {
        onClick?.(e);
        openPanel(to);
      }}
      className={cn("text-left", className)}
    >
      {children}
    </button>
  );
}

/** A link to a page that closes the panel as it goes: an object page opened from inside the panel replaces it. */
export function SheetLink({ onClick, ...props }: ComponentProps<typeof Link>) {
  const sheet = useFeedbackSheet();
  return (
    <Link
      {...props}
      onClick={(e) => {
        onClick?.(e);
        sheet?.close();
      }}
    />
  );
}

// ── The panel's body ────────────────────────────────────────────────────────────────────────────────

/**
 * The panel's breadcrumb (owner, 2026-12-08): the PO's own path in the panel, never the objects around the one on
 * screen (a theme's requests are listed in its body). Nothing for a panel opened on one object; « TH-1 › REQ-1 » once
 * a request was opened from the theme. Each step is the chat's chip; a click goes back to it (several steps at once,
 * as ← does one); the view on screen is the filled one. One line, no scrollbar: its edges fade where there is
 * more, and it opens on the last step (`FadeRow`).
 */
function PanelTrail({
  views,
  onBackTo,
  t,
}: {
  views: readonly SheetView[];
  onBackTo: (index: number) => void;
  t: Dictionary;
}) {
  if (views.length < 2) return null;
  const last = views.length - 1;
  return (
    <nav aria-label={t.objects.chain.trail} className="mb-5 min-w-0 text-sm">
      <FadeRow deps={views.length}>
        {views.map((view, i) => (
          <Fragment key={`${i}:${addressOf(view)}`}>
            {i > 0 && (
              <li aria-hidden className="flex shrink-0">
                <ChevronRight className="size-3.5 opacity-60" />
              </li>
            )}
            <li className="flex shrink-0 items-center">
              {view.kind === "list" || view.kind === "evidence" ? (
                i === last ? (
                  <span aria-current="page" className={cn(CHIP, "bg-muted font-medium text-foreground")}>
                    {viewName(view, t)}
                  </span>
                ) : (
                  <button
                    type="button"
                    onClick={() => onBackTo(i)}
                    aria-label={t.objects.chain.backTo(viewName(view, t))}
                    className={cn(
                      CHIP,
                      "cursor-pointer transition-colors outline-none hover:border-foreground/40 hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50",
                    )}
                  >
                    {viewName(view, t)}
                  </button>
                )
              ) : (
                <PanelChip
                  type={view.kind}
                  id={view.id}
                  current={i === last}
                  onOpen={i === last ? undefined : () => onBackTo(i)}
                />
              )}
            </li>
          </Fragment>
        ))}
      </FadeRow>
    </nav>
  );
}

/** A view's name in the header and in « Revenir à … »: « Thème TH-1 », « Preuves de REQ-1 », or a list's title. */
function viewName(view: SheetView, t: Dictionary): string {
  if (view.kind === "list") return view.title;
  if (view.kind === "evidence") return t.objects.panel.evidence(formatKey("request", view.id));
  return t.objects.panel.name(view.kind, view.id);
}

/** The key the header's copy button gives: the object's, or the request's for its evidence. */
function keyOf(view: Exclude<SheetView, { kind: "list" }>): string {
  return formatKey(view.kind === "evidence" ? "request" : view.kind, view.id);
}

/** The full page of a view, when it has one (a feedback has none: the panel is its whole view). */
function pageOf(view: SheetView, lens: string | null): string | null {
  switch (view.kind) {
    case "theme":
      return `/analyse/themes/${view.id}`;
    case "request":
      return requestPath(view.id, lens);
    case "evidence":
      return `${requestPath(view.id, lens)}#${EVIDENCE_ANCHOR}`;
    case "story":
      return `${STORIES_PATH}/${view.id}`;
    default:
      return null;
  }
}

/**
 * The name of what the panel shows (a theme's label, a request's or a story's title) and whether the PO set it herself
 * (ADR-063: then it carries no René mark), read from the same queries as the panel's body, so it costs no extra
 * request. Null for a feedback (it has no name), an evidence list (its header names it), and while loading: the
 * header then shows the reference alone (« Thème TH-1 »).
 */
function useViewTitle(view: SheetView, lens: string | null): { text: string; po: boolean } | null {
  const theme = useThemeDetail(view.kind === "theme" ? view.id : null);
  const request = useRequestDetail(view.kind === "request" ? view.id : null, lens);
  const story = useStoryDetail(view.kind === "story" ? view.id : null);
  if (view.kind === "theme" && theme.data) return { text: theme.data.label, po: titleByPo(theme.data) };
  if (view.kind === "request" && request.data) {
    return { text: request.data.title, po: titleByPo(request.data) };
  }
  if (view.kind === "story" && story.data) return { text: story.data.story.title, po: titleByPo(story.data) };
  return null;
}

/** Copies an object's reference (« Thème #1 »), to paste into René's chat or a message; a check mark says it worked. */
function CopyRef({ reference }: { reference: string }) {
  const p = DICTIONARIES[useLocale()].objects.panel;
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    if (!copied) return;
    const timer = setTimeout(() => setCopied(false), 1500);
    return () => clearTimeout(timer);
  }, [copied]);
  const label = copied ? p.copied : p.copyRef(reference);
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <Button
          variant="ghost"
          size="icon-sm"
          className="size-5 text-muted-foreground"
          aria-label={label}
          onClick={() => void navigator.clipboard.writeText(reference).then(() => setCopied(true))}
        >
          {copied ? <Check className="size-3" aria-hidden /> : <Copy className="size-3" aria-hidden />}
        </Button>
      </TooltipTrigger>
      <TooltipContent>{label}</TooltipContent>
    </Tooltip>
  );
}

function SheetBody({
  view,
  below,
  trail,
  onBack,
  onBackTo,
  onClose,
}: {
  view: SheetView;
  below: SheetView | null;
  /** The panel's history, oldest first, the view on screen last. */
  trail: readonly SheetView[];
  onBack: () => void;
  onBackTo: (index: number) => void;
  onClose: () => void;
}) {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const p = t.objects.panel;
  const page = usePanelPageContext();
  const heading = useRef<HTMLHeadingElement>(null);
  const key = `${addressOf(view)}:${view.kind === "list" ? view.title : ""}`;
  useEffect(() => heading.current?.focus(), [key]); // a new view: focus its title, so readers hear it
  // What the PO opened becomes René's context: a feedback, a theme, a request, a story.
  const listTheme = view.kind === "list" && "theme" in view.filter ? view.filter.theme : null;
  useChatSelection("feedback", view.kind === "feedback" ? view.id : null);
  useChatSelection("theme", view.kind === "theme" ? view.id : listTheme);
  useChatSelection("request", view.kind === "request" || view.kind === "evidence" ? view.id : null);
  useChatSelection("story", view.kind === "story" ? view.id : null);

  const name = viewName(view, t);
  const lens = page?.plan?.lens ?? null;
  const title = useViewTitle(view, lens);
  const href = pageOf(view, lens);
  return (
    <>
      <SheetHeader className="flex-row items-center gap-1 border-b px-3 py-3">
        {below && (
          <HeaderButton label={p.back(viewName(below, t))} onClick={onBack}>
            <ArrowLeft aria-hidden />
          </HeaderButton>
        )}
        <PanelHeading
          key={addressOf(view)}
          view={view}
          title={title}
          name={name}
          heading={heading}
          indent={!below}
          t={t}
        />
        <SheetDescription className="sr-only">{name}</SheetDescription>
        {href && (
          <HeaderButton label={p.openPage} labelFull={p.openPageLabel(name)} href={href} newTab>
            <ArrowUpRight aria-hidden />
          </HeaderButton>
        )}
        {/* A feedback's actions: the PO's « ouvert » mark first (Flux spec § 0.1: opening it here marks it opened,
            « Marquer comme non lu » sets it back), then « Plus d'actions ». */}
        {view.kind === "feedback" && <SeenToggle key={view.id} id={view.id} t={t} />}
        {view.kind === "feedback" && <FeedbackActions id={view.id} t={t} />}
        {/* A request's « Plus d'actions »: its edits (merge, move, « Pas une demande »), « Voir dans Priorisation ». */}
        {view.kind === "request" && <RequestActions key={view.id} id={view.id} />}
        {/* A theme's: merge it with another, delete it (R5). */}
        {view.kind === "theme" && <ThemeActions key={view.id} id={view.id} />}
        <HeaderButton label={p.close} onClick={onClose}>
          <X aria-hidden />
        </HeaderButton>
      </SheetHeader>
      {/* René at work on the object the panel shows (R7 board 5, the strip): under the header, whatever the scroll. */}
      {(view.kind === "request" || view.kind === "theme" || view.kind === "story") && (
        <ReneStrip key={addressOf(view)} kind={view.kind} id={view.id} />
      )}
      <div className="scroll-thin flex-1 overflow-y-auto p-5">
        {/* The PO's last edit in this panel (R5): what changed, « Annuler ». Above the view: it may have removed it. */}
        <DoneLine className="mb-4" />
        <PanelTrail views={trail} onBackTo={onBackTo} t={t} />
        {view.kind === "feedback" ? (
          <FeedbackView id={view.id} focus={view.focus ?? null} locale={locale} t={t} />
        ) : view.kind === "theme" ? (
          <ThemePanel key={view.id} id={view.id} focus={view.focus ?? null} />
        ) : view.kind === "request" ? (
          <RequestPanel key={view.id} id={view.id} focus={view.focus ?? null} />
        ) : view.kind === "story" ? (
          <StoryPanel key={view.id} id={view.id} />
        ) : view.kind === "evidence" ? (
          <EvidenceView key={view.id} requestId={view.id} />
        ) : (
          <ListView view={view} locale={locale} t={t} />
        )}
      </div>
    </>
  );
}

/**
 * The panel's title: the object's name or title (René's mark, or the PO's), its key and copy button; for a request or a
 * theme, « Renommer » beside it on hover and focus (R5: the PO edits titles here, never in a card or a row), the field
 * taking the title's place while they type. Keyed by the view: a new view never inherits an open field.
 */
function PanelHeading({
  view,
  title,
  name,
  heading,
  indent,
  t,
}: {
  view: SheetView;
  title: { text: string; po: boolean } | null;
  name: string;
  heading: RefObject<HTMLHeadingElement | null>;
  indent: boolean;
  t: Dictionary;
}) {
  const p = t.objects.panel;
  const renamed = view.kind === "request" || view.kind === "theme" ? view : null;
  const rename = useTitleRename({ type: renamed?.kind ?? "request", id: renamed?.id ?? 0, shown: title?.text ?? "", t });
  const editing = renamed !== null && rename.editor !== undefined;
  return (
    <div className={cn("group/title flex min-w-0 flex-1 items-center gap-2", indent && "pl-2")}>
      <SheetTitle
        ref={heading}
        tabIndex={-1}
        className={cn("line-clamp-2 min-w-0 text-base leading-snug font-semibold outline-none", editing && "sr-only")}
      >
        {title ? (
          // René's name or title carries his mark; the PO's own (ADR-063) the PO's. A change plays here as it lands.
          <AiText key={addressOf(view)} lang="fr" po={title.po} live={view.kind !== "list" ? { target: keyOf(view) } : undefined}>
            {title.text}
          </AiText>
        ) : (
          name
        )}
      </SheetTitle>
      {editing && rename.editor}
      {renamed && title && !editing && (
        <span className="-ml-1 opacity-0 transition-opacity group-hover/title:opacity-100 group-has-[button:focus-visible]/title:opacity-100 [@media(hover:none)]:opacity-100">
          {rename.button}
        </span>
      )}
      {view.kind !== "list" && !editing && (
        // The reference beside the name, and its copy button (to paste into René's chat).
        <span className="flex shrink-0 items-center gap-0.5 text-xs text-muted-foreground">
          {title && view.kind !== "evidence" && (
            <span className="whitespace-nowrap">
              {p.kinds[view.kind]} <ObjectKey type={view.kind} id={view.id} />
            </span>
          )}
          {/* The key, what René reads: « TH-1 » pasted into the chat names this theme and nothing else. */}
          <CopyRef reference={keyOf(view)} />
        </span>
      )}
    </div>
  );
}

/** An icon button of the panel's header, its name in a tooltip and for screen readers; a link when `href` is set. */
function HeaderButton({
  label,
  labelFull = label,
  href,
  newTab = false,
  onClick,
  children,
}: {
  label: string;
  labelFull?: string;
  href?: string;
  /** Open `href` in a new browser tab, the panel staying as it is. */
  newTab?: boolean;
  onClick?: () => void;
  children: ReactNode;
}) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        {href && newTab ? (
          <Button asChild variant="ghost" size="icon-sm" className="shrink-0">
            <a href={href} target="_blank" rel="noopener noreferrer" aria-label={labelFull}>
              {children}
            </a>
          </Button>
        ) : href ? (
          <Button asChild variant="ghost" size="icon-sm" className="shrink-0">
            <SheetLink href={href} aria-label={labelFull}>
              {children}
            </SheetLink>
          </Button>
        ) : (
          <Button variant="ghost" size="icon-sm" className="shrink-0" aria-label={labelFull} onClick={onClick}>
            {children}
          </Button>
        )}
      </TooltipTrigger>
      <TooltipContent>{label}</TooltipContent>
    </Tooltip>
  );
}

/**
 * The PO's « ouvert » mark on the feedback shown (Flux spec § 0.1): the panel opening it marks it opened for the person
 * (`PUT /feed/seen`), once per feedback shown; « Marquer comme non lu » sets it back (and « Marquer comme lu » again),
 * the panel staying open.
 */
function SeenToggle({ id, t }: { id: number; t: Dictionary }) {
  const { mark } = useMarkSeen();
  const [seen, setSeen] = useState(true);
  useEffect(() => {
    void mark([id], true);
  }, [id, mark]);
  const i = t.flux.inbox;
  const label = seen ? i.markUnread : i.markRead;
  return (
    <Button
      variant="ghost"
      size="xs"
      className="shrink-0 text-muted-foreground hover:text-foreground"
      onClick={() => {
        void mark([id], !seen);
        setSeen(!seen);
      }}
    >
      {seen ? <Mail aria-hidden /> : <MailOpen aria-hidden />}
      {label}
    </Button>
  );
}

/**
 * « Plus d'actions » on a feedback: René's analysis of it in the chat (« Analyser », or « Réanalyser » once read), its
 * page in the tool it came from, and the PO's « Sortir de l'analyse » / « Remettre dans l'analyse » (R5). Read from the
 * same query as the panel's body.
 */
function FeedbackActions({ id, t }: { id: number; t: Dictionary }) {
  const ft = t.feedback;
  const query = useQuery({ queryKey: ["feedback", id], queryFn: () => api.feedback(id) });
  const analyse = useAnalyseFeedback(id);
  const status = usePanelPageContext()?.feedbackStatus?.(id)?.status;
  const analysis = useAnalysisSwitch({ feedback: id, status, t });
  const url = query.data?.source.url ?? null;
  if (!query.data) return null;
  return (
    <>
      <DropdownMenu modal={false}>
        <Tooltip>
          <TooltipTrigger asChild>
            <DropdownMenuTrigger asChild>
              <Button variant="ghost" size="icon-sm" className="shrink-0" aria-label={ft.moreActions}>
                <MoreHorizontal aria-hidden />
              </Button>
            </DropdownMenuTrigger>
          </TooltipTrigger>
          <TooltipContent>{ft.moreActions}</TooltipContent>
        </Tooltip>
        <DropdownMenuContent align="end">
          {analyse && (
            <DropdownMenuItem onSelect={analyse}>
              <ReneIcon aria-hidden />
              {query.data.analysed ? ft.reanalyse : ft.analyse}
            </DropdownMenuItem>
          )}
          {url && (
            <DropdownMenuItem asChild>
              <a href={url} target="_blank" rel="noreferrer">
                <ExternalLink aria-hidden />
                {ft.openSource}
              </a>
            </DropdownMenuItem>
          )}
          {(analyse || url) && <DropdownMenuSeparator />}
          {analysis.item}
        </DropdownMenuContent>
      </DropdownMenu>
      {analysis.dialog}
    </>
  );
}

function FeedbackView({ id, focus, locale, t }: { id: number; focus: NeedFocus | null; locale: Locale; t: Dictionary }) {
  const sheet = useFeedbackSheet();
  const page = usePanelPageContext();
  const query = useQuery({ queryKey: ["feedback", id], queryFn: () => api.feedback(id) });
  const live = useFeedbackLive(id, query.data ? { analysed: query.data.analysed, dataAt: query.dataUpdatedAt } : null);
  // On Flux, « Voir dans le backlog » closes the panel, which covers the backlog column, and shows the item there.
  const flux = page?.feedbackBacklog?.(id);
  const backlog = useMemo<FluxBacklog | undefined>(
    () =>
      flux && {
        refs: flux.refs,
        onShow: (workItemId) => {
          sheet?.close();
          flux.onShow(workItemId);
        },
      },
    [flux, sheet],
  );
  if (query.isPending) return <FeedbackSkeleton />;
  if (query.isError) return <ErrorNote error={query.error} byStatus={{ 404: t.feedback.notFound }} />;
  return (
    <FeedbackBody
      feedback={query.data}
      live={live}
      page={page?.feedbackStatus?.(id)}
      backlog={backlog}
      needFocus={focus}
      locale={locale}
      t={t}
    />
  );
}

/**
 * A request's evidence in the panel (TU.9, « Preuves de REQ-1 »): the request as a chip (a click opens it; the
 * evidence may have been opened from a theme, or from Stories), then every piece of evidence, 20 at a time.
 */
function EvidenceView({ requestId }: { requestId: number }) {
  return (
    <div className="flex flex-col gap-4">
      <p className="flex min-w-0">
        <PanelChip type="request" id={requestId} />
      </p>
      <EvidencePanel requestId={requestId} inPanel />
    </div>
  );
}

function ListView({ view, locale, t }: { view: Extract<SheetView, { kind: "list" }>; locale: Locale; t: Dictionary }) {
  return (
    <div className="flex flex-col gap-6">
      {(view.by !== undefined || view.description) && (
        <div className="flex flex-col gap-2">
          {view.by !== undefined && <AiChip by={view.by} className="w-fit" />}
          {view.description && (
            <p className="text-sm text-muted-foreground" lang={view.by !== undefined ? "fr" : undefined}>
              {view.description}
            </p>
          )}
        </div>
      )}
      {view.quotes && view.quotes.length > 0 && <QuoteList quotes={view.quotes} t={t} />}
      <FeedbackList filter={view.filter} locale={locale} t={t} />
    </div>
  );
}

/**
 * « Les plus représentatifs »: a theme's quotes (`GET /themes`: its 3 non-flagged members closest to its centre, each
 * with its key quote), with why these three. The customers' own words (neutral, never violet), each with its chip.
 */
export function QuoteList({ quotes, t }: { quotes: readonly Quote[]; t: Dictionary }) {
  const id = useId(); // the theme's page and its panel can be on screen together
  return (
    <section aria-labelledby={id} aria-describedby={`${id}-hint`} className="flex flex-col gap-2">
      <div className="flex flex-col gap-1">
        <SectionLabel id={id}>{t.themes.quotes}</SectionLabel>
        <p id={`${id}-hint`} className="text-xs text-muted-foreground">
          {t.themes.quotesHint(quotes.length)}
        </p>
      </div>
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
  );
}

/** Every feedback of a filter (a theme's members, cited ids), newest first, each row opening it in the panel. */
export function FeedbackList({
  filter,
  locale,
  t,
  id = "list-all",
}: {
  filter: FeedbackFilter;
  locale: Locale;
  t: Dictionary;
  /** The section's anchor (the theme panel scrolls to it). */
  id?: string;
}) {
  const query = useQuery({ queryKey: ["feedback-list", filter], queryFn: () => api.feedbackList(filter) });
  // 20 at a time (TU.9), as the evidence: `GET /feedback` answers the whole list (a theme holds a few dozen), the
  // pages are cut here. Another filter starts again at the first page.
  const filterKey = JSON.stringify(filter);
  const [paging, setPaging] = useState({ filterKey, offset: 0 });
  const offset = paging.filterKey === filterKey ? paging.offset : 0;
  const section = useRef<HTMLElement>(null);
  const items = query.data ?? [];
  const rows = items.slice(offset, offset + EVIDENCE_PAGE_SIZE);
  const move = (next: number) => {
    setPaging({ filterKey, offset: next });
    section.current?.scrollIntoView({ block: "start" });
  };
  return (
    <section ref={section} id={id} aria-labelledby={`${id}-label`} className="flex scroll-mt-4 flex-col gap-2">
      {query.isSuccess && (
        <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
          <SectionLabel id={`${id}-label`}>{t.themes.allFeedback(items.length)}</SectionLabel>
          {items.length > EVIDENCE_PAGE_SIZE && (
            <Num className="text-xs text-muted-foreground" aria-live="polite">
              {t.objects.evidence.range(offset + 1, offset + rows.length, items.length)}
            </Num>
          )}
        </div>
      )}
      {query.isPending ? (
        <Skeleton className="h-64 w-full rounded-lg" />
      ) : query.isError ? (
        <ErrorNote error={query.error} />
      ) : items.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t.feedback.empty}</p>
      ) : (
        <>
          <ul className="flex flex-col divide-y rounded-lg border">
            {rows.map((item) => (
              <ListRow key={item.id} item={item} locale={locale} t={t} />
            ))}
          </ul>
          <Pager offset={offset} shown={rows.length} total={items.length} onMove={move} t={t} />
        </>
      )}
    </section>
  );
}

function ListRow({ item, locale, t }: { item: FeedbackItem; locale: Locale; t: Dictionary }) {
  return (
    <li>
      <PanelLink
        to={{ kind: "feedback", id: item.id }}
        aria-label={t.feedback.open(item.id)}
        className="flex w-full flex-col gap-1 p-3 transition-colors outline-none hover:bg-muted/40 focus-visible:bg-muted/60 focus-visible:ring-3 focus-visible:ring-ring/50"
      >
        <span className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted-foreground">
          <ObjectKey type="feedback" id={item.id} />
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
      </PanelLink>
    </li>
  );
}
