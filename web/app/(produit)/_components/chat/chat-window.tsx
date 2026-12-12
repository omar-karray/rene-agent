"use client";

import {
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  useSyncExternalStore,
  type CSSProperties,
  type KeyboardEvent,
  type PointerEvent,
} from "react";
import { GripVertical, Maximize2, MessageSquarePlus, Minimize2, Minus, PanelLeft, PictureInPicture2 } from "lucide-react";
import { ReneMark, useReneHover } from "@/components/kit/rene-mark";
import { useLocale } from "@/components/locale";
import { Button } from "@/components/ui/button";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES } from "@/lib/i18n/locale";
import { cn } from "@/lib/utils";
import { useFeedbackSheet } from "../feedback-sheet";
import { useChat, useViewport } from "./chat-context";
import { ChatHistory, ChatTitle, HistoryButton, useThreadTitle } from "./chat-history";
import { ChatThread } from "./chat-thread";
import {
  clampDock,
  clampPos,
  DOCK_MIN,
  PILL_FALLBACK,
  pillPos,
  resizeRect,
  type Edges,
  type Layout,
  type Point,
  type Rect,
  type Size,
} from "./geometry";

const noSubscribe = () => () => {};
const isMac = () => /Mac|iPhone|iPad/.test(navigator.platform);
const KEY_STEP = 24; // px per arrow key on a move or resize handle; ×4 with Shift
const viewport = () => ({ width: window.innerWidth, height: window.innerHeight });

/** Arrow keys as a (dx, dy) step, or null for any other key. */
function arrowStep(e: KeyboardEvent<HTMLElement>): [number, number] | null {
  const step = e.shiftKey ? KEY_STEP * 4 : KEY_STEP;
  const delta: Record<string, [number, number]> = {
    ArrowRight: [step, 0],
    ArrowLeft: [-step, 0],
    ArrowDown: [0, step],
    ArrowUp: [0, -step],
  };
  return delta[e.key] ?? null;
}

/** Follows a pointer from `e` until it is released: `onMove(dx, dy)` on each move, `onEnd` once. */
function track(e: PointerEvent<HTMLElement>, onMove: (dx: number, dy: number) => void, onEnd: () => void) {
  const x = e.clientX;
  const y = e.clientY;
  const move = (ev: globalThis.PointerEvent) => onMove(ev.clientX - x, ev.clientY - y);
  const end = () => {
    window.removeEventListener("pointermove", move);
    window.removeEventListener("pointerup", end);
    window.removeEventListener("pointercancel", end);
    onEnd();
  };
  window.addEventListener("pointermove", move);
  window.addEventListener("pointerup", end);
  window.addEventListener("pointercancel", end);
}

/** The floating window's resize handles: four edges, four corners (the bottom-right one also takes the keyboard). */
const HANDLES: { edges: Edges; className: string }[] = [
  { edges: { n: true }, className: "inset-x-3 top-0 h-1.5 cursor-ns-resize" },
  { edges: { s: true }, className: "inset-x-3 bottom-0 h-1.5 cursor-ns-resize" },
  { edges: { w: true }, className: "inset-y-3 left-0 w-1.5 cursor-ew-resize" },
  { edges: { e: true }, className: "inset-y-3 right-0 w-1.5 cursor-ew-resize" },
  { edges: { n: true, w: true }, className: "top-0 left-0 size-3 cursor-nwse-resize" },
  { edges: { n: true, e: true }, className: "top-0 right-0 size-3 cursor-nesw-resize" },
  { edges: { s: true, w: true }, className: "bottom-0 left-0 size-3 cursor-nesw-resize" },
];

/**
 * René as a window, in two states: the launcher pill (bottom left until the PO drags it elsewhere) and the open
 * window, which the PO keeps docked on the left (a full-height panel that pushes the page right, resizable from its
 * right edge) or floating (moved by its header anywhere on screen, resized from its edges and corners, « agrandir »
 * for a large size); a bottom sheet on a phone. Floating, the window grows out of the pill, placed from where the pill
 * is (geometry.ts, `openFrom`), and shrinks back into it. Every move has a keyboard path (the pill, the move handle
 * and the resize corner take the arrow keys). The thread stays mounted in every state, so a turn keeps streaming and
 * the scroll and draft stay. Esc stops a running answer first, then reduces the window to its pill.
 */
