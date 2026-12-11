"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronsDownUp, ChevronsUpDown, ListChecks, Plus } from "lucide-react";
import { useEffect, useRef, useState, type CSSProperties, type KeyboardEvent as ReactKeyboardEvent, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetTitle } from "@/components/ui/sheet";
import { Skeleton } from "@/components/ui/skeleton";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { Pane } from "@/components/workspace/pane";
import { SplitDivider } from "@/components/workspace/split-divider";
import { actionTitle } from "@/lib/account";
import { activeSessions, listIsStale, ofSession, sessionToFollow } from "@/lib/bench-activity";
import { SPLIT, STACK, WORK } from "@/lib/bench-layout";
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
import { CopyButton } from "../copy-button";
import { BENCH } from "../dictionary";
import { ChatPane } from "./chat-pane";
import { ChatSwitch } from "./chat-switch";
import { NewSessionDialog } from "./new-session-dialog";
import { BenchQuestionCard, type PaneSession } from "./question-card";
import { QuestionPanel } from "./question-panel";
import { NO_SELECTION, SelectionBar, type BenchSelection, type SelectionPane } from "./selection-bar";
import { SessionsCard, type ChatRun } from "./sessions-card";
import { SessionsSheet } from "./sessions-sheet";
import { PANE_LABELS, useBenchLayout } from "./workspace";

const W = BENCH.workbench;

/*
 * The question workbench (TC.15, ADR-067, ADR-120; the owner's round 1 of 2026-12-11), the bench's own, on one set.
 *
 * On top, the Sessions card (`sessions-card.tsx`): « Sessions for: <set> », « Edit sessions » (every session of the
 * set, `sessions-sheet.tsx`), « New session » (`new-session-dialog.tsx`), and one row per chat in use with its
 * session's run controls (follow, options, « Launch all », « Relaunch » of its ticked questions, « Stop »).
 *
 * Below, the set's questions on the left and the chat on the right, the split resizable (`lib/bench-layout.ts`, kept
 * per browser). Two chats, A and B, each show one session of the set (a session is one model, fixed when it was made);
 * the switch above the chat (`chat-switch.tsx`) shows one at a time, adds chat B, or shows both, A above B, the two
 * then sharing the height by a second divider and each folding to a strip. A question is a compact row (its id, layer,
 * text on one line, a chip per chat in use, ▶; `question-card.tsx`), its chevron showing the whole text. A click on a
 * row, or ↑/↓ in the list, selects it (owner, round 3 of 2026-12-11): its side panel (`question-panel.tsx`: notes,
 * what code expects, each chat's answer, evaluation and relaunch) slides in on the right and pushes the workbench
 * aside, its width kept per browser by a third divider; below `PANEL_QUERY` it opens as an overlay sheet instead. × or
 * Esc closes it. The chats follow the selected question: alone, each shows its thread; in conversation, each scrolls
 * to its turn there. The API runs the turns (a closed tab loses nothing) and keeps every answer.
 *
 * What runs now (TC.34 part 4): a dot on its row of the Sessions card (and on its set), nowhere else; the list is read
 * again when a session of the set runs that it does not hold (a launch from the terminal) or one stops; a session that
 * starts is followed in chat A while the PO has not picked one there by hand. A recorded conversation (TC.31) is its own
 * session: its chat shows the real answers, never asked again. Scores and comparisons live in Results.
 */

const POLL_MS = 1000;
/** The split workspace; below, the panes stack. Keep in step with the `lg:` classes. */
const WIDE_QUERY = "(min-width: 1024px)";
/** Wide enough for the questions, the chats and the question's panel side by side; below, the panel is a sheet. */
const PANEL_QUERY = "(min-width: 1280px)";
const RAIL = "2.75rem";
const MIN_QUESTIONS_PX = 320;
const MIN_CHATS_PX = 352;
const MIN_CHAT_PX = 120;
const MIN_PANEL_PX = 320;

