"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronsDownUp, ChevronsUpDown, ListChecks, PanelBottom, Play, Square } from "lucide-react";
import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { Pane } from "@/components/workspace/pane";
import { SplitDivider } from "@/components/workspace/split-divider";
import { GEN_ACTION } from "@/components/generated";
import { actionTitle, READ_ONLY_TITLE } from "@/lib/account";
import { activeSessions, listIsStale, sessionToFollow } from "@/lib/bench-activity";
import { SPLIT, STACK } from "@/lib/bench-layout";
import { orderedCells, syntaxOf, toggled } from "@/lib/bench-selection";
import { chatView, conversationTurns, SLOTS, workQuestions, type Pick, type Slot } from "@/lib/bench-workbench";
import { useMediaQuery } from "@/lib/layout-store";
import { cn } from "@/lib/utils";
import { READ_ONLY_HOVER, useCanAct } from "@/app/console/_components/can-act";
import { QueryError } from "@/app/console/_components/status";
import { useBenchActivity } from "../activity";
import { benchApi, type Session, type SessionDetail, type Turn } from "../api";
import { CopyButton } from "../copy-button";
import { BENCH } from "../dictionary";
import { ChatPane } from "./chat-pane";
import { DEFAULT_LAUNCH, LaunchOptionsButton, type LaunchOptions } from "./launch-options";
import { NewSessionDialog } from "./new-session-dialog";
import { BenchQuestionCard, type PaneSession } from "./question-card";
import { NO_SELECTION, SelectionBar, type BenchSelection, type SelectionPane } from "./selection-bar";
import { SessionMenu } from "./session-menu";
import { PANE_LABELS, useBenchLayout } from "./workspace";

const W = BENCH.workbench;

/*
 * The question workbench (TC.15, ADR-067, ADR-120), the bench's own: a question set's questions on the left, and up to
 * two chat panes on the right, A at the top and B at the bottom, each showing one session of the set (a session is one
 * model, fixed when it was made; its pane's header names it and its model). Three panes, as Flux's workspace (TC.17):
 * both dividers drag, each pane folds to a rail, and chat B may be hidden (layout kept per browser,
 * `lib/bench-layout.ts`). A question folds to one line (its text, a dot per pane, ▶ and ↻) or unfolds to every field
 * (its notes, what code expects, per pane the latest answer's row with code's verdict, the PO's grade and comment, its
 * trace). A click on a question unfolds it alone and both panes follow it: alone, each shows that question's thread;
 * in conversation, each scrolls to its turn there. The API runs the turns (a closed tab loses nothing) and keeps every
 * answer; a pane's menu exports its session.
 *
 * « Launch all » asks the set in every pane's session (TC.32: its first questions only, several passes as new
 * sessions on the same model, the questions that write on the opt-in); « Stop » stops them. Relaunch (TC.34,
 * `selection-bar.tsx`): ticks per question and pane, presets, the short syntax. What runs now (TC.34 part 4): a dot on
 * each session of the pickers and on each pane's header; the session list is read again when a session of the set
 * runs that it does not hold (a launch from the terminal) or one stops; a session that starts is followed in pane A
 * while the PO has not picked one there by hand.
 *
 * A recorded conversation (TC.31) is its own session: its pane shows René's real answers, never asked again; a new
 * session in conversation mode replays the set beside it. Scores and comparisons live in Results.
 */

const POLL_MS = 1000;
/** A longer set opens with its questions folded to one line each. */
const LONG_SET = 6;
/** The three-pane workspace; below, the panes stack. Keep in step with the `lg:` classes. */
const WIDE_QUERY = "(min-width: 1024px)";
const RAIL = "2.75rem";
const MIN_QUESTIONS_PX = 320;
const MIN_CHATS_PX = 352;
const MIN_CHAT_PX = 120;

/** Which questions are unfolded: all of a short set, none of a long one, until the PO says otherwise; a click on a
 * question unfolds it alone (owner, 2026-12-10). */
