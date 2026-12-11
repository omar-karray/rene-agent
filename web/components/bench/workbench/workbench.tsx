"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ListChecks, Plus } from "lucide-react";
import { useEffect, useRef, useState, type CSSProperties, type KeyboardEvent as ReactKeyboardEvent, type RefObject } from "react";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetTitle } from "@/components/ui/sheet";
import { Skeleton } from "@/components/ui/skeleton";
import { Pane } from "@/components/workspace/pane";
import { SplitDivider } from "@/components/workspace/split-divider";
import { READ_ONLY_TITLE } from "@/lib/account";
import { activeSessions, listIsStale, ofSession, sessionToFollow } from "@/lib/bench-activity";
import { chatColumns, panesShown, roomOf, SPLIT, unfoldQuestions, WORK } from "@/lib/bench-layout";
import { closeChat, focusAfterClose, freeSlot, openChat, openSlots, type ChatIds } from "@/lib/bench-chats";
import { followAfterPick, followTarget, runningNow } from "@/lib/bench-follow";
import { orderedCells, syntaxOf, toggled, withoutSlot } from "@/lib/bench-selection";
import {
  chatView,
  conversationTurns,
  escClosesPanel,
  listStep,
  SLOTS,
  stepQuestion,
  workQuestions,
  type KeyTarget,
  type Pick,
  type Slot,
} from "@/lib/bench-workbench";
import { oneChatEach } from "@/lib/bench-sessions";
import { useMediaQuery } from "@/lib/layout-store";
import { cn } from "@/lib/utils";
import { useCanAct } from "@/app/console/_components/can-act";
import { QueryError } from "@/app/console/_components/status";
import { useBenchActivity } from "../activity";
import { benchApi, type Session, type SessionDetail, type Turn } from "../api";
import { ActionHint } from "../action-hint";
import { CopyButton } from "../copy-button";
import { BENCH } from "../dictionary";
import { ChatPane } from "./chat-pane";
import { AddChatRail } from "./add-chat-rail";
import { ChatSessionModal } from "./chat-session";
import { NewSessionDialog } from "./new-session-dialog";
import { BenchQuestionCard, type PaneSession } from "./question-card";
import { QuestionPanel } from "./question-panel";
import { NO_SELECTION, SelectionBar, type BenchSelection, type SelectionPane } from "./selection-bar";
import { SessionsCard, type ChatRun } from "./sessions-card";
import { SessionsSheet } from "./sessions-sheet";
import { PANE_LABELS, useBenchLayout } from "./workspace";

const W = BENCH.workbench;
const C = BENCH.workbench.chats;

/*
 * The question workbench (TC.15, ADR-067, ADR-120; the owner's rounds of 2026-12-11), the bench's own, on one set.
 *
 * On top, the Sessions card (`sessions-card.tsx`): « Edit sessions » (every session of the set, `sessions-sheet.tsx`),
 * « New session » (`new-session-dialog.tsx`), and one row per open chat with its session's run controls (Follow,
 * options, « Launch all », « Relaunch » of its ticked questions, « Stop »).
 *
 * Below, the set's questions on the left, the chats in the middle, the selected question's panel on the right; the
 * splits resizable and kept per browser (`lib/bench-layout.ts`). Round 9: up to four chats, A to D (`lib/bench-chats.ts`),
 * each showing one session of the set (a session is one model), side by side as columns in their letters' order, each
 * with its colour (the same four as Results'). « + Chat », a rail at the row's end, opens a session in the first free
 * letter (the console's modal, `chat-session.tsx`); × closes a chat, the others keeping their letters and colours. What
 * the width cannot hold (`chatColumns`: 300 px a column) keeps the focused chat and its neighbours as columns, the
 * others as rails, a click on one bringing it to the front. A question is a compact row (its id, layer, text on one
 * line, a chip per open chat, ▶; `question-card.tsx`). A click on a row, or ↑/↓, selects it: its panel
 * (`question-panel.tsx`: notes, what code expects, each open chat's answer, evaluation and relaunch) slides in and
 * pushes the workbench aside; below 1280 px the questions give way to their rail while it is open (`panesShown`), and
 * below 1024 px it is a sheet. × or Esc closes it. The chats follow the selected question: alone, each shows its
 * thread; in conversation, each scrolls to its turn there. The API runs the turns and keeps every answer.
 *
 * Follow (round 9): each chat follows its own session's run (`lib/bench-follow.ts`); the first open chat that follows a
 * run moves the selection to the question running; a pick by hand of another question turns it off in the chats that
 * run. What runs now (TC.34 part 4): a dot on its row of the Sessions card; the list is read again when a session of the
 * set runs that it does not hold (a launch from the terminal) or one stops; a session that starts is followed in chat A
 * while the PO has not picked one there by hand. A recorded conversation (TC.31) is its own session: its chat shows the
 * real answers, never asked again. Scores and comparisons live in Results.
 */

