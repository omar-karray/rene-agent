"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ChevronDown,
  ChevronsDownUp,
  ChevronsUpDown,
  ClipboardCheck,
  Download,
  GitCompareArrows,
  History,
  ListChecks,
  MessageSquarePlus,
  Play,
  Plus,
  Square,
  Trash2,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { Pane } from "@/components/workspace/pane";
import { SplitDivider } from "@/components/workspace/split-divider";
import { FeedbackSheetProvider } from "@/app/(produit)/_components/feedback-sheet";
import { useLlmHealth } from "@/app/(produit)/_components/chat/composer-controls";
import { actionTitle, READ_ONLY_TITLE } from "@/lib/account";
import { activeSessions, listIsStale, ofSession, onlySlot, sessionToFollow } from "@/lib/bench-activity";
import { openingMode, outside, outsideCaption } from "@/lib/bench-deck";
import { orderedCells, syntaxOf, toggled } from "@/lib/bench-selection";
import { useMediaQuery } from "@/lib/layout-store";
import { cn } from "@/lib/utils";
import { READ_ONLY_HOVER, useCanAct } from "../_components/can-act";
import { GEN_ACTION } from "../_components/generated";
import { QueryError } from "../_components/status";
import {
  SLOTS,
  benchApi,
  type AnswerScore,
  type BenchAnswer,
  type BenchQuestion,
  type Conversation,
  type Session,
  type Slot,
} from "./bench-api";
import { ActivityDot, useBenchActivity } from "./bench-activity";
import { BenchHistory, DEFAULT_LAUNCH, LaunchOptionsButton, type LaunchOptions } from "./bench-history";
import { CompareSessions, GatesLine, tallyText } from "./bench-score";
import { BenchChat, type ChatView, type Jump } from "./bench-chat";
import {
  CHATS_KEY,
  DEFAULT_CHATS,
  activeSlots,
  askable,
  chatLabel,
  chosen,
  parseChats,
  sessionLabel,
  turnIn,
  type ChatChoices,
  type ListedProvider,
  type ModelChoice,
} from "./bench-chats";
import { SPLIT, STACK, type AskMode } from "./bench-layout";
import { BenchQuestionCard } from "./bench-question";
import { NO_SELECTION, SelectionBar, type BenchSelection } from "./bench-selection";
import { PANE_LABELS, useAskMode, useBenchLayout } from "./bench-workspace";
import { CopyButton } from "./copy-button";

/*
 * The question workbench (TC.15, ADR-067), René's own bench: a question set asked to René on one or two models side
 * by side, and judged by the PO. Three panes, as Flux's workspace (TC.17): the questions on the left, René A at the
 * top right, René B at the bottom right; both dividers drag, and each pane folds to a rail (layout kept per browser,
 * `bench-layout.ts`). A question folds to one line (its text, a dot per chat, ▶ and ↻) or unfolds to every field
 * (the text, editable; what code expects; the PO's expected answer and observation; per chat the latest answer's
 * status, verdict and comment). The API runs the turns (a closed tab loses nothing) and keeps every answer; « Export »
 * writes the report with the model logs.
 *
 * Each chat's header names its model from the start (« Mac mini · gemma-… »), or « No model »: a session may run with
 * one chat only, the launches then ask that one (`bench-chats.ts`, kept by this browser).
 *
 * The conversation switch (the questions' header): off, each question is asked alone in a fresh thread, and the chats
 * show the selected question's thread (or the one running during « Launch all »); on, each chat keeps one thread for
 * the session and the questions are asked in it in order, with the history and the focus as in the app, and the chats
 * show that thread; a click on a question scrolls each chat to its turn there (or says it was not asked there yet).
 * « New conversation » starts a fresh thread in both chats; the earlier answers stay.
 *
 * « Score session » (TC.19, ADR-074): code's verdict on each latest answer, a chip per chat (its checks on hover) and
 * the totals under the header; the PO's own verdict stays beside it. « Compare » puts two sessions of the set side by
 * side, question by question (`bench-score.tsx`).
 *
 * A set taken from a real conversation (TC.31, ADR-093): René A is the recording (the source thread, its answers as
 * René gave them in the app), never asked again: its header says so instead of a model menu. René B replays the
 * questions in one conversation (the switch stays on), each turn beside A's, judged and scored the same way.
 *
 * Launch control (TC.32, `bench-history.tsx`): « Launch all » may ask the set's first questions only, run several
 * passes (a new session each) and, opted in with ASSISTANT_WRITES on, the questions that write. « History » lists the
 * sessions of the set and of every version of its lead source with their prompt versions and code's totals; « Compare »
 * then meets two of them, across versions too. `make eval-assistant` launches the same way from a terminal.
 *
 * What runs now (TC.34 part 4, `bench-activity.tsx`): a dot on each session of the picker and on each chat's header
 * (green while a turn runs, orange while turns only wait). The session list is read again when a session of the set
 * runs that it does not hold (a launch from the terminal) or one stops; a session that starts is followed while the PO
 * has not picked one by hand, and the session in view polls again as soon as it is given work from elsewhere.
 *
 * Relaunch (TC.34 parts 1 and 2, `bench-selection.tsx`): one bar above the questions. A checkbox per question and
 * chat, the « Select » menu (presets with their counts: not answered, fail, partial, not pass, not asked, all, per
 * chat), the short syntax (`q01:a q05:b q07-q09`), the selection's line, the options (the next turn, or in a new
 * conversation with the turns it follows; this session or a new one; writes opted in), « Relaunch ». The API resolves
 * the selection (`GET .../selection`, `POST .../relaunch`), the same code as `make eval-assistant SESSION=<id>`.
 *
 * The decks in conversation (`lib/bench-deck.ts`): a question whose latest answer lives outside the conversation in
 * view (asked alone, or in an earlier conversation) shows that answer anyway, captioned (« q03 · asked alone »); a
 * session whose answers were all asked alone opens in « alone » unless the PO switched the mode for it.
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

/** Each chat's model and tool set (or none), kept by this browser. */
function useChatChoices(): [ChatChoices, (slot: Slot, choice: ModelChoice | null) => void] {
  const [chats, setChats] = useState(DEFAULT_CHATS);
  useEffect(() => {
    try {
      // eslint-disable-next-line react-hooks/set-state-in-effect -- read once after mount: localStorage is the browser's
      setChats(parseChats(window.localStorage.getItem(CHATS_KEY)));
    } catch {
      // storage disabled: the defaults
    }
  }, []);
  const update = useCallback((slot: Slot, choice: ModelChoice | null) => {
    setChats((all) => {
      const next = { ...all, [slot]: choice };
      try {
        window.localStorage.setItem(CHATS_KEY, JSON.stringify(next));
      } catch {
        // storage disabled: the choice lasts for the page
      }
      return next;
    });
  }, []);
  return [chats, update];
}