function useUnfolded(setId: string, ids: string[]) {
  const [state, setState] = useState<{ set: string; open: ReadonlySet<string> } | null>(null);
  const open = state !== null && state.set === setId ? state.open : new Set(ids.length > LONG_SET ? [] : ids);
  const keep = (next: ReadonlySet<string>) => setState({ set: setId, open: next });
  return {
    isOpen: (id: string) => open.has(id),
    only: (id: string) => keep(new Set([id])),
    toggle: (id: string) => keep(open.has(id) ? new Set() : new Set([id])),
    anyOpen: open.size > 0,
    foldAll: () => keep(new Set()),
    unfoldAll: () => keep(new Set(ids)),
  };
}

/** Each question's latest answer and state in a session: its turns are read again when it moves. */
function answersVersion(detail: SessionDetail | undefined): string {
  return (detail?.questions ?? []).map((q) => `${q.latest?.answer_id}:${q.latest?.status}:${q.pending}`).join(";");
}

/** A pane's session read: its detail polled while it runs, its turns read again whenever an answer moves. */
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

export function Workbench({
  setId,
  fresh,
  writes = 0,
  conversationOnly = false,
  open = null,
}: {
  setId: string;
  /** Written just now (generated, imported): « New session » opens for pane A when the set has none. */
  fresh: boolean;
  /** The set's questions that write: asked only on the opt-in (TC.32). */
  writes?: number;
  /** A recorded conversation's set: its new sessions replay it in conversation mode. */
  conversationOnly?: boolean;
  /** A session to show in pane A (from Results, a link `?session=`, a conversation just taken), its question picked. */
  open?: { session: number; question: string | null } | null;
}) {
  const queryClient = useQueryClient();
  const canAct = useCanAct();
  const [picked, setPicked] = useState<Record<Slot, number | null | undefined>>(() => ({ ...none(), a: open?.session }));
  const [pick, setPick] = useState<Pick | null>(open?.question ? { id: open.question, tick: 1 } : null);
  const [follow, setFollow] = useState(true);
  const selected = pick?.id ?? null;
  const { layout, setSplit, setStack, toggle, togglePane } = useBenchLayout();
  const withB = layout.paneB;

  const sessions = useQuery({ queryKey: ["bench", "sessions", { set_id: setId }], queryFn: () => benchApi.sessions({ set_id: setId }) });
  const listed = (id: number | null | undefined): id is number => typeof id === "number" && sessions.data?.some((s) => s.id === id) === true;
  // Followed by itself (a session that started, the PO not having picked one in pane A): never « by hand ».
  const [followed, setFollowed] = useState<number | null>(null);
  const ids: Record<Slot, number | null> = {
    a: listed(picked.a) ? picked.a : picked.a === null ? null : listed(followed) ? followed : (sessions.data?.[0]?.id ?? null),
    b: withB && listed(picked.b) ? picked.b : null,
  };
  const choose = (slot: Slot, id: number | null | undefined) => setPicked((all) => ({ ...all, [slot]: id }));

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

  // What runs now, every session (TC.34 part 4): the list follows it, and so does pane A while the PO has not picked.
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
  }, [elsewhere, ids.a, ids.b, queryClient]); // eslint-disable-line react-hooks/exhaustive-deps -- ids by pane, read here

  const questions = workQuestions(details, turns);
  const questionIds = questions.map((q) => q.id);
  const current = selected ?? questions[0]?.id ?? null;
  const unfolded = useUnfolded(setId, questionIds);
  const select = (id: string) => {
    setPick((last) => ({ id, tick: (last?.tick ?? 0) + 1 }));
    unfolded.only(id);
  };
  const shown = SLOTS.filter((s) => session(s) !== null);
  const askable = shown.filter((s) => !session(s)?.recorded);
  const busy = SLOTS.some(busyIn);
  const running = SLOTS.reduce((n, s) => n + progress(s).running, 0);
  const queued = SLOTS.reduce((n, s) => n + progress(s).queued, 0);

  const refresh = () => {
    for (const slot of SLOTS) if (ids[slot] !== null) void queryClient.invalidateQueries({ queryKey: ["bench", "session", ids[slot]] });
    void queryClient.invalidateQueries({ queryKey: ["bench", "sessions"] });
  };
  const ask = useMutation({
    mutationFn: async ({ question, slots }: { question: string; slots: Slot[] }) => {
      for (const slot of slots) {
        const id = ids[slot];
        if (id !== null) await benchApi.ask(id, question);
      }
    },
    onSettled: refresh,
  });
  // « Launch all » with its options (TC.32): one pass asks in each pane's session; several start new sessions each.
  const [launchOptions, setLaunchOptions] = useState<LaunchOptions>(DEFAULT_LAUNCH);
  const askAll = useMutation({
    mutationFn: async () => {
      const { limit, repeat, writes: withWrites } = launchOptions;
      const skipped = new Set<string>();
      for (const slot of askable) {
        const s = session(slot) as Session;
        if (repeat === 1) {
          const made = await benchApi.askAll(s.id, { limit, writes: withWrites });
          made.skipped?.forEach((q) => skipped.add(q));
          continue;
        }
        const made = await benchApi.create({
          set_id: setId,
          provider: s.provider,
          model: s.model,
          mode: s.mode,
          limit,
          writes: withWrites,
          repeat,
          description: s.description,
        });
        made.skipped.forEach((q) => skipped.add(q));
        if (made.sessions[0]) choose(slot, made.sessions[0].id);
      }
      return [...skipped];
    },
    onSettled: refresh,
  });
  const skipped = askAll.data ?? [];
  const stop = useMutation({
    mutationFn: async () => {
      for (const slot of shown) if (busyIn(slot)) await benchApi.stop(ids[slot] as number);
    },
    onSettled: refresh,
  });
  const remove = useMutation({
    mutationFn: ({ id }: { slot: Slot; id: number }) => benchApi.remove(id),
    onSuccess: (_, { slot }) => {
      choose(slot, slot === "a" ? undefined : null);
      void queryClient.invalidateQueries({ queryKey: ["bench", "sessions"] });
    },
  });

  // « New session » for a pane: the dialog, opened by itself for pane A on a set just written that has none.
  const [newFor, setNewFor] = useState<Slot | null>(null);
  const autoOpened = useRef<string | null>(null);
  const noSession = sessions.data?.length === 0;
  useEffect(() => {
    if (!fresh || !canAct || !noSession || autoOpened.current === setId) return;
    autoOpened.current = setId;
    setNewFor("a");
  }, [fresh, canAct, noSession, setId]);
  const [editing, setEditing] = useState<{ slot: Slot; field: "name" | "description" } | null>(null);

  // Relaunch any selection (TC.34 part 2): the cells ticked and the field's words, per pair of sessions shown.
  const pairKey = `${ids.a}:${ids.b}`;
  const [held, setHeld] = useState<{ key: string; value: BenchSelection }>({ key: "", value: NO_SELECTION });
  const selection = held.key === pairKey ? held.value : NO_SELECTION;
  const setSelection = (value: BenchSelection) => setHeld({ key: pairKey, value });
  const tick = (question: string, slot: Slot) => {
    const cells = toggled(selection.cells, { question, slot });
    setSelection({ cells, text: syntaxOf(orderedCells(cells, questionIds), shown) });
  };
  const selectionPanes: SelectionPane[] = shown.map((slot) => ({
    slot,
    sessionId: ids[slot] as number,
    conversation: session(slot)?.mode === "conversation",
    recorded: Boolean(session(slot)?.recorded),
  }));
  const error = ask.error ?? askAll.error ?? stop.error ?? remove.error;
  const answered = (slot: Slot) => questions.filter((q) => q.chats[slot].latest?.status === "done").length;
  const answers = (slot: Slot) => turns[slot]?.length ?? 0;

  // The workspace: two dividers, three folds (wide screens; below, the panes stack).
  const wide = useMediaQuery(WIDE_QUERY, true);
  const frame = useRef<HTMLDivElement>(null);
  const chatsFrame = useRef<HTMLDivElement>(null);
  const [splitPreview, setSplitPreview] = useState<number | null>(null);
  const [stackPreview, setStackPreview] = useState<number | null>(null);
  // Sizes animate only once the PO folds: the stored layout lands on first paint without a slide.
  const [animated, setAnimated] = useState(false);
  const fold = (pane: "questions" | Slot) => {
    setAnimated(true);
    toggle(pane);
  };
  const questionsFolded = wide && layout.questionsFolded;
  const chatFolded = wide && withB ? layout.chatFolded : null;
  const split = splitPreview ?? layout.split;
  const stack = stackPreview ?? layout.stack;
  const questionsWidth = questionsFolded ? RAIL : `calc((100% - 1px) * ${split})`;
  const chatAHeight = !withB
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
          following: follow && busyIn(slot),
          words: W.view,
        })
      : { threadId: null, kept: null, caption: null, version: "", empty: "", jump: null };
    return (
      <ChatPane
        slot={slot}
        sessions={sessions.data}
        session={s}
        recordedThread={d?.recording?.thread_id ?? null}
        activity={benchNow}
        onPick={(id) => {
          setEditing(null);
          choose(slot, id);
        }}
        menu={
          <SessionMenu
            session={s}
            canAct={canAct}
            busy={busyIn(slot)}
            removing={remove.isPending}
            onNew={() => setNewFor(slot)}
            onRename={() => setEditing({ slot, field: "name" })}
            onDescribe={() => setEditing({ slot, field: "description" })}
            onRemove={(id) => remove.mutate({ slot, id })}
          />
        }
        view={view}
        answers={answers(slot)}
        editing={editing?.slot === slot ? editing.field : null}
        onEdited={() => setEditing(null)}
        folding={{ collapsible: wide && withB, collapsed: chatFolded === slot, onToggle: () => fold(slot) }}
      />
    );
  };
  const conversationLine = shown
    .map((s) => {
      const sess = session(s) as Session;
      const d = details[s];
      if (sess.recorded) return W.conversationBar.recorded(s);
      if (sess.mode === "alone") return W.conversationBar.alone(s);
      const thread = d?.conversation ?? null;
      return W.conversationBar.conversation(s, thread === null ? null : conversationTurns(turns[s], thread));
    })
    .join(" · ");

  return (
    <section className="space-y-3" aria-label={W.label}>
      <header className="flex flex-wrap items-center gap-2 rounded-xl border bg-background px-3 py-2">
        <span className="text-xs text-muted-foreground tabular-nums">
          {busy ? W.header.running(running, queued) : null}
          {!busy && questions.length > 0 && shown.map((s) => W.header.answered(s, answered(s), questions.length)).join(" · ")}
        </span>
        <span className="ml-auto" />
        <label className="flex items-center gap-1.5 text-xs text-muted-foreground" title={W.header.followHint}>
          <input type="checkbox" className="accent-foreground" checked={follow} onChange={(e) => setFollow(e.target.checked)} />
          {W.header.follow}
        </label>
        <Button
          size="sm"
          variant="outline"
          aria-pressed={withB}
          title={withB ? W.header.hideB : W.header.showB}
          onClick={() => {
            setAnimated(true);
            togglePane();
          }}
          className={cn(withB && "bg-muted")}
        >
          <PanelBottom aria-hidden /> {W.header.chatB}
        </Button>
        <LaunchOptionsButton value={launchOptions} onChange={setLaunchOptions} questions={questions.length} writes={writes} />
        <Button
          size="sm"
          className={cn(GEN_ACTION, !canAct && READ_ONLY_HOVER)}
          disabled={askable.length === 0 || askAll.isPending || !canAct}
          title={!canAct ? READ_ONLY_TITLE : askable.length === 0 ? W.header.launchNone : W.header.launchAll(askable)}
          onClick={() => askAll.mutate()}
        >
          <Play aria-hidden /> {W.header.launch}
          {launchOptions.limit !== null && ` · ${launchOptions.limit}`}
          {launchOptions.repeat > 1 && ` ×${launchOptions.repeat}`}
        </Button>
        <Button
          size="sm"
          variant="outline"
          disabled={!busy || stop.isPending || !canAct}
          title={actionTitle(canAct)}
          className={cn(!canAct && READ_ONLY_HOVER)}
          onClick={() => stop.mutate()}
        >
          <Square className="fill-current" aria-hidden /> {W.header.stop}
        </Button>
      </header>
      {skipped.length > 0 && <p className="px-1 text-xs text-warn">{W.header.skipped(skipped)}</p>}
      {error && <p className="text-xs text-bad">{error.message}</p>}
      {sessions.error && <QueryError error={sessions.error} />}
      {paneA.detail.error && <QueryError error={paneA.detail.error} />}
      {paneB.detail.error && <QueryError error={paneB.detail.error} />}

      {sessions.data?.length === 0 ? (
        <div className="rounded-xl border border-dashed px-4 py-6 text-center text-sm text-muted-foreground">
          <p>{W.empty}</p>
          <Button size="sm" variant="outline" className="mt-3" disabled={!canAct} title={actionTitle(canAct)} onClick={() => setNewFor("a")}>
            {W.sessionMenu.newSession}
          </Button>
        </div>
      ) : (
        <div
          ref={frame}
          className="flex flex-col overflow-hidden rounded-xl border bg-background lg:h-[calc(100dvh-15rem)] lg:min-h-[30rem] lg:flex-row"
        >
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
              railNote={busy ? W.questions.toGo(running + queued) : null}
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
                <>
                  <div className="flex min-h-9 flex-wrap items-center gap-x-3 gap-y-1 border-t px-4 py-1.5 text-xs">
                    <span className="font-medium">{W.conversationBar.title}</span>
                    <span className="min-w-0 truncate text-muted-foreground" title={W.conversationBar.hint}>
                      {conversationLine || W.conversationBar.none}
                    </span>
                  </div>
                  {selectionPanes.length > 0 && (
                    <SelectionBar
                      panes={selectionPanes}
                      questionIds={questionIds}
                      version={`${paneA.version}|${paneB.version}`}
                      selection={selection}
                      onSelection={setSelection}
                      writes={writes}
                      onSession={choose}
                    />
                  )}
                </>
              }
              collapsible={wide}
              collapsed={questionsFolded}
              onToggle={() => fold("questions")}
              labels={PANE_LABELS}
            >
              <ol className="space-y-1.5 p-2" aria-label={W.questions.title}>
                {shown.length === 0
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
          <div ref={chatsFrame} className={cn("flex min-w-0 flex-col max-lg:border-t lg:min-h-0 lg:flex-1", !questionsFolded && "lg:min-w-[22rem]")}>
            <div
              style={{ "--chat-a-h": chatAHeight } as CSSProperties}
              className={cn("min-h-0 max-lg:h-[70dvh] lg:h-(--chat-a-h)", withB && chatFolded === null && "lg:min-h-[7.5rem]", slide("height", stackPreview !== null))}
            >
              {chat("a")}
            </div>
            {withB && (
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
      )}
      {newFor !== null && (
        <NewSessionDialog
          open
          onOpenChange={(o) => !o && setNewFor(null)}
          setId={setId}
          conversationOnly={conversationOnly}
          onMade={(made) => {
            choose(newFor, made.id);
            if (newFor === "b" && !withB) togglePane();
          }}
        />
      )}
    </section>
  );
}