const POLL_MS = 1000;
/** The split workspace; below, the panes stack. Keep in step with the `lg:` classes. */
const WIDE_QUERY = "(min-width: 1024px)";
/** Wide enough for the questions, the chats and the question's panel side by side; below, the panel is a sheet. */
const PANEL_QUERY = "(min-width: 1280px)";
const RAIL = "2.75rem";
const RAIL_PX = 44;
const MIN_QUESTIONS_PX = 320;
const MIN_CHATS_PX = 352;
/** Before the chats' row is measured (the server's render): wide enough for two columns. */
const CHATS_PX_GUESS = 720;
const MIN_PANEL_PX = 320;

/** Each question's latest answer and state in a session: its turns are read again when it moves. */
function answersVersion(detail: SessionDetail | undefined): string {
  return (detail?.questions ?? []).map((q) => `${q.latest?.answer_id}:${q.latest?.status}:${q.pending}`).join(";");
}

/** A chat's session read: its detail polled while it runs, its turns read again whenever an answer moves. */
function usePaneSession(id: number | null) {
  const detail = useQuery({
    queryKey: ["bench", "session", id],
    queryFn: () => benchApi.session(id as number),
    enabled: id !== null,
    refetchInterval: (q) => {
      const progress = q.state.data?.progress;
      return progress && progress.queued + progress.running > 0 ? POLL_MS : false;
    },
  });
  const version = answersVersion(detail.data);
  const turns = useQuery({
    queryKey: ["bench", "turns", id, version],
    queryFn: () => benchApi.turns(id as number),
    enabled: id !== null && detail.data !== undefined,
    placeholderData: (previous) => (previous?.session.id === id ? previous : undefined),
  });
  return { detail, turns, version };
}

/** An element's width, read again whenever it changes (the chats' row: how many columns it holds). */
function useWidth(ref: RefObject<HTMLElement | null>, guess: number): number {
  const [width, setWidth] = useState(guess);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const observer = new ResizeObserver(([entry]) => setWidth(Math.round(entry.contentRect.width)));
    observer.observe(el);
    return () => observer.disconnect();
  }, [ref]);
  return width;
}

/** A pane's size, drawn on its CSS variable while a divider moves (no render). */
function drawShare(box: HTMLElement | null, variable: string, share: number) {
  box?.style.setProperty(variable, `calc((100% - 1px) * ${share})`);
}

const ALL_ON: Record<Slot, boolean> = { a: true, b: true, c: true, d: true };

/** A key event read for the pure key rules (`lib/bench-workbench.ts`): typed in a field? an overlay open above? */
function keyTarget(e: { key: string; defaultPrevented: boolean; target: EventTarget | null }): KeyTarget {
  const el = e.target instanceof HTMLElement ? e.target : null;
  const editable = el !== null && (el.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(el.tagName));
  const overlayOpen = document.querySelector('[role="dialog"][data-state="open"], [role="menu"], [role="listbox"]') !== null;
  return { key: e.key, defaultPrevented: e.defaultPrevented, editable, overlayOpen };
}

