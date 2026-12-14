"use client";

import { useId, useState, type CSSProperties, type ReactNode } from "react";
import { RotateCcw } from "lucide-react";
import { EvidenceItem } from "@/components/kit/panel/evidence-item";
import { StateMark, type MarkState } from "@/components/kit/panel/state-mark";
import { Tag } from "@/components/kit/panel/tag";
import { ReneIcon } from "@/components/kit/rene-mark";
import { useT } from "@/components/locale";
import { Button } from "@/components/ui/button";
import {
  FACTS_FIELD,
  quoteField,
  routeField,
  statementField,
  whereField,
  type LivePhase,
  type ReneState,
  type Revealed,
} from "@/lib/feedback-panel";
import type { Dictionary } from "@/lib/i18n/fr";
import type { Locale } from "@/lib/i18n/locale";
import { analyseCommand, routeWhere } from "@/lib/guided";
import { formatKey } from "@/lib/keys";
import { workingLabel } from "@/lib/live-work";
import type { FeedbackDetail, NeedView } from "@/lib/product";
import { cn } from "@/lib/utils";
import { statementByPo } from "@/lib/written-by";
import { AiChip, PoMark } from "./ai";
import { AddNeed, NeedMenu } from "./edit/need-edit";
import { NeedWords, useNeedReword } from "./edit/need-reword";
import { FeedbackBacklogRefs, NeedRoute, RequestRoute, type FluxBacklog } from "./feedback-route";
import { PanelChip } from "./object-chip";
import { toSettle } from "@/lib/analysis-steps";
import { PanelRoute, useAsideLine } from "./analysis-steps/aside-settle";
import { NeedAnswers } from "./analysis-steps/need-answers";
import { useStageNote, type StageNote } from "./analysis-steps/stage-note";
import { useChat } from "./chat/chat-context";
import { RouteChoice } from "./chat/stage-cards";
import { useJudging, useReneOn } from "./live/live-work";
import { ReneWorking } from "./live/rene-work";

/*
 * René's reading (R-B, spec § 3): a state line (the Flux marks, flux spec § 0.2, and its one action), the facts line
 * (code's facts as tags, then the themes it joined), and one card per need in reading order: its number, René's
 * statement, the customer's words it rests on, what grounding found and the request it backs, then where that request
 * stands (feedback-route.tsx). Violet only for what René wrote and his marks; the customer's words neutral, in « ».
 *
 * Live (spec § 4): while René reads, the state line waves and the places of the reading shimmer (never invented text);
 * once it lands, it is revealed in reading order at the chat's pace (`reveal`): the facts fade in, each statement and
 * quote is typed (the quote's band grows in the message as it is reached), its tags and route fade in; the provenance
 * chip comes last. Failed: the state says so, « Réessayer », and a reading that existed stays under it.
 *
 * The PO's edits (R5, edit/need-edit.tsx), once the reading is whole: each need's pencil and « ⋯ » on hover and focus
 * (reword in place; split, merge, out of its request, delete), « Ajouter un besoin » at the foot.
 */

/** The attribute a need's card carries, its position in the reading: what Flux's need chips scroll the panel to. */
export const NEED_CARD = "data-need-position";

/** The panel's state line: René's state, or the live overlay (reading now, or failed). */
export type PanelState = ReneState | Extract<LivePhase, "live" | "failed">;

const MARKS: Record<PanelState, MarkState> = {
  unread: "unread",
  to_decide: "to_decide",
  partial: "partial",
  analysed: "done",
  out: "out",
  claimed: "claimed",
  live: "live",
  failed: "failed",
};

/** A tag's or a chip's fade as the reveal reaches it: 160 ms, 60 ms apart. */
const FADE = "animate-in fade-in-0 slide-in-from-bottom-0.5 duration-150 ease-out fill-mode-both";
const stagger = (i: number): CSSProperties => ({ animationDelay: `${i * 60}ms` });

