"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  useSyncExternalStore,
  type Dispatch,
  type ReactNode,
  type RefObject,
  type SetStateAction,
} from "react";
import { usePathname } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import {
  assistantApi,
  useAssistant,
  type Assistant,
  type AssistantEvent,
  type Page,
  type RecordType,
  type Selection,
  type ThreadFocus,
} from "@/lib/assistant";
import type { RunNotice } from "@/lib/activity";
import type { Heard } from "@/lib/heard";
import { GUIDED_KEY, GUIDED_READING_KEY, GUIDED_TOOL } from "@/lib/guided";
import { focusAfterSkill, type SkillChange } from "@/lib/skill-switch";
import { useHistorySync } from "./chat-history";
import { SKILLS_KEY } from "./skill-bar";
import { focusKey } from "./subject-bar";
import { useRunNotices } from "./run-notices";
import {
  DEFAULT_PREFS,
  layout,
  NARROW_MAX,
  openedFrom,
  parsePrefs,
  type ChatMode,
  type Layout,
  type Viewport,
  type WindowPrefs,
} from "./geometry";

/*
 * The assistant's state (T7.5), held by the product layout: it outlives every page change, so a turn keeps
 * streaming while the PO moves around (window open or reduced to its pill, docked or floating), and the thread (its
 * id in localStorage) survives a reload. The window's mode, placement, size and position are the PO's, remembered
 * per browser (a versioned key; the first version's value is migrated once), and so is where the pill was dragged. A
 * floating window opens from the pill, recomputed each time (geometry.ts, `openedFrom`), and shrinks back into it. The
 * feedback sheet has no say in where the window sits: they coexist, the window above the sheet.
 */

const THREAD_KEY = "po-copilot.chat-thread";
const PREFS_KEY = "po-copilot.chat-window.v2";
const LEGACY_PREFS_KEY = "po-copilot.chat-window"; // v1: open | minimised (a strip) | closed
export const CLOSE_MS = 160; // the window shrinking into the pill: globals.css, `.chat-pop-out`

const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const currentViewport = () => ({ width: window.innerWidth, height: window.innerHeight });

type ChatApi = {
  assistant: Assistant;
  prefs: WindowPrefs;
  /** Where the window sits now: launcher, floating window, docked panel or bottom sheet. */
  layout: Layout;
  setMode: (mode: ChatMode) => void;
  /** The floating window is shrinking back into its pill (for `CLOSE_MS`), before the pill shows. */
  closing: boolean;
  /**
   * Changes the PO's window prefs. `transient`: while a drag runs, the screen follows but nothing is stored; the
   * last call (without it) stores the result.
   */
  setPrefs: (patch: Partial<WindowPrefs>, options?: { transient?: boolean }) => void;
  /** On a phone the bottom sheet covers the page: before showing something there, René steps down to its pill. */
  yieldToPage: () => void;
  /** An answer, or a run's end, arrived while the window was not open. */
  unread: boolean;
  /** Runs that ended while the conversation was open (ADR-064): chips the PO may click to ask René, never sent alone. */
  notices: readonly RunNotice[];
  dismissNotice: (id: number) => void;
  /** What the PO did elsewhere, René's « after » lines heard live (rev 2 layer 2, L7.2), newest last. */
  heard: readonly Heard[];
  dismissHeard: (id: number) => void;
  page: Page;
  /** What the PO has open on the page (a feedback, a theme, a request, a story), sent with each message. */
  selection: Selection | null;
  setSelection: Dispatch<SetStateAction<Selection | null>>;
  /** The last final answer, for screen readers: tokens are never announced one by one. */
  announcement: string;
  /**
   * The window registers its draft's setter while mounted (returns the unregister), so `compose` can write in it. The
   * draft stays the window's own state: typing re-renders the window alone, not every user of this context.
   */
  registerDraft: (setter: (text: string) => void) => () => void;
  /**
   * Puts `text` in the composer and opens the window on it (« Demander à René » under a simulation, TU.12): the PO
   * reads, edits and sends it herself; nothing is sent alone.
   */
  compose: (text: string) => void;
  /** The thread lends its send while mounted (returns the unregister), so `ask` can send through it. */
  registerSend: (send: (text: string) => boolean) => () => void;
  /**
   * Sends `text` as the PO's message and opens the window on the answer: what one of her clicks on a page asks of
   * René (Flux's « Recevoir un retour client » sends `/analyser FB-…`, ADR-109). While a turn is still running,
   * the text waits in the composer instead, for her to send.
   */
  ask: (text: string) => void;
  root: RefObject<HTMLDivElement | null>;
  launcher: RefObject<HTMLButtonElement | null>;
  composer: RefObject<HTMLTextAreaElement | null>;
};