export function ChatWindow() {
  const chat = useChat();
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const [draft, setDraft] = useState("");
  const [history, setHistory] = useState(false); // the conversations list, over the thread
  const [dragging, setDragging] = useState(false);
  const [pillSize, setPillSize] = useState<Size>(PILL_FALLBACK); // measured by the pill, kept while the window shows
  const sheetOpen = useFeedbackSheet()?.shown ?? false;
  const view = useViewport();
  // A page may write in the composer (« Demander à René », `compose`): the draft stays this window's.
  const registerDraft = chat?.registerDraft;
  useEffect(() => registerDraft?.(setDraft), [registerDraft]);
  if (!chat) return null;
  const { layout: where, assistant, prefs, setMode, setPrefs, root, closing, page, selection, setSelection } = chat;
  const shown = where.kind !== "launcher";

  /** The pill's centre, in the window: where the window grows from when it opens and shrinks to when it closes. */
  function pillOrigin(rect: Rect): string {
    const pill = pillPos(prefs.pill, pillSize, view, sheetOpen);
    return `${pill.x + pillSize.width / 2 - rect.x}px ${pill.y + pillSize.height / 2 - rect.y}px`;
  }

  function onKeyDown(e: KeyboardEvent<HTMLElement>) {
    if (e.key !== "Escape") return;
    e.preventDefault();
    if (assistant.running) void assistant.stop();
    else setMode("closed");
  }

  /** The floating window's position, stored for the size it has now (normal or large). */
  const placeAt = (rect: Rect, transient: boolean) =>
    setPrefs(prefs.expanded ? { largePos: { x: rect.x, y: rect.y } } : { pos: { x: rect.x, y: rect.y } }, { transient });

  function startMove(e: PointerEvent<HTMLElement>) {
    if (where.kind !== "window" || e.button !== 0) return;
    e.preventDefault();
    const start: Rect = where;
    setDragging(true);
    track(
      e,
      (dx, dy) => placeAt({ ...start, ...clampPos({ x: start.x + dx, y: start.y + dy }, start, viewport()) }, true),
      () => {
        setPrefs({});
        setDragging(false);
      },
    );
  }

  function startResize(e: PointerEvent<HTMLElement>, edges: Edges) {
    if (where.kind !== "window" || e.button !== 0) return;
    e.preventDefault();
    const start: Rect = where;
    setDragging(true);
    // A resized large window becomes a normal one at that size and place.
    track(
      e,
      (dx, dy) => {
        const r = resizeRect(start, edges, dx, dy, viewport());
        setPrefs({ expanded: false, size: { width: r.width, height: r.height }, pos: { x: r.x, y: r.y } }, { transient: true });
      },
      () => {
        setPrefs({});
        setDragging(false);
      },
    );
  }

  function startDockResize(e: PointerEvent<HTMLElement>) {
    if (where.kind !== "docked" || e.button !== 0) return;
    e.preventDefault();
    const start = where.width;
    setDragging(true);
    track(
      e,
      (dx) => setPrefs({ dockWidth: clampDock(start + dx, window.innerWidth) }, { transient: true }),
      () => {
        setPrefs({});
        setDragging(false);
      },
    );
  }

  function moveByKey(e: KeyboardEvent<HTMLElement>) {
    const step = arrowStep(e);
    if (where.kind !== "window" || !step) return;
    e.preventDefault();
    placeAt({ ...where, ...clampPos({ x: where.x + step[0], y: where.y + step[1] }, where, viewport()) }, false);
  }

  function resizeByKey(e: KeyboardEvent<HTMLElement>) {
    const step = arrowStep(e);
    if (where.kind !== "window" || !step) return;
    e.preventDefault();
    const r = resizeRect(where, { e: true, s: true }, step[0], step[1], viewport());
    setPrefs({ expanded: false, size: { width: r.width, height: r.height }, pos: { x: r.x, y: r.y } });
  }

  function dockByKey(e: KeyboardEvent<HTMLElement>) {
    if (where.kind !== "docked") return;
    const step = arrowStep(e);
    const next =
      e.key === "Home" ? DOCK_MIN : e.key === "End" ? Infinity : step && step[0] !== 0 ? where.width + step[0] : null;
    if (next === null) return;
    e.preventDefault();
    setPrefs({ dockWidth: clampDock(next, window.innerWidth) });
  }

  return (
    <div ref={root} className="contents">
      {where.kind === "launcher" && <Launcher t={t} size={pillSize} onSize={setPillSize} />}
      <section
        id="chat-window"
        aria-label={t.chat.title}
        hidden={!shown}
        onKeyDown={onKeyDown}
        style={{ ...placement(where), ...(where.kind === "window" ? { transformOrigin: pillOrigin(where) } : {}) }}
        className={cn(
          "fixed z-[60] flex-col overflow-hidden bg-background",
          shown ? "flex" : "hidden",
          where.kind === "bottom-sheet" && "inset-x-0 bottom-0 h-[85dvh] rounded-t-2xl border border-ai/25 dark:border-ai/30 shadow-[0_-12px_40px_-12px_rgb(0_0_0/0.25)]",
          where.kind === "window" && (closing ? "chat-pop-out pointer-events-none" : "chat-pop-in"),
          where.kind === "window" &&
            "rounded-2xl border border-ai/25 dark:border-ai/30 shadow-[0_12px_40px_-12px_rgb(0_0_0/0.25),0_2px_6px_rgb(0_0_0/0.06)] dark:shadow-[0_16px_48px_-12px_rgb(0_0_0/0.8),0_2px_6px_rgb(0_0_0/0.4)]",
          where.kind === "docked" && "bottom-0 left-0 border-r border-ai/25 dark:border-ai/30 shadow-[4px_0_16px_-12px_rgb(0_0_0/0.2)]",
          dragging
            ? "select-none"
            : "transition-[width,height,left,top] duration-200 ease-out motion-reduce:transition-none",
        )}
      >
        <Header
          t={t}
          where={where}
          large={prefs.expanded}
          history={history}
          onHistory={() => setHistory(!history)}
          onNew={() => {
            setDraft("");
            setHistory(false);
          }}
          onMove={startMove}
          onMoveKey={moveByKey}
        />
        {/* The thread stays mounted under the history list: its scroll and a running turn are kept. */}
        <div className="relative flex min-h-0 flex-1 flex-col">
          <ChatThread
            assistant={assistant}
            context={{ page, selection }}
            draft={draft}
            setDraft={setDraft}
            onClearSelection={() => setSelection(null)}
            announcement={chat.announcement}
            composerRef={chat.composer}
            frameKey={where.kind}
            notices={chat.notices}
            onDismissNotice={chat.dismissNotice}
            heard={chat.heard}
            onDismissHeard={chat.dismissHeard}
            registerSend={chat.registerSend}
          />
          {history && (
            <ChatHistory
              assistant={assistant}
              onClose={() => {
                setHistory(false);
                chat.composer.current?.focus();
              }}
              onOpened={() => chat.composer.current?.focus()}
              onCleared={() => setDraft("")}
            />
          )}
        </div>
        {where.kind === "window" && (
          <>
            {HANDLES.map((h) => (
              <div
                key={h.className}
                aria-hidden
                onPointerDown={(e) => startResize(e, h.edges)}
                className={cn("absolute", h.className)}
              />
            ))}
            <div
              role="button"
              tabIndex={0}
              aria-label={t.chat.resize}
              title={t.chat.resize}
              onPointerDown={(e) => startResize(e, { s: true, e: true })}
              onKeyDown={resizeByKey}
              className="group absolute right-0 bottom-0 size-4 cursor-nwse-resize rounded-br-2xl outline-none focus-visible:ring-2 focus-visible:ring-ai/60"
            >
              <span className="absolute right-1 bottom-1 size-1.5 rounded-full bg-border opacity-0 transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100" />
            </div>
          </>
        )}
        {where.kind === "docked" && (
          <div
            role="separator"
            tabIndex={0}
            aria-orientation="vertical"
            aria-label={t.chat.dockResize}
            title={t.chat.dockResize}
            aria-valuenow={where.width}
            aria-valuemin={DOCK_MIN}
            aria-valuemax={where.max}
            onPointerDown={startDockResize}
            onKeyDown={dockByKey}
            className="absolute inset-y-0 right-0 w-1.5 cursor-ew-resize outline-none transition-colors hover:bg-foreground/10 focus-visible:bg-ai/40"
          />
        )}
      </section>
    </div>
  );
}