export function FeedbackReading({
  feedback: f,
  state,
  claimedBy,
  reveal,
  linked,
  onLink,
  onQuote,
  onAnalyse,
  backlog,
  locale,
  t,
}: {
  feedback: FeedbackDetail;
  state: PanelState;
  claimedBy: string | null;
  /** The landed reading being revealed; null: shown whole. */
  reveal: Revealed | null;
  linked: number | null;
  onLink: (need: number | null) => void;
  onQuote: (need: number) => void;
  /** René's guided analysis on this feedback, in the chat; null outside René's window. */
  onAnalyse: (() => void) | null;
  backlog: FluxBacklog | undefined;
  locale: Locale;
  t: Dictionary;
}) {
  const id = useId();
  const live = state === "live";
  const showReading = !live && f.analysed;
  // The two-step analysis (ADR-127): a step's card waiting on this feedback in René's chat is answered here too.
  const stage = useStageNote(showReading ? f.id : null);
  return (
    <section aria-labelledby={id} aria-busy={live || undefined} className="flex flex-col gap-3">
      <StateLine
        id={id}
        feedback={f}
        state={state}
        claimedBy={claimedBy}
        written={reveal === null}
        // A step's card waits on it in the chat already: the state line offers nothing more.
        onAnalyse={stage ? null : onAnalyse}
        t={t}
      />
      {live ? (
        <LivePlaces />
      ) : showReading ? (
        <>
          <Facts feedback={f} reveal={reveal} />
          {stage && <StageHead stage={stage} t={t} />}
          <Needs
            feedback={f}
            stage={stage}
            reveal={reveal}
            linked={linked}
            onLink={onLink}
            onQuote={onQuote}
            backlog={backlog}
            locale={locale}
            t={t}
          />
          <FeedbackBacklogRefs backlog={backlog} t={t} />
        </>
      ) : (
        <p className="text-xs text-muted-foreground">{t.feedback.readingState.empty}</p>
      )}
    </section>
  );
}

/** The state's mark and words, a hint under them for the live states, and the one action the state offers. */
function StateLine({
  id,
  feedback: f,
  state,
  claimedBy,
  written,
  onAnalyse,
  t,
}: {
  id: string;
  feedback: FeedbackDetail;
  state: PanelState;
  claimedBy: string | null;
  /** The reading is whole: the provenance chip shows (last, after a live reveal). */
  written: boolean;
  onAnalyse: (() => void) | null;
  t: Dictionary;
}) {
  const ft = t.feedback;
  const rs = ft.readingState;
  const chat = useChat();
  const needs = f.reading?.needs ?? [];
  const aside = useAsideLine(needs);
  // R7 (board 2, A): René at work on this feedback now (the run work log): the step and since when.
  const work = useReneOn("feedback", f.id);
  const judging = useJudging(f.id);
  const working =
    judging !== null
      ? { label: t.live.steps.judge_needs, since: judging.since, count: judging.needs }
      : work?.phase === "start"
        ? { label: workingLabel(work, t.live), since: work.since, count: null }
        : null;
  const label: Record<PanelState, string> = {
    unread: t.flux.feed.unanalysed,
    to_decide: rs.toDecide,
    partial: t.flux.feed.partial(needs.filter(toSettle).length),
    analysed: ft.reading,
    out: t.flux.feed.excluded,
    claimed: t.flux.feed.claimedBy(claimedBy ?? ""),
    live: rs.live,
    failed: rs.failed,
  };
  const hint =
    state === "live"
      ? rs.liveHint
      : state === "failed"
        ? rs.failedHint
        : state === "partial" && aside
          ? `${aside} ${t.chat.guided.stage.aside.settle}`
          : null;
  let action: ReactNode = null;
  if (chat && state === "partial") {
    action = (
      <Button size="xs" variant="outline" onClick={() => chat.compose(analyseCommand(formatKey("feedback", f.id)))}>
        <ReneIcon aria-hidden />
        {t.chat.guided.stage.aside.withRene}
      </Button>
    );
  } else if (onAnalyse && state === "unread") {
    action = (
      <Button size="xs" onClick={onAnalyse}>
        <ReneIcon aria-hidden />
        {ft.analyse}
      </Button>
    );
  } else if (onAnalyse && state === "to_decide") {
    action = (
      <Button size="xs" variant="outline" onClick={onAnalyse}>
        {ft.decide}
      </Button>
    );
  } else if (onAnalyse && state === "failed") {
    action = (
      <Button size="xs" variant="outline" onClick={onAnalyse}>
        <RotateCcw aria-hidden />
        {rs.retry}
      </Button>
    );
  } else if (state === "analysed" && written) {
    action = <AiChip by={f.generated_by} showRun className={FADE} />;
  }
  // René is at work on it (R7): his step is the line; nothing to start meanwhile.
  if (working) action = null;
  return (
    <div className="flex min-h-6 items-start gap-2" role={state === "live" || state === "failed" ? "status" : undefined}>
      <div className="flex min-w-0 flex-1 flex-col gap-0.5">
        <h3 id={id} className="flex min-h-6 items-center text-sm font-medium">
          <StateMark state={MARKS[state]} label={label[state]} />
        </h3>
        {working ? (
          <p className="pl-5 text-xs">
            <ReneWorking label={working.label} since={working.since} count={working.count} />
          </p>
        ) : (
          hint && <p className="pl-5 text-xs text-muted-foreground">{hint}</p>
        )}
      </div>
      {action && <div className="flex shrink-0 items-center pt-0.5">{action}</div>}
    </div>
  );
}