const ChatContext = createContext<ChatApi | null>(null);

export function useChat(): ChatApi | null {
  return useContext(ChatContext);
}

// The URL's first segment → the page id the API knows (its `Page`: the ids kept their first names; the assistant's
// prompt names them, so TU.7's new pages map onto the nearest one rather than changing it).
const PAGES: Record<string, Page> = {
  analyse: "insights",
  demandes: "priorisation",
  priorisation: "priorisation",
  stories: "stories",
  flux: "flux",
  reglages: "reglages",
  etat: "etat",
};

export function pageOf(pathname: string): Page {
  return PAGES[pathname.split("/")[1] ?? ""] ?? "accueil";
}

// ── The PO's window prefs, one per browser (localStorage; for the page alone when storage is off) ─────

let prefsCache: WindowPrefs | null = null;
const prefsListeners = new Set<() => void>();

function store(prefs: WindowPrefs): void {
  try {
    window.localStorage.setItem(PREFS_KEY, JSON.stringify(prefs));
  } catch {
    // storage disabled: the prefs last for the page
  }
}

function readPrefs(): WindowPrefs {
  if (prefsCache === null) {
    try {
      const current = window.localStorage.getItem(PREFS_KEY);
      const legacy = current === null ? window.localStorage.getItem(LEGACY_PREFS_KEY) : null;
      prefsCache = parsePrefs(current, legacy);
      if (legacy !== null) {
        // Migrated once: the old « minimised » strip is now the pill.
        store(prefsCache);
        window.localStorage.removeItem(LEGACY_PREFS_KEY);
      }
    } catch {
      prefsCache = DEFAULT_PREFS;
    }
  }
  return prefsCache;
}

function writePrefs(next: WindowPrefs, transient = false): void {
  prefsCache = next;
  if (!transient) store(next);
  prefsListeners.forEach((listener) => listener());
}

function subscribePrefs(listener: () => void) {
  prefsListeners.add(listener);
  return () => prefsListeners.delete(listener);
}

// The viewport as a stable string snapshot ("1440x900"): a new object per read would re-render forever.
function subscribeViewport(listener: () => void) {
  window.addEventListener("resize", listener);
  return () => window.removeEventListener("resize", listener);
}
const viewportKey = () => `${window.innerWidth}x${window.innerHeight}`;

/** The viewport, following resizes (the server assumes 1440 × 900). */
export function useViewport(): Viewport {
  const key = useSyncExternalStore(subscribeViewport, viewportKey, () => "1440x900");
  const [width, height] = key.split("x").map(Number);
  return useMemo(() => ({ width, height }), [width, height]);
}

/** The product top bar's height (layout.tsx, `data-product-header`): the docked panel starts below it. */
const TOP_FALLBACK = 57;
function useTopBarHeight(): number {
  const [height, setHeight] = useState(TOP_FALLBACK);
  useEffect(() => {
    const header = document.querySelector<HTMLElement>("[data-product-header]");
    if (!header) return;
    const observer = new ResizeObserver(() => setHeight(Math.round(header.getBoundingClientRect().height)));
    observer.observe(header);
    return () => observer.disconnect();
  }, []);
  return height;
}

/** `[label](fb:12)` → "label": what a screen reader hears of an answer. */
export function spoken(text: string): string {
  return text.replace(/\[([^\]]*)\]\([^)]*\)/g, "$1");
}