/** The window's place on screen, as inline style (the classes give the rest). */
function placement(where: Layout): CSSProperties | undefined {
  if (where.kind === "window") return { left: where.x, top: where.y, width: where.width, height: where.height };
  if (where.kind === "docked") return { top: where.top, width: where.width };
  return undefined;
}

function Header({
  t,
  where,
  large,
  history,
  onHistory,
  onNew,
  onMove,
  onMoveKey,
}: {
  t: Dictionary;
  where: Layout;
  large: boolean;
  history: boolean;
  onHistory: () => void;
  onNew: () => void;
  onMove: (e: PointerEvent<HTMLElement>) => void;
  onMoveKey: (e: KeyboardEvent<HTMLElement>) => void;
}) {
  const chat = useChat();
  if (!chat) return null;
  const { assistant, setMode, setPrefs, composer } = chat;
  const running = assistant.running;
  const empty = assistant.chat.entries.length === 0;
  const floating = where.kind === "window";
  const docked = where.kind === "docked";
  return (
    <header
      // Floating, the header is the window's grip: a drag anywhere on it but its buttons moves the window.
      onPointerDown={(e) => floating && !(e.target as HTMLElement).closest("button") && onMove(e)}
      className={cn("flex items-center gap-2 border-b py-2 pr-2", floating ? "cursor-grab pl-1.5 active:cursor-grabbing" : "pl-4")}
    >
      {floating && (
        <button
          type="button"
          aria-label={t.chat.move}
          title={t.chat.move}
          onPointerDown={onMove}
          onKeyDown={onMoveKey}
          className="flex h-7 w-5 cursor-grab items-center justify-center rounded text-muted-foreground/70 outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ai/60 active:cursor-grabbing"
        >
          <GripVertical className="size-4" aria-hidden />
        </button>
      )}
      <ChatTitle threadId={assistant.threadId} t={t} />
      <div className="ml-auto flex shrink-0 items-center">
        <HistoryButton open={history} onToggle={onHistory} t={t} />
        <Button
          variant="ghost"
          size="icon-sm"
          disabled={running || empty}
          onClick={() => {
            assistant.reset();
            onNew();
            composer.current?.focus();
          }}
          aria-label={t.chat.newConversation}
          title={running ? t.chat.newConversationBusy : t.chat.newConversation}
        >
          <MessageSquarePlus aria-hidden />
        </Button>
        {(floating || docked) && (
          <Button
            variant="ghost"
            size="icon-sm"
            onClick={() => setPrefs({ placement: docked ? "floating" : "docked" })}
            aria-label={docked ? t.chat.float : t.chat.dock}
            title={docked ? t.chat.float : t.chat.dock}
          >
            {docked ? <PictureInPicture2 aria-hidden /> : <PanelLeft aria-hidden />}
          </Button>
        )}
        {floating && (
          <Button
            variant="ghost"
            size="icon-sm"
            onClick={() => setPrefs({ expanded: !large })}
            aria-pressed={large}
            aria-label={large ? t.chat.restore : t.chat.expand}
            title={large ? t.chat.restore : t.chat.expand}
          >
            {large ? <Minimize2 aria-hidden /> : <Maximize2 aria-hidden />}
          </Button>
        )}
        <Button
          variant="ghost"
          size="icon-sm"
          onClick={() => setMode("closed")}
          aria-label={t.chat.minimise}
          title={t.chat.minimise}
        >
          <Minus aria-hidden />
        </Button>
      </div>
    </header>
  );
}