/** Frame 1: the reading's places, shimmering: the facts' tags and one need (their count is not known yet). */
function LivePlaces() {
  return (
    <div aria-hidden className="flex flex-col gap-3">
      <div className="flex flex-wrap gap-1.5">
        {["w-36", "w-16", "w-16", "w-44"].map((w, i) => (
          <span key={i} className={cn("chip-shimmer h-5 rounded-md", w)} />
        ))}
      </div>
      <div className="grid grid-cols-[18px_minmax(0,1fr)] gap-x-2.5 rounded-lg border border-ai/40 p-3">
        <span className="flex size-[18px] items-center justify-center rounded-full bg-ai-muted text-[11px] font-semibold text-ai">1</span>
        <div className="flex flex-col gap-2">
          <span className="chip-shimmer mt-0.5 h-3.5 w-3/4 rounded-sm" />
          <span className="chip-shimmer h-3 w-2/3 rounded-sm" />
          <div className="flex gap-1.5">
            <span className="chip-shimmer h-5 w-16 rounded-md" />
            <span className="chip-shimmer h-5 w-16 rounded-md" />
            <span className="chip-shimmer h-5 w-40 rounded-md" />
          </div>
        </div>
      </div>
    </div>
  );
}

/** What it is, code's facts as tags (kind, urgency, tone), then the themes it joined, each opening in the panel. */
function Facts({ feedback: f, reveal }: { feedback: FeedbackDetail; reveal: Revealed | null }) {
  const t = useT();
  const ft = t.feedback;
  const fading = reveal !== null;
  if (fading && !reveal.reached.has(FACTS_FIELD)) return null;
  const items: ReactNode[] = [
    f.kind && <Tag tone="neutral">{ft.kinds[f.kind]}</Tag>,
    f.urgency !== null && <Tag>{ft.readingBlock.urgency(f.urgency)}</Tag>,
    f.sentiment && <Tag>{ft.readingBlock.tone(t.themes.sentiment.sides[f.sentiment.side])}</Tag>,
    ...f.themes.map((theme) => <PanelChip key={theme.id} type="theme" id={theme.id} fallback={theme.label} />),
  ].filter(Boolean);
  if (items.length === 0) return null;
  return (
    <div className="flex flex-wrap items-center gap-1.5">
      {items.map((item, i) => (
        <span key={i} className={cn("inline-flex min-w-0", fading && FADE)} style={fading ? stagger(i) : undefined}>
          {item}
        </span>
      ))}
    </div>
  );
}

/** The needs, one card each; a reading from before v2 (its needs as words only) shows them and its requests. */
function Needs({
  feedback: f,
  stage,
  reveal,
  linked,
  onLink,
  onQuote,
  backlog,
  locale,
  t,
}: {
  feedback: FeedbackDetail;
  /** A step's card waiting on it in René's chat: its answers here too. */
  stage: StageNote | null;
  reveal: Revealed | null;
  linked: number | null;
  onLink: (need: number | null) => void;
  onQuote: (need: number) => void;
  backlog: FluxBacklog | undefined;
  locale: Locale;
  t: Dictionary;
}) {
  if (f.reading === null) return <OlderReading feedback={f} backlog={backlog} locale={locale} t={t} />;
  const needs = f.reading.needs;
  // The PO's edits (R5) once the reading is whole: never on words still being revealed.
  const editable = reveal === null;
  return (
    <div className="flex flex-col gap-2">
      <ol className="flex flex-col gap-2">
        {needs.map((need, i) =>
          reveal && !reveal.reached.has(statementField(i)) ? null : (
            <li key={need.id} {...{ [NEED_CARD]: need.position }}>
              <NeedCard
                need={need}
                i={i}
                siblings={editable ? needs.flatMap((other, k) => (other.id === need.id ? [] : [{ need: other, n: k + 1 }])) : null}
                flagged={f.suspicious_instruction || need.flagged}
                title={f.requests.find((r) => r.id === need.request_id)?.title ?? null}
                reveal={reveal}
                linked={linked === i}
                onLink={(on) => onLink(on ? i : null)}
                onQuote={() => onQuote(i)}
                backlog={backlog}
                locale={locale}
                t={t}
                answers={editable && stage?.stage === "needs" ? <NeedAnswers need={need} n={i + 1} stage={stage} /> : undefined}
                below={editable ? stepBelow(need, i + 1, stage, <NeedRoute need={need} backlog={backlog} locale={locale} t={t} />, t) : undefined}
              />
            </li>
          ),
        )}
      </ol>
      {editable && stage?.stage !== "routes" && (
        <AddNeed
          feedback={f.id}
          text={f.text}
          kind={f.kind === "bug" ? "bug" : "feature"}
          t={t}
          threadId={stage?.threadId ?? null}
          onApplied={stage ? (view) => stage.note(view, needs.length + 1, t.chat.guided.stage.said.added) : undefined}
        />
      )}
    </div>
  );
}