export function ChatProvider({ children }: { children: ReactNode }) {
  // The server renders the launcher; the stored prefs take over once hydrated.
  const prefs = useSyncExternalStore(subscribePrefs, readPrefs, () => DEFAULT_PREFS);
  const viewport = useViewport();
  const top = useTopBarHeight();
  const [unread, setUnread] = useState(false);
  const [selection, setSelection] = useState<Selection | null>(null);
  const [announcement, setAnnouncement] = useState("");
  const draftSetter = useRef<((text: string) => void) | null>(null);
  const sender = useRef<((text: string) => boolean) | null>(null);
  const root = useRef<HTMLDivElement>(null);
  const launcher = useRef<HTMLButtonElement>(null);
  const composer = useRef<HTMLTextAreaElement>(null);
  const page = pageOf(usePathname());

  const where = useMemo(() => layout(prefs, viewport, top), [prefs, viewport, top]);

  // A selection belongs to its page. Adjusted while rendering, not in an effect: no frame shows the old one.
  const [selectionPage, setSelectionPage] = useState(page);
  if (selectionPage !== page) {
    setSelectionPage(page);
    setSelection(null);
  }

  const syncHistory = useHistorySync();
  const queryClient = useQueryClient();
  // The thread the stream belongs to, for the chip to follow a skill change mid-turn (set once the hook below knows it).
  const liveThread = useRef<string | null>(null);
  // A replayed turn's change may come before the focus and the skills are read: both are read first, then the change
  // laid over them (it names the skill after it, so laying it over a focus that already has it changes nothing).
  const followSkill = useCallback(
    async (change: SkillChange) => {
      const id = liveThread.current;
      if (id === null) return;
      try {
        const [skills, focus] = await Promise.all([
          queryClient.fetchQuery({ queryKey: SKILLS_KEY, queryFn: assistantApi.skills, staleTime: Infinity }),
          queryClient.fetchQuery({ queryKey: focusKey(id), queryFn: () => assistantApi.focus(id), staleTime: Infinity }),
        ]);
        const next = focusAfterSkill(focus, change, skills);
        if (next) queryClient.setQueryData<ThreadFocus>(focusKey(id), next);
        else void queryClient.invalidateQueries({ queryKey: focusKey(id) });
      } catch {
        // the API does not answer: the focus read at the turn's end says where the skill is
      }
    },
    [queryClient],
  );
  const onEvent = useCallback(
    (event: AssistantEvent) => {
      syncHistory(event); // the title and the list follow the thread
      // René's code changed the skill (or stayed in a pinned one): the chip and the header follow now, not at the end.
      if (event.type === "skill") void followSkill(event);
      // A guided step reads a feedback: its panel waits on it (`GUIDED_READING_KEY`), then shows what René read and
      // where its needs went once the step answers.
      if (event.type === "status" && event.tool === GUIDED_TOOL && event.feedback_id) {
        queryClient.setQueryData(GUIDED_READING_KEY, event.feedback_id);
      }
      if (event.type === "answer" && event.guided) {
        queryClient.setQueryData(GUIDED_READING_KEY, null);
        for (const queryKey of [["feedback"], ["feed"], ["request"], GUIDED_KEY]) {
          void queryClient.invalidateQueries({ queryKey });
        }
      }
      if (event.type !== "answer") return;
      setAnnouncement(spoken(event.text));
      if (readPrefs().mode !== "open") setUnread(true);
    },
    [syncHistory, queryClient, followSkill],
  );
  const assistant = useAssistant(THREAD_KEY, onEvent, "product");
  useEffect(() => {
    liveThread.current = assistant.threadId;
  }, [assistant.threadId]);
  // A run's end, pushed while a conversation is open: the pill shows the unread dot when the window is reduced.
  const onNotice = useCallback(() => {
    if (readPrefs().mode !== "open") setUnread(true);
  }, []);
  const { notices, dismiss: dismissNotice, heard, dismissHeard } = useRunNotices(assistant.threadId, onNotice);

  // Focus follows the PO's own moves (not a reload): the composer when opened, the pill when reduced.
  const focusNext = useRef<ChatMode | null>(null);
  const [closing, setClosing] = useState(false);
  const closeTimer = useRef<number | null>(null);
  const setMode = useCallback((mode: ChatMode) => {
    if (closeTimer.current !== null) {
      window.clearTimeout(closeTimer.current);
      closeTimer.current = null;
      setClosing(false);
    }
    focusNext.current = mode;
    const current = readPrefs();
    const floating = current.placement === "floating" && window.innerWidth >= NARROW_MAX;
    if (mode === "open") {
      // Floating, the window opens from where the pill is now (measured: its text sets its width).
      const pill = launcher.current?.getBoundingClientRect();
      const fromPill = floating && current.mode === "closed" && pill;
      writePrefs(fromPill ? openedFrom(current, pill, currentViewport()) : { ...current, mode });
      setUnread(false);
    } else if (floating && current.mode === "open" && !reducedMotion()) {
      setClosing(true); // the window shrinks into the pill, then the pill shows
      closeTimer.current = window.setTimeout(() => {
        closeTimer.current = null;
        setClosing(false);
        writePrefs({ ...readPrefs(), mode: "closed" });
      }, CLOSE_MS);
    } else {
      writePrefs({ ...current, mode });
    }
  }, []);
  useEffect(() => () => window.clearTimeout(closeTimer.current ?? undefined), []);
  useEffect(() => {
    const wanted = focusNext.current;
    if (wanted === null || wanted !== prefs.mode) return;
    focusNext.current = null;
    (wanted === "open" ? composer : launcher).current?.focus();
  }, [prefs.mode, where.kind]);

  const setPrefs = useCallback(
    (patch: Partial<WindowPrefs>, options?: { transient?: boolean }) =>
      writePrefs({ ...readPrefs(), ...patch }, options?.transient === true),
    [],
  );
  const registerDraft = useCallback((setter: (text: string) => void) => {
    draftSetter.current = setter;
    return () => {
      if (draftSetter.current === setter) draftSetter.current = null;
    };
  }, []);
  const compose = useCallback(
    (text: string) => {
      draftSetter.current?.(text);
      if (readPrefs().mode === "open") composer.current?.focus();
      else setMode("open"); // the focus follows once the window is open
    },
    [setMode],
  );
  const registerSend = useCallback((send: (text: string) => boolean) => {
    sender.current = send;
    return () => {
      if (sender.current === send) sender.current = null;
    };
  }, []);
  const ask = useCallback(
    (text: string) => {
      const sent = sender.current?.(text) ?? false;
      if (!sent) draftSetter.current?.(text);
      if (readPrefs().mode !== "open") setMode("open");
      else if (!sent) composer.current?.focus();
    },
    [setMode],
  );
  const yieldToPage = useCallback(() => {
    if (where.kind === "bottom-sheet") setMode("closed");
  }, [where.kind, setMode]);

  // ⌘K / Ctrl+K anywhere in the product (the browser's own shortcut is taken over): opens the window and puts the
  // cursor in the composer; from inside the open window, reduces it to its pill.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (!(e.metaKey || e.ctrlKey) || e.altKey || e.shiftKey || e.key.toLowerCase() !== "k") return;
      e.preventDefault();
      const inside = root.current?.contains(document.activeElement) ?? false;
      if (readPrefs().mode === "open" && inside) setMode("closed");
      else if (readPrefs().mode === "open") composer.current?.focus();
      else setMode("open");
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [setMode]);

  const value = useMemo<ChatApi>(
    () => ({
      assistant,
      prefs,
      layout: where,
      setMode,
      closing,
      setPrefs,
      yieldToPage,
      unread,
      notices,
      dismissNotice,
      heard,
      dismissHeard,
      page,
      selection,
      setSelection,
      announcement,
      registerDraft,
      compose,
      registerSend,
      ask,
      root,
      launcher,
      composer,
    }),
    [
      assistant,
      prefs,
      where,
      setMode,
      closing,
      setPrefs,
      yieldToPage,
      unread,
      notices,
      dismissNotice,
      heard,
      dismissHeard,
      page,
      selection,
      announcement,
      registerDraft,
      compose,
      registerSend,
      ask,
    ],
  );
  return <ChatContext.Provider value={value}>{children}</ChatContext.Provider>;
}

/**
 * The page's room for the docked panel: the content beside it moves right by the panel's width, so nothing is
 * covered. Outside the docked layout it adds nothing.
 */
export function ChatDockSpace({ children }: { children: ReactNode }) {
  const where = useChat()?.layout;
  const width = where?.kind === "docked" ? where.width : 0;
  return (
    <div style={{ paddingLeft: width }} className="chat-dock-space flex min-w-0 flex-1 flex-col">
      {children}
    </div>
  );
}

/**
 * Tells the assistant what the PO opened last on this page (a feedback, a theme or a request in the sheet, a story
 * in the editor). It stays the context once the sheet is closed, until another one is opened, the page changes or
 * the PO dismisses it in the window. Outside the product layout it does nothing.
 */
export function useChatSelection(type: RecordType, id: number | null): void {
  const setSelection = useChat()?.setSelection;
  useEffect(() => {
    if (setSelection && id !== null) setSelection({ type, id });
  }, [setSelection, type, id]);
}
