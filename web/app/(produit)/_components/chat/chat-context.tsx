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
import { useAssistant, type Assistant, type AssistantEvent, type Page, type Ref, type RefType } from "@/lib/assistant";

/*
 * The chat panel's state (T7.5), held by the product layout: it outlives every page change, so a turn keeps
 * streaming while the PO moves around, and the thread (its id in localStorage) survives a reload. The panel is docked:
 * it pushes the page when at least 1120 px remain beside its 400 px (a viewport of 1520 px), and overlays the
 * page otherwise.
 */

export const CHAT_WIDTH = 400;
// The width the screens need beside the panel: the ranking table and the header fit in 1120 px, not less.
const PAGE_MIN_WIDTH = 1120;
const DOCK_QUERY = `(min-width: ${CHAT_WIDTH + PAGE_MIN_WIDTH}px)`;
const THREAD_KEY = "po-copilot.chat-thread";

type ChatApi = {
  assistant: Assistant;
  open: boolean;
  setOpen: (open: boolean) => void;
  /** Pushes the page rather than covering it. */
  docked: boolean;
  /** An answer arrived while the panel was closed. */
  unread: boolean;
  page: Page;
  /** What the PO has open on the page (a feedback, a theme, a request, a story), sent with each message. */
  selection: Ref | null;
  setSelection: Dispatch<SetStateAction<Ref | null>>;
  /** The last final answer, for screen readers: tokens are never announced one by one. */
  announcement: string;
  launcher: RefObject<HTMLButtonElement | null>;
  composer: RefObject<HTMLTextAreaElement | null>;
};

const ChatContext = createContext<ChatApi | null>(null);

export function useChat(): ChatApi | null {
  return useContext(ChatContext);
}

const PAGES: Record<string, Page> = {
  insights: "insights",
  priorisation: "priorisation",
  stories: "stories",
  reglages: "reglages",
  etat: "etat",
};

export function pageOf(pathname: string): Page {
  return PAGES[pathname.split("/")[1] ?? ""] ?? "accueil";
}

function subscribeMedia(onChange: () => void) {
  const query = window.matchMedia(DOCK_QUERY);
  query.addEventListener("change", onChange);
  return () => query.removeEventListener("change", onChange);
}

function useDockable(): boolean {
  return useSyncExternalStore(
    subscribeMedia,
    () => window.matchMedia(DOCK_QUERY).matches,
    () => false,
  );
}

/** `[label](fb:12)` → "label": what a screen reader hears of an answer. */
function spoken(text: string): string {
  return text.replace(/\[([^\]]*)\]\([^)]*\)/g, "$1");
}

export function ChatProvider({ children }: { children: ReactNode }) {
  const [open, setOpenState] = useState(false); // closed on every load: the PO opens it
  const [unread, setUnread] = useState(false);
  const [selection, setSelection] = useState<Ref | null>(null);
  const [announcement, setAnnouncement] = useState("");
  const openRef = useRef(open);
  const launcher = useRef<HTMLButtonElement>(null);
  const composer = useRef<HTMLTextAreaElement>(null);
  const page = pageOf(usePathname());
  const dockable = useDockable();
  const docked = open && dockable;

  // A selection belongs to its page. Adjusted while rendering, not in an effect: no frame shows the old one.
  const [selectionPage, setSelectionPage] = useState(page);
  if (selectionPage !== page) {
    setSelectionPage(page);
    setSelection(null);
  }

  const onEvent = useCallback((event: AssistantEvent) => {
    if (event.type !== "answer") return;
    setAnnouncement(spoken(event.text));
    if (!openRef.current) setUnread(true);
  }, []);
  const assistant = useAssistant(THREAD_KEY, onEvent);

  const setOpen = useCallback((next: boolean) => {
    openRef.current = next;
    setOpenState(next);
    if (next) setUnread(false);
  }, []);

  // The page and the feedback sheet leave room for the docked panel (globals: `--chat-offset`).
  useEffect(() => {
    document.documentElement.style.setProperty("--chat-offset", docked ? `${CHAT_WIDTH}px` : "0px");
    return () => {
      document.documentElement.style.removeProperty("--chat-offset");
    };
  }, [docked]);

  // ⌘K / Ctrl+K anywhere in the product: the browser's own shortcut (search bar) is taken over.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (!(e.metaKey || e.ctrlKey) || e.altKey || e.shiftKey || e.key.toLowerCase() !== "k") return;
      e.preventDefault();
      setOpen(!openRef.current);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [setOpen]);

  // Focus follows the panel: into the composer when it opens, back to the launcher when it closes.
  const wasOpen = useRef(false);
  useEffect(() => {
    if (open) composer.current?.focus();
    else if (wasOpen.current) launcher.current?.focus();
    wasOpen.current = open;
  }, [open]);

  const value = useMemo<ChatApi>(
    () => ({
      assistant,
      open,
      setOpen,
      docked,
      unread,
      page,
      selection,
      setSelection,
      announcement,
      launcher,
      composer,
    }),
    [assistant, open, setOpen, docked, unread, page, selection, announcement],
  );
  return <ChatContext.Provider value={value}>{children}</ChatContext.Provider>;
}

/**
 * Tells the assistant what the PO opened last on this page (a feedback or a theme in the sheet, « Pourquoi ? » of a
 * request, a story in the editor). It stays the context once the sheet is closed, until another one is opened, the
 * page changes or the PO dismisses it in the panel. Outside the product layout it does nothing.
 */
export function useChatSelection(type: RefType, id: number | null): void {
  const setSelection = useChat()?.setSelection;
  useEffect(() => {
    if (setSelection && id !== null) setSelection({ type, id });
  }, [setSelection, type, id]);
}