/**
 * Under a need (ADR-127): while step 2 waits on its feedback, its route (the chat's card's own choice); otherwise where
 * it stands (`standing`) and the routes card at any time (owner, 2026-12-14), open at once for a need « plus tard »
 * (board 6). Step 1 waiting: a need placed from here is one step 2 no longer routes (the chat's card says so).
 */
function stepBelow(
  need: NeedView,
  n: number,
  stage: StageNote | null,
  standing: ReactNode,
  t: Dictionary,
): ReactNode | undefined {
  if (stage?.stage === "routes") {
    const route = stage.routes.find((r) => r.need === need.id);
    if (!route) return undefined;
    return (
      <RouteChoice
        route={route}
        need={need}
        disabled={false}
        onRoute={(draft) =>
          stage.route(
            { need: need.id, ...draft },
            t.chat.guided.stage.said.route(
              n,
              routeWhere({ to: draft.to, request: draft.request ?? null, kind: draft.kind ?? null }, t.chat.guided),
            ),
          )
        }
      />
    );
  }
  return <PanelRoute need={need} standing={standing} />;
}

/** The panel's head while a step's card waits on this feedback in René's chat: which step, and that it is the same. */
function StageHead({ stage, t }: { stage: StageNote; t: Dictionary }) {
  const w = t.chat.guided.stage;
  return (
    <div className="flex flex-col gap-0.5 rounded-md border border-ai/25 bg-ai-muted px-3 py-2">
      <p className="flex items-center gap-1.5 text-xs font-medium text-ai">
        <ReneIcon aria-hidden className="size-3.5" />
        {w.panelTitle(stage.stage)}
      </p>
      <p className="text-xs text-muted-foreground">{w.panelHint[stage.stage]}</p>
    </div>
  );
}

/**
 * One need, as the panel shows it and René's chat card of the two-step analysis too (ADR-127: one need component,
 * one state, two places). `answers`: the one-click answers of a step in course (`analysis-steps/need-answers.tsx`),
 * beside the panel's own edits, or alone in the chat's card (its words are edited in the panel only).
 */