/** Which questions are unfolded, per session: all of a short set, none of a long one, until the PO says otherwise. */
function useUnfolded(sessionId: number | null, ids: string[]) {
  const [state, setState] = useState<{ session: number | null; open: ReadonlySet<string> } | null>(null);
  const open = state !== null && state.session === sessionId ? state.open : new Set(ids.length > LONG_SET ? [] : ids);
  const keep = (next: ReadonlySet<string>) => setState({ session: sessionId, open: next });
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

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

/** The answer a chat shows alone: the one running in it while following, else the selected question's latest there. */
function answerInView(questions: BenchQuestion[], selected: string | null, slot: Slot, follow: boolean): BenchAnswer | null {
  if (follow) {
    const running = questions.find((q) => q.chats[slot].latest?.status === "running" && q.chats[slot].pending === "running");
    if (running) return running.chats[slot].latest;
  }
  return questions.find((q) => q.id === selected)?.chats[slot].latest ?? null;
}

/** The latest answer the session shows in a thread (each question's latest attempt in the chat). */
function latestIn(questions: BenchQuestion[], slot: Slot, threadId: string | null): BenchAnswer | null {
  const inThread = questions.map((q) => q.chats[slot].latest).filter((a): a is BenchAnswer => a !== null && a.thread_id === threadId);
  return inThread.reduce<BenchAnswer | null>((last, a) => (last === null || a.id > last.id ? a : last), null);
}

function conversationCaption(c: Conversation): string {
  return `conversation ${c.number} · ${plural(c.turns, "turn", "turns")}`;
}

/** What the session's answers are now (each question's latest per chat, its status and the PO's verdict): code's score
 * is read again when it moves. */
function answersVersion(questions: BenchQuestion[]): string {
  return questions.map((q) => SLOTS.map((s) => `${q.chats[s].latest?.id}:${q.chats[s].latest?.status}`).join(",")).join(";");
}

/** Code's score per question and chat, kept only while it scores the answer the chat shows now. */
function scoresByQuestion(scores: AnswerScore[] | undefined, questions: BenchQuestion[]): Map<string, Partial<Record<Slot, AnswerScore>>> {
  const out = new Map<string, Partial<Record<Slot, AnswerScore>>>();
  for (const s of scores ?? []) {
    const latest = questions.find((q) => q.id === s.question_id)?.chats[s.slot].latest;
    if (latest?.id === s.answer_id) out.set(s.question_id, { ...out.get(s.question_id), [s.slot]: s });
  }
  return out;
}

/** A question the PO clicked (or launched): `tick` moves each time, so the same question can be shown again. */
type Pick = { id: string; tick: number };

/** In conversation, where the picked question sits in the chat's thread. */
function jumpTo(pick: Pick | null, questions: BenchQuestion[], slot: Slot, threadId: string | null): Jump | null {
  const question = pick && questions.find((q) => q.id === pick.id);
  if (!pick || !question) return null;
  return { question: question.id, turn: turnIn(question.chats[slot].turns, threadId), tick: pick.tick };
}

/** What a chat shows: alone, the answer in view's thread; in conversation, the chat's conversation thread. */
function chatView(
  slot: Slot,
  hasModel: boolean,
  mode: AskMode,
  conversation: Conversation | undefined,
  questions: BenchQuestion[],
  pick: Pick | null,
  current: string | null,
  following: boolean,
): ChatView {
  const none = `No model: René ${slot.toUpperCase()} sits this session out. Choose one in its header to ask it questions.`;
  if (mode === "conversation") {
    const threadId = conversation?.thread_id ?? null;
    // The picked question (before a pick, the first, while the conversation is empty) asked outside this conversation:
    // its answer shows anyway, as the alone view shows it (`outside`).
    const shownId = pick?.id ?? (conversation?.turns ? null : current);
    const question = shownId === null ? undefined : questions.find((q) => q.id === shownId);
    const answer = question?.chats[slot].latest ?? null;
    if (question && answer && outside(answer, threadId)) {
      return {
        threadId: answer.thread_id,
        kept: answer,
        caption: outsideCaption(question.id, answer),
        version: `${answer.id}:${answer.status}`,
        empty: none,
        jump: null,
      };
    }
    const kept = threadId === null ? null : latestIn(questions, slot, threadId);
    return {
      threadId,
      kept,
      caption: conversation ? conversationCaption(conversation) : null,
      version: `${threadId}:${conversation?.turns}:${kept?.id}:${kept?.status}`,
      empty: hasModel ? "A new conversation: ▶ or « Launch all » asks its first question." : none,
      jump: threadId === null ? null : jumpTo(pick, questions, slot, threadId),
    };
  }
  const answer = answerInView(questions, current, slot, following);
  return {
    threadId: answer?.thread_id ?? null,
    kept: answer,
    caption: answer ? `${answer.question_id}${following && answer.question_id !== current ? " · following" : ""}` : null,
    version: `${answer?.id}:${answer?.status}`,
    empty: hasModel ? "Select a question and launch it: René's answer shows here." : none,
    jump: null,
  };
}

/** The recording's model(s), as the session's answers name them (« google/gemma-4-26b-a4b-qat · v2.3 »). */
function recordedModel(session: Session | undefined, slot: Slot): string | null {
  const models = session?.models[slot];
  return models?.length ? models.join(" → ") : null;
}

/** Each chat's model and tool set, named for the questions' lines; null: « No model ». */
function modelNames(chats: ChatChoices, providers: readonly ListedProvider[]): Record<Slot, string | null> {
  const name = (choice: ModelChoice | null) => (choice ? chatLabel(choice, providers) : null);
  return { a: name(chats.a), b: name(chats.b) };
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

/** Opens a session on a set that has none, once: a set the generator just wrote lands ready to launch. */
function useFirstSession(setId: string, wanted: boolean, empty: boolean, open: () => void) {
  const opened = useRef<string | null>(null);
  useEffect(() => {
    if (!wanted || !empty || opened.current === setId) return;
    opened.current = setId;
    open();
  }, [setId, wanted, empty, open]);
}

export function Workbench({
  setId,
  fresh,
  writes = 0,
  lineage = false,
  open = null,
}: {
  setId: string;
  /** Written just now (generated or imported): opens its session. */
  fresh: boolean;
  /** The set's questions that write: asked only on the opt-in (TC.32). */
  writes?: number;
  /** A lead source's version: its other versions' sessions join the history and the comparison. */
  lineage?: boolean;
  /** Opened from « Results » (ADR-096): this session, scored, its question picked when one is named. */
  open?: { session: number; question: string | null } | null;
}) {
  const queryClient = useQueryClient();
  const [chats, setChat] = useChatChoices();
  const providers: readonly ListedProvider[] = useLlmHealth().data?.providers ?? [];
  const [storedMode, setMode] = useAskMode();
  const [picked, setPicked] = useState<number | null>(open?.session ?? null);
  const [pick, setPick] = useState<Pick | null>(open?.question ? { id: open.question, tick: 1 } : null);
  const [follow, setFollow] = useState(true);
  const select = (id: string) => setPick((last) => ({ id, tick: (last?.tick ?? 0) + 1 }));
  const selected = pick?.id ?? null;

  const sessions = useQuery({ queryKey: ["bench", "sessions", setId], queryFn: () => benchApi.sessions(setId) });
  // Followed by itself (a session that started, the PO not having picked one): never « by hand ».
  const [followed, setFollowed] = useState<number | null>(null);
  const listed = (id: number | null) => id !== null && sessions.data?.some((s) => s.id === id) === true;
  const sessionId = listed(picked) ? picked : listed(followed) ? followed : (sessions.data?.[0]?.id ?? null);
  const detail = useQuery({
    queryKey: ["bench", "session", sessionId],
    queryFn: () => benchApi.session(sessionId as number),
    enabled: sessionId !== null,
    refetchInterval: (q) => {
      const progress = q.state.data?.progress;
      return progress && progress.queued + progress.running > 0 ? POLL_MS : false;
    },
  });
  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ["bench", "session", sessionId] });
    void queryClient.invalidateQueries({ queryKey: ["bench", "sessions", setId] });
  };

  // What runs now, every session (TC.34 part 4): the list follows it, and so does the view while the PO has not picked.
  const activity = useBenchActivity();
  const benchNow = activity.data ?? [];
  const activeHere = activeSessions(benchNow, setId);
  const activeKey = activeHere.join(",");
  const seen = useRef<number[] | null>(null);
  useEffect(() => {
    if (activity.data === undefined || sessions.data === undefined) return;
    const now = activeKey ? activeKey.split(",").map(Number) : [];
    const before = seen.current;
    seen.current = now;
    if (listIsStale(before, now, sessions.data.map((s) => s.id))) {
      void queryClient.invalidateQueries({ queryKey: ["bench", "sessions", setId] });
    }
    const started = picked === null ? sessionToFollow(before, now, sessionId) : null;
    if (started !== null) setFollowed(started);
  }, [activity.data, activeKey, sessions.data, picked, sessionId, setId, queryClient]);

  // A set from a real conversation (TC.31): its recording is René A, never asked; René B replays it in one conversation.
  const recording = detail.data?.recording ?? null;
  const recorded = recording?.slot ?? null;
  // A session asked alone (a terminal's golden run) opens in « alone » until the PO switches it (`openingMode`).
  const [switchedIn, setSwitchedIn] = useState<number | null>(null);
  const sessionAnswers = (detail.data?.questions ?? []).flatMap((q) =>
    SLOTS.flatMap((s) => [
      ...(q.chats[s].latest ? [q.chats[s].latest] : []),
      ...q.chats[s].turns.map((t) => ({ thread_id: t.thread_id, mode: "conversation" as const })),
    ]),
  );
  const switched = switchedIn !== null && switchedIn === sessionId;
  const mode: AskMode = recorded !== null ? "conversation" : switched ? storedMode : openingMode(storedMode, sessionAnswers);
  const switchMode = (next: AskMode) => {
    setMode(next);
    setSwitchedIn(sessionId);
  };
  const asking = askable(chats, recorded);
  const active = activeSlots(asking);
  const canAct = useCanAct();
  const create = useMutation({
    mutationFn: () => benchApi.create(setId, sessionLabel(asking, providers)),
    onSuccess: (session) => {
      setPicked(session.id);
      void queryClient.invalidateQueries({ queryKey: ["bench", "sessions", setId] });
    },
  });
  const { mutate: openSession } = create;
  // Once the models are named (its label says what it compares), a set just written opens its session.
  useFirstSession(setId, canAct && fresh && providers.length > 0, sessions.data?.length === 0, useCallback(() => openSession(), [openSession]));
  const remove = useMutation({
    mutationFn: (id: number) => benchApi.remove(id),
    onSuccess: () => {
      setPicked(null);
      void queryClient.invalidateQueries({ queryKey: ["bench", "sessions", setId] });
    },
  });
  const ask = useMutation({
    mutationFn: async ({ question, slots }: { question: string; slots: Slot[] }) => {
      for (const slot of slots) {
        const choice = asking[slot];
        if (choice) await benchApi.ask(sessionId as number, question, slot, choice, mode);
      }
    },
    onSettled: refresh,
  });
  // « Launch all » with its options (TC.32): one pass asks in the session in use; several start a session each.
  const [launchOptions, setLaunchOptions] = useState<LaunchOptions>(DEFAULT_LAUNCH);
  const askAll = useMutation({
    mutationFn: async () => {
      const { limit, repeat, writes: withWrites } = launchOptions;
      if (repeat === 1) return benchApi.askAll(sessionId as number, chosen(asking), mode, limit, withWrites);
      const label = sessionLabel(asking, providers);
      const made = await benchApi.launch({ set_id: setId, chats: chosen(asking), mode, limit, repeat, writes: withWrites, label });
      setPicked(made.sessions[0]?.id ?? null);
      return made;
    },
    onSettled: refresh,
  });
  const skipped = askAll.data?.skipped ?? [];
  const stop = useMutation({ mutationFn: () => benchApi.stop(sessionId as number), onSettled: refresh });
  const newConversation = useMutation({ mutationFn: () => benchApi.newConversation(sessionId as number), onSettled: refresh });

  const questions = detail.data?.questions ?? [];
  const conversations = detail.data?.conversations;
  const progress = detail.data?.progress ?? { queued: 0, running: 0 };
  const busy = progress.queued + progress.running > 0;
  // Given work from elsewhere (a terminal, another tab) while it read idle: read it again, and it polls from there.
  const workedElsewhere = sessionId !== null && activeHere.includes(sessionId) && detail.data !== undefined && !busy;
  useEffect(() => {
    if (workedElsewhere) void queryClient.invalidateQueries({ queryKey: ["bench", "session", sessionId] });
  }, [workedElsewhere, sessionId, queryClient]);
  const live = ofSession(benchNow, sessionId);
  const conversing = mode === "conversation";
  const current = selected ?? questions[0]?.id ?? null;
  const questionIds = questions.map((q) => q.id);
  const unfolded = useUnfolded(sessionId, questionIds);
  // Relaunch any selection (TC.34 part 2): the cells ticked and the field's words, per session.
  const [held, setHeld] = useState<{ session: number | null; value: BenchSelection }>({ session: null, value: NO_SELECTION });
  const selection = held.session === sessionId ? held.value : NO_SELECTION;
  const setSelection = (value: BenchSelection) => setHeld({ session: sessionId, value });
  const tick = (question: string, slot: Slot) => {
    const cells = toggled(selection.cells, { question, slot });
    setSelection({ cells, text: syntaxOf(orderedCells(cells, questionIds)) });
  };
  const error = ask.error ?? askAll.error ?? stop.error ?? create.error ?? remove.error ?? newConversation.error;
  const answered = (slot: Slot) => questions.filter((q) => q.chats[slot].latest?.status === "done").length;
  const answers = (slot: Slot) => questions.reduce((n, q) => n + q.chats[slot].attempts, 0);

  // « Score session »: code's verdict per answer (TC.19, ADR-074), read again whenever an answer moves.
  const [scoring, setScoring] = useState(open !== null);
  const [comparing, setComparing] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const history = useQuery({
    queryKey: ["bench", "history", setId, sessions.data?.length, detail.data?.session.answers],
    queryFn: () => benchApi.history(setId),
    enabled: showHistory || (comparing && lineage),
    placeholderData: (previous) => previous,
  });
  // Compare across versions: the lineage's sessions once the history is read, else this set's.
  const comparable = lineage && history.data ? history.data.map((r) => r.session) : (sessions.data ?? []);
  const versionOf = new Map(history.data?.map((r) => [r.session.id, r.version]) ?? []);
  const score = useQuery({
    queryKey: ["bench", "score", sessionId, answersVersion(questions)],
    queryFn: () => benchApi.score(sessionId as number),
    enabled: scoring && sessionId !== null && detail.data !== undefined,
    placeholderData: (previous) => previous,
  });
  // The score shown is this session's (the previous one stays while the next is read, then is dropped).
  const scored = scoring && score.data?.session_id === sessionId ? score.data : undefined;
  const scores = scored ? scoresByQuestion(scored.answers, questions) : null;

  // The workspace: two dividers, three folds (wide screens; below, the panes stack).
  const wide = useMediaQuery(WIDE_QUERY, true);
  const { layout, setSplit, setStack, toggle } = useBenchLayout();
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
  const chatFolded = wide ? layout.chatFolded : null;
  const split = splitPreview ?? layout.split;
  const stack = stackPreview ?? layout.stack;
  const questionsWidth = questionsFolded ? RAIL : `calc((100% - 1px) * ${split})`;
  const chatAHeight =
    chatFolded === "a" ? RAIL : chatFolded === "b" ? `calc(100% - ${RAIL} - 1px)` : `calc((100% - 1px) * ${stack})`;
  const slide = (property: "width" | "height", previewing: boolean) =>
    animated &&
    !previewing &&
    (property === "width" ? "transition-[width]" : "transition-[height]") + " duration-200 ease-out motion-reduce:transition-none";

  const models = modelNames(asking, providers);
  const chat = (slot: Slot) => (
    <BenchChat
      slot={slot}
      choice={asking[slot]}
      providers={providers}
      onChoice={(choice) => setChat(slot, choice)}
      recorded={slot === recorded && recording ? { threadId: recording.source.thread_id, model: recordedModel(detail.data?.session, slot) } : null}
      view={chatView(slot, asking[slot] !== null, mode, conversations?.[slot], questions, pick, current, follow && busy)}
      answers={answers(slot)}
      live={onlySlot(live, slot)}
      busy={busy}
      folding={{ collapsible: wide, collapsed: chatFolded === slot, onToggle: () => fold(slot) }}
    />
  );

  return (
    <FeedbackSheetProvider>
      <section className="space-y-3" aria-label="Question workbench">
        <header className="flex flex-wrap items-center gap-2 rounded-xl border bg-background px-3 py-2">
          <Select
            value={sessionId === null ? "" : String(sessionId)}
            onValueChange={(v) => setPicked(Number(v))}
            disabled={!sessions.data?.length}
          >
            <SelectTrigger
              size="sm"
              aria-label="Session"
              title={sessions.data?.find((s) => s.id === sessionId)?.name}
              className="max-w-72 min-w-0 text-xs"
            >
              <SelectValue placeholder="no session yet" />
            </SelectTrigger>
            <SelectContent>
              {sessions.data?.map((s) => (
                <SelectItem key={s.id} value={String(s.id)} className="text-xs">
                  <ActivityDot chats={ofSession(benchNow, s.id)} />
                  <span className="min-w-0 truncate">
                    #{s.id} · {s.name} · {s.answers} answers
                  </span>
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          {sessionId !== null && <CopyButton text={String(sessionId)} label="Copy session id" />}
          <Button
            size="sm"
            variant="outline"
            onClick={() => create.mutate()}
            disabled={create.isPending || !canAct}
            title={actionTitle(canAct)}
            className={cn(!canAct && READ_ONLY_HOVER)}
          >
            <Plus aria-hidden /> New session
          </Button>
          {sessionId !== null && (
            <Button
              size="icon-sm"
              variant="ghost"
              disabled={busy || remove.isPending || !canAct}
              title={actionTitle(canAct, busy ? "Stop the session first" : "Delete this session, its notes and its answers (the runs stay)")}
              className={cn(!canAct && READ_ONLY_HOVER)}
              aria-label="Delete this session"
              onClick={() => {
                if (window.confirm("Delete this session, its notes and its answers? The runs and their model calls stay.")) {
                  remove.mutate(sessionId);
                }
              }}
            >
              <Trash2 aria-hidden />
            </Button>
          )}

          <span className="ml-auto text-xs text-muted-foreground tabular-nums">
            {busy ? `${progress.running} running · ${progress.queued} queued` : null}
            {!busy &&
              questions.length > 0 &&
              SLOTS.filter((s) => chats[s] !== null || answers(s) > 0)
                .map((s) => `René ${s.toUpperCase()} ${answered(s)}/${questions.length}`)
                .join(" · ")}
          </span>
          {!conversing && (
            <label className="flex items-center gap-1.5 text-xs text-muted-foreground" title="The chats show the question running">
              <input type="checkbox" className="accent-foreground" checked={follow} onChange={(e) => setFollow(e.target.checked)} />
              follow
            </label>
          )}
          <LaunchOptionsButton value={launchOptions} onChange={setLaunchOptions} questions={questions.length} writes={writes} />
          <Button
            size="sm"
            className={cn(GEN_ACTION, !canAct && READ_ONLY_HOVER)}
            disabled={sessionId === null || active.length === 0 || askAll.isPending || !canAct}
            title={
              !canAct
                ? READ_ONLY_TITLE
                : active.length === 0
                ? recorded !== null
                  ? "Choose René B's model first: René A is the recorded conversation"
                  : "Choose a model for René A or René B first"
                : conversing
                  ? "Every question, in order, as the next turns of each chat's conversation"
                  : "Every question, in each chat with a model, each in a fresh thread"
            }
            onClick={() => askAll.mutate()}
          >
            <Play aria-hidden /> Launch all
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
            <Square className="fill-current" aria-hidden /> Stop
          </Button>
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button size="sm" variant="outline" disabled={sessionId === null}>
                <Download aria-hidden /> Export <ChevronDown aria-hidden />
              </Button>
            </DropdownMenuTrigger>
            {sessionId !== null && (
              <DropdownMenuContent align="end">
                <DropdownMenuItem asChild>
                  <a href={benchApi.exportUrl(sessionId, "md")} download>
                    Markdown (to read)
                  </a>
                </DropdownMenuItem>
                <DropdownMenuItem asChild>
                  <a href={benchApi.exportUrl(sessionId, "json")} download>
                    JSON (complete, with the model calls)
                  </a>
                </DropdownMenuItem>
              </DropdownMenuContent>
            )}
          </DropdownMenu>
          <Button
            size="sm"
            variant="outline"
            aria-pressed={scoring}
            disabled={sessionId === null}
            title="Code scores each answer against what the set expects (tool, figures, cites, fallback, leaks, golden rules): no model call. Your verdicts stay yours."
            onClick={() => setScoring(!scoring)}
            className={cn(scoring && "bg-muted")}
          >
            <ClipboardCheck aria-hidden /> Score session
          </Button>
          <Button
            size="sm"
            variant="outline"
            aria-pressed={comparing}
            disabled={(sessions.data?.length ?? 0) < 2 && !lineage}
            title={
              (sessions.data?.length ?? 0) < 2 && !lineage
                ? "Two sessions of this set are needed"
                : "Two sessions of this set (or of two versions of its source), question by question"
            }
            onClick={() => setComparing(!comparing)}
            className={cn(comparing && "bg-muted")}
          >
            <GitCompareArrows aria-hidden /> Compare
          </Button>
          <Button
            size="sm"
            variant="outline"
            aria-pressed={showHistory}
            title="Every session of this set and of its source's other versions: prompt versions and code's totals"
            onClick={() => setShowHistory(!showHistory)}
            className={cn(showHistory && "bg-muted")}
          >
            <History aria-hidden /> History
          </Button>
        </header>
        {skipped.length > 0 && (
          <p className="px-1 text-xs text-warn">
            Skipped, they write: {skipped.join(", ")}. Opt in from « Launch options » (needs ASSISTANT_WRITES on).
          </p>
        )}
        {scoring && sessionId !== null && (
          <p className="flex flex-wrap items-center gap-x-4 gap-y-1 px-1 text-xs text-muted-foreground tabular-nums" aria-live="polite">
            <span className="font-medium text-foreground">Code&apos;s score</span>
            {scored ? (
              <>
                {SLOTS.filter((s) => scored.totals[s]).map((s) => (
                  <span key={s}>
                    René {s.toUpperCase()}: {tallyText(scored.totals[s])}
                  </span>
                ))}
                {SLOTS.map((s) => (
                  <GatesLine key={s} slot={s} gates={scored.gates?.[s]} metrics={scored.metrics?.[s]} />
                ))}
                {!scored.golden && <span>no golden rules for this set: absent and forbid not checked</span>}
                <span>hover a chip for its checks</span>
              </>
            ) : (
              <span>scoring…</span>
            )}
          </p>
        )}
        {score.error && <QueryError error={score.error} />}
        {comparing && sessions.data && (
          <CompareSessions
            key={comparable.length}
            sessions={comparable}
            current={sessionId}
            versionOf={versionOf}
            onClose={() => setComparing(false)}
          />
        )}
        {showHistory && (
          <BenchHistory
            rows={history.data}
            error={history.error}
            current={sessionId}
            setId={setId}
            onPick={setPicked}
            onClose={() => setShowHistory(false)}
          />
        )}
        {error && <p className="text-xs text-bad">{error.message}</p>}
        {sessions.error && <QueryError error={sessions.error} />}
        {detail.error && <QueryError error={detail.error} />}

        {sessions.data?.length === 0 ? (
          <p className="rounded-xl border border-dashed px-4 py-6 text-center text-sm text-muted-foreground">
            No session on this set yet. « New session » starts one: choose René A&apos;s model (and B&apos;s, or « No model »), then launch.
          </p>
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
                label="Questions"
                title="Questions"
                icon={ListChecks}
                side="left"
                count={detail.data ? questions.length : null}
                countLabel={detail.data ? plural(questions.length, "question", "questions") : null}
                railNote={busy ? `${progress.running + progress.queued} to go` : conversing ? "conversation" : null}
                actions={
                  <>
                    {questions.length > 0 && (
                      <CopyButton text={questions.map((q) => `${q.id} ${q.text}`).join("\n")} label="Copy every question, one per line" />
                    )}
                    {unfolded.anyOpen ? (
                      <PaneAction label="Fold all the questions" onClick={unfolded.foldAll} disabled={!questions.length}>
                        <ChevronsDownUp aria-hidden />
                      </PaneAction>
                    ) : (
                      <PaneAction label="Unfold all the questions" onClick={unfolded.unfoldAll} disabled={!questions.length}>
                        <ChevronsUpDown aria-hidden />
                      </PaneAction>
                    )}
                  </>
                }
                toolbar={
                  <>
                  <ConversationBar
                    mode={mode}
                    onMode={switchMode}
                    recorded={recorded}
                    conversations={conversations}
                    active={active}
                    canStart={sessionId !== null && !busy && !newConversation.isPending}
                    onNew={() => newConversation.mutate()}
                  />
                  {sessionId !== null && (
                    <SelectionBar
                      sessionId={sessionId}
                      questionIds={questionIds}
                      version={answersVersion(questions)}
                      selection={selection}
                      onSelection={setSelection}
                      chats={chosen(asking)}
                      mode={mode}
                      writes={writes}
                      label={sessionLabel(asking, providers)}
                      onSession={setPicked}
                    />
                  )}
                </>
                }
                collapsible={wide}
                collapsed={questionsFolded}
                onToggle={() => fold("questions")}
                labels={PANE_LABELS}
              >
                <ol className="space-y-1.5 p-2" aria-label="Questions">
                  {sessionId === null || !detail.data
                    ? Array.from({ length: 4 }, (_, i) => <Skeleton key={i} className="h-9" />)
                    : questions.map((q) => (
                        <BenchQuestionCard
                          key={`${sessionId}-${q.id}`}
                          sessionId={sessionId}
                          question={q}
                          selected={q.id === current}
                          onSelect={() => select(q.id)}
                          models={models}
                          recorded={recorded}
                          mode={mode}
                          conversations={conversations}
                          scores={scores?.get(q.id) ?? null}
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
              label="Questions' width"
              hint="Drag to set the width, double-click to restore it (arrow keys from the keyboard)."
              className="hidden lg:block"
            />
            <div
              ref={chatsFrame}
              className={cn("flex min-w-0 flex-col max-lg:border-t lg:min-h-0 lg:flex-1", !questionsFolded && "lg:min-w-[22rem]")}
            >
              <div
                style={{ "--chat-a-h": chatAHeight } as CSSProperties}
                className={cn(
                  "min-h-0 max-lg:h-[70dvh] lg:h-(--chat-a-h)",
                  chatFolded === null && "lg:min-h-[7.5rem]",
                  slide("height", stackPreview !== null),
                )}
              >
                {chat("a")}
              </div>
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
                label="René A's height"
                hint="Drag to share the height between René A and René B, double-click to restore it (arrow keys from the keyboard)."
                className="hidden lg:block"
              />
              <div className={cn("min-h-0 max-lg:h-[70dvh] max-lg:border-t lg:flex-1", chatFolded === null && "lg:min-h-[7.5rem]")}>
                {chat("b")}
              </div>
            </div>
          </div>
        )}
      </section>
    </FeedbackSheetProvider>
  );
}

/** The conversation switch, each chat's current conversation, and « New conversation ». */
/** The conversation mode's switch (neutral: a setting of the bench, not René's). */
function ModeSwitch({ on, disabled = false, onToggle }: { on: boolean; disabled?: boolean; onToggle: () => void }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={on}
      aria-label="Conversation mode"
      disabled={disabled}
      onClick={onToggle}
      className={cn(
        "relative h-4 w-7 shrink-0 rounded-full transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring/50 disabled:opacity-60",
        on ? "bg-foreground" : "bg-muted-foreground/30",
      )}
    >
      <span className={cn("absolute top-0.5 left-0.5 size-3 rounded-full bg-background transition-transform", on && "translate-x-3")} />
    </button>
  );
}

function ConversationBar({
  mode,
  onMode,
  recorded,
  conversations,
  active,
  canStart,
  onNew,
}: {
  mode: AskMode;
  onMode: (mode: AskMode) => void;
  /** A set from a real conversation: the chat that shows the recording; the switch stays on. */
  recorded: Slot | null;
  conversations: Record<Slot, Conversation> | undefined;
  active: Slot[];
  canStart: boolean;
  onNew: () => void;
}) {
  const on = mode === "conversation";
  const canAct = useCanAct();
  const shown = active.length ? active : SLOTS.filter((s) => s !== recorded);
  const caption = (s: Slot) => `René ${s.toUpperCase()}: ${conversations ? conversationCaption(conversations[s]) : "a new conversation"}`;
  return (
    <div className="flex min-h-9 flex-wrap items-center gap-x-3 gap-y-1 border-t px-4 py-1.5 text-xs">
      <span
        className="flex items-center gap-2"
        title={recorded !== null ? "A recorded conversation is replayed in one conversation, its turns in order" : undefined}
      >
        <ModeSwitch on={on} disabled={recorded !== null} onToggle={() => onMode(on ? "alone" : "conversation")} />
        <span className="font-medium">Conversation</span>
      </span>
      <span className="min-w-0 truncate text-muted-foreground">
        {recorded !== null
          ? [`René ${recorded.toUpperCase()}: the recorded conversation`, ...shown.map(caption)].join(" · ")
          : on
            ? conversations
              ? shown.map(caption).join(" · ")
              : "one thread per chat, the questions in order"
            : "off: each question alone, in a fresh thread"}
      </span>
      {on && (
        <Button
          size="xs"
          variant="outline"
          className={cn("ml-auto", !canAct && READ_ONLY_HOVER)}
          disabled={!canStart || !canAct}
          title={
            !canAct
              ? READ_ONLY_TITLE
              : !canStart
              ? "Stop or wait for the running questions first"
              : recorded !== null
                ? "A fresh thread in the replaying chat; the recording and the earlier replays keep their answers"
                : "A fresh thread in both chats; the current conversations keep their answers"
          }
          onClick={onNew}
        >
          <MessageSquarePlus aria-hidden /> New conversation
        </Button>
      )}
    </div>
  );
}