export function Workbench({
  setId,
  setName,
  fresh,
  writes = 0,
  conversationOnly = false,
  open = null,
}: {
  setId: string;
  /** The set's name, as its card shows it. */
  setName: string;
  /** Written just now (generated, imported): « New session » opens for chat A when the set has none. */
  fresh: boolean;
  /** The set's questions that write: asked only on the opt-in (TC.32). */
  writes?: number;
  /** A recorded conversation's set: its new sessions replay it in conversation mode. */
  conversationOnly?: boolean;
  /** A session to show in chat A (from Results, a link `?session=`, a conversation just taken), its question picked. */
  open?: { session: number; question: string | null } | null;
}) {
  const queryClient = useQueryClient();
  const canAct = useCanAct();
  // A chat's session: undefined, not picked by hand (A follows the set's latest); null, the chat is closed.
  const [picked, setPicked] = useState<Record<Slot, number | null | undefined>>(() => ({ a: open?.session, b: null, c: null, d: null }));
  const [pick, setPick] = useState<Pick | null>(open?.question ? { id: open.question, tick: 1 } : null);
  const [follow, setFollow] = useState<Record<Slot, boolean>>(ALL_ON);
  const selected = pick?.id ?? null;
  const { layout, setSplit, setPanel, toggle } = useBenchLayout();
  const wide = useMediaQuery(WIDE_QUERY, true);
  const panelInline = useMediaQuery(PANEL_QUERY, true);
  // The selected question's side panel: open on a selection, closed by × or Esc (the chats keep the selection).
  const [panelOpen, setPanelOpen] = useState(open?.question != null);

  const sessions = useQuery({ queryKey: ["bench", "sessions", { set_id: setId }], queryFn: () => benchApi.sessions({ set_id: setId }) });
  const listed = (id: number | null | undefined): id is number => typeof id === "number" && sessions.data?.some((s) => s.id === id) === true;
  // Followed by itself (a session that started, the PO not having picked one in chat A): never « by hand ».
  const [followed, setFollowed] = useState<number | null>(null);
  // One session, one chat (owner, 2026-12-11): a session shown twice stays in its first letter only.
  const ids: ChatIds = oneChatEach({
    a: listed(picked.a) ? picked.a : picked.a === null ? null : listed(followed) ? followed : (sessions.data?.[0]?.id ?? null),
    b: listed(picked.b) ? picked.b : null,
    c: listed(picked.c) ? picked.c : null,
    d: listed(picked.d) ? picked.d : null,
  });
  const choose = (slot: Slot, id: number | null | undefined) => setPicked((all) => ({ ...all, [slot]: id }));
  // The open chats in their letters' order; the focused one stays a column whatever the width.
  const chatsOpen = openSlots(ids);
  const free = freeSlot(ids);
  const [focusPick, setFocus] = useState<Slot | null>(null);
  const focus = focusPick !== null && chatsOpen.includes(focusPick) ? focusPick : (chatsOpen[0] ?? null);
  /** `id` shown in `into` (or the first free chat): a session already open is brought to the front instead. */
  const openIn = (id: number, into?: Slot) => {
    const opened = openChat(ids, id, into);
    if ("refused" in opened) {
      if (opened.slot !== null) setFocus(opened.slot);
      return;
    }
    choose(opened.slot, id);
    setFocus(opened.slot);
  };
  const close = (slot: Slot) => {
    setFocus(focusAfterClose(chatsOpen, focus, slot));
    choose(slot, closeChat(ids, slot)[slot]);
  };
  // « + Chat » or a header's session: the console's modal, for that chat.
  const [sessionFor, setSessionFor] = useState<Slot | null>(null);

  // Four reads, one per letter (hooks never vary in number); a closed chat's is idle.
  const paneA = usePaneSession(ids.a);
  const paneB = usePaneSession(ids.b);
  const paneC = usePaneSession(ids.c);
  const paneD = usePaneSession(ids.d);
  const panes = { a: paneA, b: paneB, c: paneC, d: paneD };
  const details: Partial<Record<Slot, SessionDetail>> = {};
  const turns: Partial<Record<Slot, Turn[]>> = {};
  for (const slot of SLOTS) {
    const d = panes[slot].detail.data;
    if (ids[slot] !== null && d?.session.id === ids[slot]) details[slot] = d;
    const t = panes[slot].turns.data;
    if (ids[slot] !== null && t?.session.id === ids[slot]) turns[slot] = t.turns;
  }
  const session = (slot: Slot): Session | null => details[slot]?.session ?? null;

  // What runs now, every session (TC.34 part 4): the list follows it, and so does chat A while the PO has not picked.
  const activity = useBenchActivity();
  const benchNow = activity.data ?? [];
  const activeKey = activeSessions(benchNow, setId).join(",");
  const seen = useRef<number[] | null>(null);
  useEffect(() => {
    if (activity.data === undefined || sessions.data === undefined) return;
    const now = activeKey ? activeKey.split(",").map(Number) : [];
    const before = seen.current;
    seen.current = now;
    if (listIsStale(before, now, sessions.data.map((s) => s.id))) {
      void queryClient.invalidateQueries({ queryKey: ["bench", "sessions", { set_id: setId }] });
    }
    const started = picked.a === undefined ? sessionToFollow(before, now, ids.a) : null;
    if (started !== null) setFollowed(started);
  }, [activity.data, activeKey, sessions.data, picked.a, ids.a, setId, queryClient]);

  // Given work from elsewhere (a terminal, another tab) while it read idle: read it again, and it polls from there.
  const progress = (slot: Slot) => details[slot]?.progress ?? { queued: 0, running: 0 };
  const busyIn = (slot: Slot) => progress(slot).queued + progress(slot).running > 0;
  const elsewhere = SLOTS.filter((s) => ids[s] !== null && activeKey.split(",").includes(String(ids[s])) && details[s] && !busyIn(s)).join(",");
  useEffect(() => {
    for (const slot of elsewhere ? elsewhere.split(",") : []) {
      void queryClient.invalidateQueries({ queryKey: ["bench", "session", ids[slot as Slot]] });
    }
  }, [elsewhere, ids.a, ids.b, ids.c, ids.d, queryClient]); // eslint-disable-line react-hooks/exhaustive-deps -- ids by chat, read here

  const questions = workQuestions(details, turns);
  const questionIds = questions.map((q) => q.id);
  // What each chat runs now: a followed run moves the selection (list, panel, chats) to the question running.
  const running = runningNow(questions, SLOTS.filter((s) => busyIn(s)));
  const runTarget = followTarget(selected, chatsOpen, follow, running);
  // Moved while rendering (React's « adjust state on a change »), once per new target: no effect, no extra paint.
  const [movedTo, setMovedTo] = useState<string | null>(null);
  if (runTarget !== movedTo) {
    setMovedTo(runTarget);
    if (runTarget !== null) setPick((last) => ({ id: runTarget, tick: (last?.tick ?? 0) + 1 }));
  }
  const current = selected ?? questions[0]?.id ?? null;
  const select = (id: string) => {
    setPick((last) => ({ id, tick: (last?.tick ?? 0) + 1 }));
    setPanelOpen(true);
    // A pick by hand while a chat runs another question: that chat stops following (round 9, the owner's Follow).
    setFollow((on) => followAfterPick(on, running, id));
  };
  const panelQuestion = panelOpen && selected !== null ? (questions.find((q) => q.id === selected) ?? null) : null;
  // Round 9: below three panes' room (1280 px) the question's panel still docks beside the chats, and the questions
  // give way to their rail while it is open (`panesShown`); stacked, it is a sheet.
  const room = roomOf(wide, panelInline);
  const shownPanes = panesShown(room, layout.questionsFolded, panelQuestion !== null);
  const questionsFolded = shownPanes.questionsFolded;
  const foldQuestions = () => {
    if (questionsFolded && unfoldQuestions(room, panelQuestion !== null).closePanel) setPanelOpen(false);
    if (!shownPanes.questionsMadeRoom) fold("questions");
  };
  // Esc closes the panel, unless a field or an overlay (dialog, sheet, menu) takes it first.
  useEffect(() => {
    if (!panelOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (escClosesPanel(keyTarget(e))) setPanelOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [panelOpen]);
  // ↑/↓ in the list move the selection; the row takes the focus, the panel and the chats follow.
  const stepKeys = (e: ReactKeyboardEvent<HTMLElement>) => {
    const step = listStep(keyTarget(e));
    if (step === null) return;
    const next = stepQuestion(questionIds, current, step);
    if (next === null) return;
    e.preventDefault();
    select(next);
    document.getElementById(`bench-q-row-${next}`)?.focus();
  };
  // The questions folded to their rail (by hand, or giving way to the panel): ↑/↓ anywhere step the selection, the
  // panel and the chats following it (the list's own keys work only while it shows).
  const stepAnywhere = useRef<(e: KeyboardEvent) => void>(() => {});
  useEffect(() => {
    stepAnywhere.current = (e) => {
      const step = listStep(keyTarget(e));
      if (step === null || keyTarget(e).overlayOpen) return;
      const next = stepQuestion(questionIds, current, step);
      if (next === null) return;
      e.preventDefault();
      select(next);
    };
  });
  const railed = questionsFolded;
  useEffect(() => {
    if (!railed) return;
    const onKey = (e: KeyboardEvent) => stepAnywhere.current(e);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [railed]);
  const inUse = SLOTS.filter((s) => session(s) !== null);
  const busy = SLOTS.some(busyIn);
  const toGo = SLOTS.reduce((n, s) => n + progress(s).running + progress(s).queued, 0);

  // ▶ on a question, or one chat's ask in its unfolded row: each chat's session asks it.
  const ask = useMutation({
    mutationFn: async ({ question, slots }: { question: string; slots: Slot[] }) => {
      for (const slot of slots) {
        const id = ids[slot];
        if (id !== null) await benchApi.ask(id, question);
      }
    },
    onSettled: () => {
      for (const slot of SLOTS) if (ids[slot] !== null) void queryClient.invalidateQueries({ queryKey: ["bench", "session", ids[slot]] });
      void queryClient.invalidateQueries({ queryKey: ["bench", "sessions"] });
    },
  });

  // « New session »: the dialog, opened by itself for chat A on a set just written that has none.
  const [newFor, setNewFor] = useState<Slot | null>(null);
  const [editingSessions, setEditingSessions] = useState(false);
  const autoOpened = useRef<string | null>(null);
  const noSession = sessions.data?.length === 0;
  useEffect(() => {
    if (!fresh || !canAct || !noSession || autoOpened.current === setId) return;
    autoOpened.current = setId;
    setNewFor("a");
  }, [fresh, canAct, noSession, setId]);

  // The relaunch selection (TC.34 part 2): the chips ticked and the field's words, per set of chats open.
  const pairKey = SLOTS.map((s) => ids[s]).join(":");
  const [held, setHeld] = useState<{ key: string; value: BenchSelection }>({ key: "", value: NO_SELECTION });
  const selection = held.key === pairKey ? held.value : NO_SELECTION;
  const setSelection = (value: BenchSelection) => setHeld({ key: pairKey, value });
  const tick = (question: string, slot: Slot) => {
    const cells = toggled(selection.cells, { question, slot });
    setSelection({ cells, text: syntaxOf(orderedCells(cells, questionIds), inUse) });
  };
  const cells = orderedCells(selection.cells, questionIds);
  const selectionPanes: SelectionPane[] = inUse.map((slot) => ({ slot, sessionId: ids[slot] as number }));

  const runs: ChatRun[] = inUse.map((slot) => {
    const s = session(slot) as Session;
    const thread = details[slot]?.conversation ?? null;
    return {
      slot,
      session: s,
      progress: progress(slot),
      live: ofSession(benchNow, s.id),
      answered: questions.filter((q) => q.chats[slot].latest?.status === "done").length,
      turns: thread === null ? null : conversationTurns(turns[slot], thread),
      cells: cells.filter((c) => c.slot === slot),
    };
  });

  // The workspace: the questions' divider and fold, the chats' columns (wide screens).
  const frame = useRef<HTMLDivElement>(null);
  const shell = useRef<HTMLDivElement>(null);
  const chatsRow = useRef<HTMLDivElement>(null);
  const chatsWidth = useWidth(chatsRow, CHATS_PX_GUESS);
  // Side by side where the workspace splits (lg); stacked below it, every chat whole.
  const columns = wide ? chatColumns(chatsOpen, focus, chatsWidth, free !== null) : { wide: chatsOpen, rails: [] as Slot[] };
  // A drag draws its size straight on the pane's CSS variable, once per frame (`SplitDivider` `live`): the chats do
  // not re-render as the pointer moves; the size is stored on release.
  const questionsBox = useRef<HTMLDivElement>(null);
  const panelBox = useRef<HTMLDivElement>(null);
  const [workPreview, setWorkPreview] = useState<number | null>(null);
  const panelWidth = `calc((100% - 1px) * ${workPreview === null ? layout.panel : 1 - workPreview})`;
  const [splitPreview, setSplitPreview] = useState<number | null>(null);
  // Sizes animate only once the PO folds: the stored layout lands on first paint without a slide.
  const [animated, setAnimated] = useState(false);
  const fold = (pane: "questions") => {
    setAnimated(true);
    toggle(pane);
  };
  const split = splitPreview ?? layout.split;
  const questionsWidth = questionsFolded ? RAIL : `calc((100% - 1px) * ${split})`;
  const slide = (previewing: boolean) => animated && !previewing && "transition-[width] duration-200 ease-out motion-reduce:transition-none";

  const paneSessions: Record<Slot, PaneSession | null> = { a: null, b: null, c: null, d: null };
  for (const slot of SLOTS) {
    const s = session(slot);
    if (s) {
      paneSessions[slot] = {
        id: s.id,
        name: s.name,
        model: `${s.provider} · ${s.model}`,
        recorded: s.recorded,
        conversation: details[slot]?.conversation ?? null,
        mode: s.mode,
      };
    }
  }

  const chat = (slot: Slot) => {
    const s = session(slot);
    const d = details[slot];
    if (!s) return <Skeleton className="m-3 h-24" />;
    const view = chatView({
      slot,
      mode: s.mode,
      conversation: d?.conversation ?? null,
      conversationTurns: conversationTurns(turns[slot], d?.conversation ?? null),
      recorded: s.recorded,
      questions,
      pick,
      current,
      following: follow[slot] && busyIn(slot),
      words: W.view,
    });
    return (
      <ChatPane
        slot={slot}
        session={s}
        recordedThread={d?.recording?.thread_id ?? null}
        view={view}
        answers={turns[slot]?.length ?? 0}
        railed={columns.rails.includes(slot)}
        onFocus={() => setFocus(slot)}
        onChange={() => setSessionFor(slot)}
        onClose={() => close(slot)}
      />
    );
  };

  return (
    <section className="space-y-3" aria-label={W.label}>
      <SessionsCard
        count={sessions.data?.length ?? null}
        runs={runs}
        questions={questions.length}
        writes={writes}
        follow={follow}
        onFollow={(slot, on) => setFollow((all) => ({ ...all, [slot]: on }))}
        onNew={() => setNewFor(free ?? focus ?? "a")}
        onEdit={() => setEditingSessions(true)}
        onSession={(slot, id) => choose(slot, id)}
        onRelaunched={(slot) => setSelection({ cells: withoutSlot(selection.cells, slot), text: "" })}
        emptyHint={noSession ? W.sessionsCard.noneYet : W.sessionsCard.noneShown}
      />
      {ask.error && <p className="text-xs text-bad">{ask.error.message}</p>}
      {sessions.error && <QueryError error={sessions.error} />}
      {SLOTS.map((slot) => {
        const error = panes[slot].detail.error;
        return error && <QueryError key={slot} error={error} />;
      })}

      {noSession ? (
        <div className="rounded-xl border border-dashed px-4 py-6 text-center text-sm text-muted-foreground">
          <p>{W.empty}</p>
          <ActionHint hint={W.sessionsCard.newHint} why={canAct ? null : READ_ONLY_TITLE} wrap className="mt-3">
            <Button size="sm" variant="outline" disabled={!canAct} onClick={() => setNewFor("a")}>
              <Plus aria-hidden /> {W.sessionsCard.newSession}
            </Button>
          </ActionHint>
        </div>
      ) : (
        <div ref={shell} className="flex overflow-hidden rounded-xl border bg-background lg:h-[calc(100dvh-15rem)] lg:min-h-[30rem]">
          <div id="bench-work" ref={frame} className="flex min-w-0 flex-1 flex-col lg:min-h-0 lg:flex-row">
            <div
              ref={questionsBox}
              style={{ "--questions-w": questionsWidth } as CSSProperties}
              className={cn("min-w-0 lg:min-h-0 lg:w-(--questions-w)", !questionsFolded && "lg:min-w-[20rem]", slide(splitPreview !== null))}
            >
              <Pane
                id="bench-questions"
                label={W.questions.title}
                title={W.questions.title}
                icon={ListChecks}
                side="left"
                count={questions.length ? questions.length : null}
                countLabel={questions.length ? BENCH.common.questions(questions.length) : null}
                railNote={busy ? W.questions.toGo(toGo) : null}
                actions={
                  questions.length > 0 && <CopyButton text={questions.map((q) => `${q.id} ${q.text}`).join("\n")} label={W.questions.copy} />
                }
                toolbar={
                  selectionPanes.length > 0 && (
                    <SelectionBar
                      panes={selectionPanes}
                      questionIds={questionIds}
                      version={SLOTS.map((slot) => panes[slot].version).join("|")}
                      selection={selection}
                      onSelection={setSelection}
                    />
                  )
                }
                collapsible={wide}
                collapsed={questionsFolded}
                onToggle={foldQuestions}
                labels={PANE_LABELS}
              >
                <ol className="space-y-1 p-2" aria-label={W.questions.title} onKeyDown={stepKeys}>
                  {inUse.length === 0
                    ? sessions.data && ids.a === null
                      ? <p className="p-2 text-xs text-muted-foreground">{W.questions.pickSession}</p>
                      : Array.from({ length: 4 }, (_, i) => <Skeleton key={i} className="h-9" />)
                    : questions.map((q) => (
                        <BenchQuestionCard
                          key={`${pairKey}-${q.id}`}
                          question={q}
                          sessions={paneSessions}
                          selected={q.id === current}
                          onSelect={() => select(q.id)}
                          ticked={Object.fromEntries(SLOTS.map((slot) => [slot, selection.cells.has(`${q.id}:${slot}`)])) as Record<Slot, boolean>}
                          onTick={(slot) => tick(q.id, slot)}
                          onAsk={(slots) => {
                            select(q.id);
                            ask.mutate({ question: q.id, slots });
                          }}
                        />
                      ))}
                </ol>
              </Pane>
            </div>
            <SplitDivider
              orientation="vertical"
              frame={frame}
              controls="bench-questions"
              split={split}
              limits={SPLIT}
              minFirstPx={MIN_QUESTIONS_PX}
              minSecondPx={MIN_CHATS_PX}
              onPreview={setSplitPreview}
              live={(share) => drawShare(questionsBox.current, "--questions-w", share)}
              onCommit={setSplit}
              disabled={questionsFolded}
              label={W.dividers.width}
              hint={W.dividers.widthHint}
              className="hidden lg:block"
            />
            <div
              ref={chatsRow}
              role="group"
              aria-label={C.label}
              className={cn("flex min-w-0 flex-col max-lg:border-t lg:min-h-0 lg:flex-1 lg:flex-row", !questionsFolded && "lg:min-w-[22rem]")}
            >
              {chatsOpen.length === 0 && (
                <div className="flex flex-1 flex-col items-center justify-center gap-1 p-6 text-center text-xs text-muted-foreground">
                  <p className="text-sm text-foreground">{C.none}</p>
                  <p>{C.noneHint}</p>
                  {free !== null && sessions.data && <AddChatRail slot={free} canAct={canAct} first onAdd={() => setSessionFor(free)} />}
                </div>
              )}
              {chatsOpen.map((slot, i) => (
                <div
                  key={slot}
                  data-chat={slot}
                  className={cn(
                    "min-h-0 min-w-0 max-lg:h-[70dvh]",
                    i > 0 && "max-lg:border-t lg:border-l",
                    columns.rails.includes(slot) ? "lg:w-11 lg:shrink-0" : "lg:flex-1",
                  )}
                >
                  {chat(slot)}
                </div>
              ))}
              {free !== null && chatsOpen.length > 0 && sessions.data && (
                <AddChatRail slot={free} canAct={canAct} first={false} onAdd={() => setSessionFor(free)} />
              )}
            </div>
          </div>
          {shownPanes.panel === "docked" && panelQuestion && (
            <>
              <SplitDivider
                orientation="vertical"
                frame={shell}
                controls="bench-work"
                split={workPreview ?? 1 - layout.panel}
                limits={WORK}
                minFirstPx={(questionsFolded ? RAIL_PX : MIN_QUESTIONS_PX) + MIN_CHATS_PX}
                minSecondPx={MIN_PANEL_PX}
                onPreview={setWorkPreview}
                live={(work) => drawShare(panelBox.current, "--panel-w", 1 - work)}
                onCommit={(work) => setPanel(1 - work)}
                disabled={false}
                label={W.panel.width}
                hint={W.panel.widthHint}
              />
              <div
                ref={panelBox}
                id="bench-question-panel"
                style={{ "--panel-w": panelWidth } as CSSProperties}
                className="w-(--panel-w) min-w-[20rem] shrink-0 duration-200 animate-in fade-in-0 slide-in-from-right-10 motion-reduce:animate-none"
              >
                <QuestionPanel
                  question={panelQuestion}
                  sessions={paneSessions}
                  onAsk={(slots) => ask.mutate({ question: panelQuestion.id, slots })}
                  onClose={() => setPanelOpen(false)}
                />
              </div>
            </>
          )}
        </div>
      )}
      {shownPanes.panel === "sheet" && (
        <Sheet open={panelQuestion !== null} onOpenChange={(o) => !o && setPanelOpen(false)}>
          <SheetContent side="right" showCloseButton={false} aria-describedby={undefined} className="w-full gap-0 p-0 sm:max-w-xl">
            <SheetTitle className="sr-only">{panelQuestion ? W.panel.label(panelQuestion.id) : W.panel.answers}</SheetTitle>
            {panelQuestion && (
              <QuestionPanel
                question={panelQuestion}
                sessions={paneSessions}
                onAsk={(slots) => ask.mutate({ question: panelQuestion.id, slots })}
                onClose={() => setPanelOpen(false)}
              />
            )}
          </SheetContent>
        </Sheet>
      )}
      {newFor !== null && (
        <NewSessionDialog
          open
          onOpenChange={(o) => !o && setNewFor(null)}
          setId={setId}
          conversationOnly={conversationOnly}
          chat={newFor}
          inChats={ids}
          onMade={(made, into) => {
            choose(into, made.id);
            setFocus(into);
          }}
        />
      )}
      {sessionFor !== null && sessions.data && (
        <ChatSessionModal
          slot={sessionFor}
          sessions={sessions.data}
          ids={ids}
          canAct={canAct}
          onOpen={(id) => openIn(id, sessionFor)}
          onNew={() => {
            setNewFor(sessionFor);
            setSessionFor(null);
          }}
          onClose={() => setSessionFor(null)}
        />
      )}
      {sessions.data && (
        <SessionsSheet
          open={editingSessions}
          onOpenChange={setEditingSessions}
          setName={setName}
          sessions={sessions.data}
          activity={benchNow}
          inChat={ids}
          onOpen={(id) => {
            openIn(id);
            setEditingSessions(false);
          }}
          onRemoved={(id) => {
            for (const slot of SLOTS) if (ids[slot] === id) choose(slot, slot === "a" ? undefined : null);
          }}
        />
      )}
    </section>
  );
}