function useShortcut(): string | null {
  // Read in the browser only: the server does not know the PO's keyboard.
  return useSyncExternalStore(noSubscribe, () => (isMac() ? "⌘K" : "Ctrl K"), () => null);
}

const DRAG_THRESHOLD = 4; // px a pointer travels before a press on the pill becomes a drag (a click opens it)

/**
 * The reduced state: one pill, bottom left until the PO drags it anywhere on screen (by the pill itself, or with the
 * arrow keys once focused; kept on screen and left of an open feedback sheet). Idle, it says « Demander à René » with
 * its shortcut, or « René · <title> » once a conversation is going (the title cut to the pill's width, whole on hover),
 * so the PO sees which conversation the pill reopens; while a turn streams, « Réponse en cours… » with a pulsing violet dot; with an answer unread,
 * « Nouvelle réponse » and a dot. A press that moves less than `DRAG_THRESHOLD` is a click: it opens the window.
 * René's four plays the wave while a turn streams, and the hover wave while a mouse is over the pill (the owner's
 * picks, 2026-12-12: `waiting-small-wave`, `extra-hover-wave`).
 */
function Launcher({ t, size, onSize }: { t: Dictionary; size: Size; onSize: (size: Size) => void }) {
  const chat = useChat();
  const keys = useShortcut();
  const sheetOpen = useFeedbackSheet()?.shown ?? false;
  const view = useViewport();
  const dragged = useRef(false);
  const [dragging, setDragging] = useState(false);
  const pointer = useReneHover(); // a mouse over the pill: René's four plays the hover wave
  const launcher = chat?.launcher;
  const title = useThreadTitle(chat?.assistant.threadId ?? null);
  useLayoutEffect(() => {
    const el = launcher?.current;
    if (!el) return;
    const observer = new ResizeObserver(() => onSize({ width: el.offsetWidth, height: el.offsetHeight }));
    observer.observe(el);
    return () => observer.disconnect();
  }, [launcher, onSize]);
  if (!chat || !launcher) return null;
  const { assistant, unread, setMode, setPrefs, prefs } = chat;
  const running = assistant.running;
  const state = running ? t.chat.streaming : unread ? t.chat.unread : null;
  const label = running ? t.chat.launcherStreaming : unread ? t.chat.launcherUnread : t.chat.launcher;
  // Never placed yet: the classes put it bottom left (as the server rendered it); placed, it is kept in view.
  const at = prefs.pill ? pillPos(prefs.pill, size, view, sheetOpen) : null;
  const moveTo = (to: Point, transient: boolean) =>
    setPrefs({ pill: pillPos(to, size, view, sheetOpen) }, { transient });

  function startDrag(e: PointerEvent<HTMLButtonElement>) {
    if (e.button !== 0) return;
    const from = e.currentTarget.getBoundingClientRect();
    dragged.current = false;
    track(
      e,
      (dx, dy) => {
        if (!dragged.current && Math.hypot(dx, dy) < DRAG_THRESHOLD) return;
        dragged.current = true;
        setDragging(true);
        moveTo({ x: from.x + dx, y: from.y + dy }, true);
      },
      () => {
        if (dragged.current) setPrefs({});
        setDragging(false);
      },
    );
  }

  function moveByKey(e: KeyboardEvent<HTMLButtonElement>) {
    const step = arrowStep(e);
    if (!step) return;
    e.preventDefault();
    const from = e.currentTarget.getBoundingClientRect();
    moveTo({ x: from.x + step[0], y: from.y + step[1] }, false);
  }

  return (
    <button
      ref={launcher}
      type="button"
      onPointerDown={startDrag}
      onClick={() => {
        if (dragged.current) dragged.current = false; // the end of a drag, not a click
        else setMode("open");
      }}
      onKeyDown={moveByKey}
      {...pointer.bind}
      aria-expanded={false}
      aria-controls="chat-window"
      aria-label={[t.chat.open, title, state].filter(Boolean).join(" · ")}
      aria-describedby="chat-pill-hint"
      title={[title && t.chat.titled(title), keys && t.chat.shortcut(keys)].filter(Boolean).join("\n") || undefined}
      style={at ? { left: at.x, top: at.y } : undefined}
      className={cn(
        "fixed z-[60] inline-flex h-10 touch-none items-center gap-2 rounded-full border border-ai/25 bg-background bg-linear-to-r from-ai/[0.08] via-ai/[0.03] to-transparent hover:border-ai/40 hover:from-ai/[0.12] dark:border-ai/30 dark:from-ai/[0.14] dark:via-ai/[0.05] pr-3 pl-3.5 text-sm font-medium select-none",
        !at && "bottom-4 left-4",
        "shadow-[0_6px_20px_-8px_rgb(0_0_0/0.25)] outline-none hover:shadow-[0_10px_24px_-8px_rgb(0_0_0/0.3)] dark:shadow-[0_8px_24px_-8px_rgb(0_0_0/0.8)]",
        "focus-visible:ring-3 focus-visible:ring-ai/40",
        dragging
          ? "cursor-grabbing shadow-[0_14px_32px_-10px_rgb(0_0_0/0.35)]"
          : "transition-[box-shadow,transform] hover:-translate-y-px motion-reduce:transition-none motion-reduce:hover:translate-y-0",
      )}
    >
      {/* the four plays the wave while a reply streams, the hover wave under a mouse; each rests on its cycle's end */}
      <ReneMark size={16} motion={running ? "working" : "rest"} hover={pointer.hover} />
      {!state && title ? (
        <span aria-live="off" className="flex min-w-0 items-center gap-1.5">
          <span className="shrink-0 font-semibold">{t.chat.title}</span>
          <span aria-hidden className="shrink-0 text-muted-foreground">
            ·
          </span>
          <span lang="fr" className="max-w-52 truncate font-normal text-foreground/80">
            {title}
          </span>
        </span>
      ) : (
        <span aria-live="off">{label}</span>
      )}
      {state ? (
        <span aria-hidden className="size-2 rounded-full bg-ai" />
      ) : (
        keys && <kbd className="hidden rounded border bg-muted px-1.5 py-0.5 font-mono text-[10px] text-muted-foreground sm:inline">{keys}</kbd>
      )}
      <span id="chat-pill-hint" className="sr-only">
        {t.chat.pillMove}
      </span>
    </button>
  );
}