/** Which rows show their whole text: none until the PO unfolds one (a row's detail lives in the side panel). */
function useUnfolded(setId: string, ids: string[]) {
  const [state, setState] = useState<{ set: string; open: ReadonlySet<string> } | null>(null);
  const open: ReadonlySet<string> = state !== null && state.set === setId ? state.open : new Set();
  const keep = (next: ReadonlySet<string>) => setState({ set: setId, open: next });
  return {
    isOpen: (id: string) => open.has(id),
    toggle: (id: string) => {
      const next = new Set(open);
      if (!next.delete(id)) next.add(id);
      keep(next);
    },
    anyOpen: open.size > 0,
    foldAll: () => keep(new Set()),
    unfoldAll: () => keep(new Set(ids)),
  };
}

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

/** An icon button of a pane's header, its words in a tooltip. */
function PaneAction({ label, onClick, disabled, children }: { label: string; onClick: () => void; disabled?: boolean; children: ReactNode }) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <Button variant="ghost" size="icon-sm" aria-label={label} disabled={disabled} onClick={onClick} className="text-muted-foreground hover:text-foreground">
          {children}
        </Button>
      </TooltipTrigger>
      <TooltipContent side="bottom">{label}</TooltipContent>
    </Tooltip>
  );
}

const none = (): Record<Slot, number | null | undefined> => ({ a: undefined, b: undefined });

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
  // A chat's session: undefined, not picked by hand (A follows the set's latest); null, none on purpose.
  const [picked, setPicked] = useState<Record<Slot, number | null | undefined>>(() => ({ ...none(), a: open?.session }));
  const [pick, setPick] = useState<Pick | null>(open?.question ? { id: open.question, tick: 1 } : null);
  const [follow, setFollow] = useState<Record<Slot, boolean>>({ a: true, b: true });
  const [shown, setShown] = useState<Slot>("a");
  const selected = pick?.id ?? null;
  const { layout, setSplit, setStack, setPanel, toggle, toggleBothChats } = useBenchLayout();
  // The selected question's side panel: open on a selection, closed by × or Esc (the chats keep the selection).
  const [panelOpen, setPanelOpen] = useState(open?.question != null);

  const sessions = useQuery({ queryKey: ["bench", "sessions", { set_id: setId }], queryFn: () => benchApi.sessions({ set_id: setId }) });
  const listed = (id: number | null | undefined): id is number => typeof id === "number" && sessions.data?.some((s) => s.id === id) === true;
  // Followed by itself (a session that started, the PO not having picked one in chat A): never « by hand ».
  const [followed, setFollowed] = useState<number | null>(null);
  // One session, one chat (owner, 2026-12-11): the same session in both stays in A, and B shows none.
  const ids: Record<Slot, number | null> = oneChatEach({
    a: listed(picked.a) ? picked.a : picked.a === null ? null : listed(followed) ? followed : (sessions.data?.[0]?.id ?? null),
    b: listed(picked.b) ? picked.b : null,
  });
  const choose = (slot: Slot, id: number | null | undefined) => setPicked((all) => ({ ...all, [slot]: id }));
  // Both chats only once B shows a session; else the one picked above the chat.
  const both = layout.both && ids.b !== null;
  const visible: Slot[] = both ? ["a", "b"] : [shown];
  const reveal = (slot: Slot) => {
    if (!both) setShown(slot);
  };

  const paneA = usePaneSession(ids.a);
  const paneB = usePaneSession(ids.b);
  const panes = { a: paneA, b: paneB };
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
  }, [elsewhere, ids.a, ids.b, queryClient]); // eslint-disable-line react-hooks/exhaustive-deps -- ids by chat, read here

  const questions = workQuestions(details, turns);
  const questionIds = questions.map((q) => q.id);
  const current = selected ?? questions[0]?.id ?? null;
  const unfolded = useUnfolded(setId, questionIds);
  const select = (id: string) => {
    setPick((last) => ({ id, tick: (last?.tick ?? 0) + 1 }));
    setPanelOpen(true);
  };
  const panelQuestion = panelOpen && selected !== null ? (questions.find((q) => q.id === selected) ?? null) : null;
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

  // The relaunch selection (TC.34 part 2): the chips ticked and the field's words, per pair of sessions in use.
  const pairKey = `${ids.a}:${ids.b}`;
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

  // The workspace: the questions' divider, and with both chats the chats' divider and folds (wide screens).
  const wide = useMediaQuery(WIDE_QUERY, true);
  const frame = useRef<HTMLDivElement>(null);
  const shell = useRef<HTMLDivElement>(null);
  const chatsFrame = useRef<HTMLDivElement>(null);
  const panelInline = useMediaQuery(PANEL_QUERY, true);
  const [workPreview, setWorkPreview] = useState<number | null>(null);
  const panelWidth = `calc((100% - 1px) * ${workPreview === null ? layout.panel : 1 - workPreview})`;
  const [splitPreview, setSplitPreview] = useState<number | null>(null);
  const [stackPreview, setStackPreview] = useState<number | null>(null);
  // Sizes animate only once the PO folds: the stored layout lands on first paint without a slide.
  const [animated, setAnimated] = useState(false);
  const fold = (pane: "questions" | Slot) => {
    setAnimated(true);
    toggle(pane);
  };
  const questionsFolded = wide && layout.questionsFolded;
  const chatFolded = wide && both ? layout.chatFolded : null;
  const split = splitPreview ?? layout.split;
  const stack = stackPreview ?? layout.stack;
  const questionsWidth = questionsFolded ? RAIL : `calc((100% - 1px) * ${split})`;
  const chatAHeight = !both
    ? "100%"
    : chatFolded === "a"
      ? RAIL
      : chatFolded === "b"
        ? `calc(100% - ${RAIL} - 1px)`
        : `calc((100% - 1px) * ${stack})`;
  const slide = (property: "width" | "height", previewing: boolean) =>
    animated &&
    !previewing &&
    (property === "width" ? "transition-[width]" : "transition-[height]") + " duration-200 ease-out motion-reduce:transition-none";

  const paneSessions: Record<Slot, PaneSession | null> = { a: null, b: null };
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
    const view = s
      ? chatView({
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
        })
      : { threadId: null, kept: null, caption: null, version: "", empty: "", jump: null };
    return (
      <ChatPane
        key={slot}
        slot={slot}
        sessions={sessions.data}
        session={s}
        recordedThread={d?.recording?.thread_id ?? null}
        other={ids[slot === "a" ? "b" : "a"]}
        onPick={(id) => choose(slot, id)}
        onNew={() => setNewFor(slot)}
        canAct={canAct}
        view={view}
        answers={turns[slot]?.length ?? 0}
        folding={{ collapsible: wide && both, collapsed: chatFolded === slot, onToggle: () => fold(slot) }}
      />
    );
  };

  return (
    <section className="space-y-3" aria-label={W.label}>
      <SessionsCard
        setName={setName}
        count={sessions.data?.length ?? null}
        runs={runs}
        questions={questions.length}
        writes={writes}
        follow={follow}
        onFollow={(slot, on) => setFollow((all) => ({ ...all, [slot]: on }))}
        onNew={() => setNewFor(both ? "b" : shown)}
        onEdit={() => setEditingSessions(true)}
        onSession={(slot, id) => choose(slot, id)}
        onRelaunched={(slot) => setSelection({ cells: withoutSlot(selection.cells, slot), text: "" })}
        emptyHint={noSession ? W.sessionsCard.noneYet : W.sessionsCard.noneShown}
      />
      {ask.error && <p className="text-xs text-bad">{ask.error.message}</p>}
      {sessions.error && <QueryError error={sessions.error} />}
      {paneA.detail.error && <QueryError error={paneA.detail.error} />}
      {paneB.detail.error && <QueryError error={paneB.detail.error} />}

      {noSession ? (
        <div className="rounded-xl border border-dashed px-4 py-6 text-center text-sm text-muted-foreground">
          <p>{W.empty}</p>
          <Button size="sm" variant="outline" className="mt-3" disabled={!canAct} title={actionTitle(canAct)} onClick={() => setNewFor("a")}>
            <Plus aria-hidden /> {W.sessionsCard.newSession}
          </Button>
        </div>
      ) : (
        <div ref={shell} className="flex overflow-hidden rounded-xl border bg-background lg:h-[calc(100dvh-15rem)] lg:min-h-[30rem]">
          <div id="bench-work" ref={frame} className="flex min-w-0 flex-1 flex-col lg:min-h-0 lg:flex-row">
            <div
              style={{ "--questions-w": questionsWidth } as CSSProperties}
              className={cn("min-w-0 lg:min-h-0 lg:w-(--questions-w)", !questionsFolded && "lg:min-w-[20rem]", slide("width", splitPreview !== null))}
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
                  <>
                    {questions.length > 0 && <CopyButton text={questions.map((q) => `${q.id} ${q.text}`).join("\n")} label={W.questions.copy} />}
                    {unfolded.anyOpen ? (
                      <PaneAction label={W.questions.foldAll} onClick={unfolded.foldAll} disabled={!questions.length}>
                        <ChevronsDownUp aria-hidden />
                      </PaneAction>
                    ) : (
                      <PaneAction label={W.questions.unfoldAll} onClick={unfolded.unfoldAll} disabled={!questions.length}>
                        <ChevronsUpDown aria-hidden />
                      </PaneAction>
                    )}
                  </>
                }
                toolbar={
                  selectionPanes.length > 0 && (
                    <SelectionBar
                      panes={selectionPanes}
                      questionIds={questionIds}
                      version={`${paneA.version}|${paneB.version}`}
                      selection={selection}
                      onSelection={setSelection}
                    />
                  )
                }
                collapsible={wide}
                collapsed={questionsFolded}
                onToggle={() => fold("questions")}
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
                          ticked={{ a: selection.cells.has(`${q.id}:a`), b: selection.cells.has(`${q.id}:b`) }}
                          onTick={(slot) => tick(q.id, slot)}
                          unfolded={unfolded.isOpen(q.id)}
                          onFold={() => unfolded.toggle(q.id)}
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
              onCommit={setSplit}
              disabled={questionsFolded}
              label={W.dividers.width}
              hint={W.dividers.widthHint}
              className="hidden lg:block"
            />
            <div className={cn("flex min-w-0 flex-col max-lg:border-t lg:min-h-0 lg:flex-1", !questionsFolded && "lg:min-w-[22rem]")}>
              <ChatSwitch
                shown={shown}
                both={both}
                sessions={{ a: session("a"), b: session("b") }}
                onShow={(slot) => {
                  if (both) toggleBothChats();
                  setShown(slot);
                }}
                onBoth={() => {
                  setAnimated(true);
                  toggleBothChats();
                }}
              />
              <div ref={chatsFrame} className="flex min-h-0 flex-1 flex-col">
                <div
                  style={{ "--chat-a-h": chatAHeight } as CSSProperties}
                  className={cn(
                    "min-h-0 max-lg:h-[70dvh] lg:h-(--chat-a-h)",
                    both && chatFolded === null && "lg:min-h-[7.5rem]",
                    slide("height", stackPreview !== null),
                  )}
                >
                  {chat(visible[0])}
                </div>
                {both && (
                  <>
                    <SplitDivider
                      orientation="horizontal"
                      frame={chatsFrame}
                      controls="bench-chat-a"
                      split={stack}
                      limits={STACK}
                      minFirstPx={MIN_CHAT_PX}
                      minSecondPx={MIN_CHAT_PX}
                      onPreview={setStackPreview}
                      onCommit={setStack}
                      disabled={chatFolded !== null}
                      label={W.dividers.height}
                      hint={W.dividers.heightHint}
                      className="hidden lg:block"
                    />
                    <div className={cn("min-h-0 max-lg:h-[70dvh] max-lg:border-t lg:flex-1", chatFolded === null && "lg:min-h-[7.5rem]")}>{chat("b")}</div>
                  </>
                )}
              </div>
            </div>
          </div>
          {panelInline && panelQuestion && (
            <>
              <SplitDivider
                orientation="vertical"
                frame={shell}
                controls="bench-work"
                split={workPreview ?? 1 - layout.panel}
                limits={WORK}
                minFirstPx={MIN_QUESTIONS_PX + MIN_CHATS_PX}
                minSecondPx={MIN_PANEL_PX}
                onPreview={setWorkPreview}
                onCommit={(work) => setPanel(1 - work)}
                disabled={false}
                label={W.panel.width}
                hint={W.panel.widthHint}
              />
              <div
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
      {!panelInline && (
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
            reveal(into);
          }}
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
          onOpenIn={(slot, id) => {
            choose(slot, id);
            reveal(slot);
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