export function NeedCard({
  need,
  i,
  siblings,
  flagged,
  title,
  reveal,
  linked,
  onLink,
  onQuote,
  backlog,
  locale,
  t,
  answers,
  below,
}: {
  need: NeedView;
  i: number;
  /** The feedback's other needs, for the need's « ⋯ »; null: no edit now (the reading is being revealed). */
  siblings: readonly { need: NeedView; n: number }[] | null;
  flagged: boolean;
  /** The request's title as the detail knows it, while the catalogue loads. */
  title: string | null;
  reveal: Revealed | null;
  linked: boolean;
  onLink: (linked: boolean) => void;
  /** Shows its quote in the message; none: the quote is not linked (the chat's card). */
  onQuote?: () => void;
  backlog: FluxBacklog | undefined;
  locale: Locale;
  t: Dictionary;
  answers?: ReactNode;
  /** Under the need, in place of its request's stance: a step's route for it (the two-step analysis). */
  below?: ReactNode;
}) {
  const ft = t.feedback;
  const [allQuotes, setAllQuotes] = useState(false);
  const [first, ...more] = flagged ? [] : need.quotes;
  const reached = (key: string) => reveal === null || reveal.reached.has(key);
  const shown = (key: string) => reveal?.shown.get(key);
  // Being written: from its statement's first letter until its route shows.
  const writing = reveal !== null && reveal.reached.has(statementField(i)) && !reveal.reached.has(routeField(i));
  const name = t.changes.po.need.name(i + 1, formatKey("feedback", need.feedback_id));
  const reword = useNeedReword({ need, name, t });
  // R7 (board 2, A): René at work on this need now (judging it, placing it): his step takes the route's place.
  const work = useReneOn("need", need.id);
  const where = (
    <>
      {need.resolution && <Tag>{ft.resolutions[need.resolution]}</Tag>}
      {need.request_id !== null && (
        <PanelChip type="request" id={need.request_id} fallback={title} className="max-w-full min-w-0 shrink" />
      )}
    </>
  );
  return (
    <EvidenceItem
      n={i + 1}
      lang="fr"
      statement={
        <>
          {statementByPo(need) && <PoMark className="mr-1 -mt-0.5" title={t.ai.rewordedByYou} />}
          {statementByPo(need) ? <NeedWords need={need} /> : <Typed text={need.statement} shown={shown(statementField(i))} />}
        </>
      }
      quote={
        first && (
          <span className="flex flex-col gap-1" lang="fr">
            <span>
              «&nbsp;
              <Typed text={first} shown={shown(quoteField(i))} />
              &nbsp;»
            </span>
            {allQuotes && more.map((quote) => <span key={quote}>«&nbsp;{quote}&nbsp;»</span>)}
          </span>
        )
      }
      quoteNote={flagged ? ft.readingBlock.quoteFlagged : undefined}
      onQuote={first && onQuote ? onQuote : undefined}
      quoteLabel={ft.showQuote}
      where={
        (need.resolution || need.request_id !== null || more.length > 0) && (
          <Reached on={reached(whereField(i))} fading={reveal !== null}>
            {where}
            {more.length > 0 && (
              <button
                type="button"
                aria-expanded={allQuotes}
                onClick={() => setAllQuotes((v) => !v)}
                className="rounded text-[11px] text-muted-foreground outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring/50"
              >
                {allQuotes ? ft.readLess : ft.moreQuotes(more.length)}
              </button>
            )}
          </Reached>
        )
      }
      linked={linked}
      writing={writing}
      onLink={onLink}
      actions={
        (siblings || answers) && (
          <>
            {siblings && reword.button}
            {answers}
            {siblings && <NeedMenu need={need} n={i + 1} name={name} siblings={siblings} t={t} />}
          </>
        )
      }
      statementBlock={reword.editor}
    >
      <Reached on={reached(routeField(i))} fading={reveal !== null}>
        {work?.phase === "start" ? (
          <ReneWorking label={workingLabel(work, t.live)} since={work.since} className="text-xs" />
        ) : (
          (below ?? <NeedRoute need={need} backlog={backlog} locale={locale} t={t} />)
        )}
      </Reached>
    </EvidenceItem>
  );
}

/** A reading from before analysis v2: its needs as René worded them, then the requests the feedback backs. */
function OlderReading({
  feedback: f,
  backlog,
  locale,
  t,
}: {
  feedback: FeedbackDetail;
  backlog: FluxBacklog | undefined;
  locale: Locale;
  t: Dictionary;
}) {
  return (
    <ol className="flex flex-col gap-2">
      {f.needs.map((need, i) => (
        <li key={need}>
          <EvidenceItem n={i + 1} lang="fr" statement={need} />
        </li>
      ))}
      {f.requests.map((request) => (
        <li key={request.id} className="flex flex-col gap-1 pl-7 text-xs text-muted-foreground">
          <PanelChip type="request" id={request.id} fallback={request.title} className="w-fit" />
          <RequestRoute id={request.id} backlog={backlog} locale={locale} t={t} />
        </li>
      ))}
    </ol>
  );
}

/** A text being typed: what is reached, then the rest in its place under the shimmer (`.typing-rest`). */
function Typed({ text, shown }: { text: string; shown: number | undefined }) {
  if (shown === undefined || shown >= text.length) return <>{text}</>;
  return (
    <>
      {text.slice(0, shown)}
      <span aria-hidden className="typing-rest">
        {text.slice(shown)}
      </span>
    </>
  );
}

/** What is not text (tags, chips, route lines): its place under the shimmer until reached, then it fades in. */
function Reached({ on, fading, children }: { on: boolean; fading: boolean; children: ReactNode }) {
  if (!on) return <div className="typing-unit flex w-fit min-w-0 flex-wrap items-center gap-1.5">{children}</div>;
  return <div className={cn("contents", fading && "[&>*]:animate-in [&>*]:fade-in-0 [&>*]:duration-150")}>{children}</div>;
}
