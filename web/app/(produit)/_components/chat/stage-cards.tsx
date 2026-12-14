"use client";

import type { ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { Ban, BookOpen, Check, Clock, CornerUpLeft, Sparkles } from "lucide-react";
import { ActionRow, type CardAction, type MenuAction } from "@/components/kit/card/action-row";
import { CardFrame } from "@/components/kit/card/card-frame";
import { InfoChip } from "@/components/kit/info-chip";
import { useLocale, useT } from "@/components/locale";
import { ObjectKey } from "@/components/object-key";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import {
  finalRoute,
  movedSince,
  routedCounts,
  routeWhere,
  type GuidedButton,
  type NeedRoute,
  type Routed,
  type StageCard,
} from "@/lib/guided";
import { formatKey } from "@/lib/keys";
import type { FeedbackDetail, NeedView } from "@/lib/product";
import { cn } from "@/lib/utils";
import { statementByPo } from "@/lib/written-by";
import { AiText, PoMark } from "../ai";
import { NeedAnswers } from "../analysis-steps/need-answers";
import { draftOf, RoutePicker, type RouteDraft } from "../analysis-steps/route-picker";
import { useStageNote } from "../analysis-steps/stage-note";
import { AddNeed } from "../edit/need-edit";
import { NeedCard } from "../feedback-reading";
import { PanelChip } from "../object-chip";

/*
 * The two-step analysis in René's chat (ADR-127; the analysis-flow boards 3, 4 and 5, pick A each): one card per step
 * of a feedback, the same need component as the panel (`NeedCard`), one state in both places.
 *
 * - Step 1, the needs: each need with its one-click answers (judge it otherwise, make it a bug or a feature, remove it;
 *   its words are edited in the panel only), « Ajouter un besoin » at the foot, then « Valider les besoins »,
 *   « Plus tard » and « Autres choix » (« Réanalyser », « Sortir le retour de l'analyse »).
 * - Step 2, where each need goes: René's route on top, the PO's choice of four (`RoutePicker`), then
 *   « Valider les n » and « Plus tard ». A choice is a turn of the thread, sent at once. The card holds René's
 *   proposal (the session's routes, read live); where each need stands is the panel's read (`["feedback", id]`): a
 *   need placed or set aside « sans suite » since (on a page, by anyone) says where it is and offers no choice.
 * - Once a step is behind, its card folds to its head: « Besoins de FB-931 validés », then « Analyse de FB-931
 *   terminée » with a line per need. An older card of the thread folds to its head too: the latest one answers.
 *
 * Every answer goes as a guided button (`OnGuided`): code moves the session, never the model.
 */

type OnGuided = (button: GuidedButton | null, said: string) => Promise<void>;

/** The feedback a step's card is about, as the panel reads it (the same query, the same state). */
function useFeedback(feedbackId: number) {
  return useQuery({ queryKey: ["feedback", feedbackId], queryFn: () => api.feedback(feedbackId) });
}

/** The card's head: its title and chip on the first line, the feedback's key and what it is under. */
function Head({ title, sub, chip, feedbackId, muted = false }: { title: string; sub: ReactNode; chip: string; feedbackId: number; muted?: boolean }) {
  return (
    <>
      <div className="flex min-w-0 flex-col gap-0.5">
        <h3 className={cn("font-semibold", muted && "text-muted-foreground")}>{title}</h3>
        <p className="text-xs text-muted-foreground">
          <ObjectKey type="feedback" id={feedbackId} />
          {sub && <> · {sub}</>}
        </p>
      </div>
      <InfoChip className="shrink-0">{chip}</InfoChip>
    </>
  );
}

/** The step's card waiting on its feedback: the needs (step 1) or their routes (step 2). `live`: it answers. */
export function StageCardView({
  card,
  live,
  onGuided,
  disabled,
  steps,
}: {
  card: StageCard;
  live: boolean;
  onGuided?: OnGuided;
  disabled: boolean;
  /** The step bar, under the card. */
  steps?: ReactNode;
}) {
  const t = useT();
  const w = t.chat.guided.stage;
  const feedback = useFeedback(card.feedbackId);
  // René's proposal as the session holds it now (a route the PO chose in the panel shows here at once)
  const note = useStageNote(card.feedbackId);
  const f = feedback.data;
  const stage = card.kind;
  const sub = [f?.account?.name, w.stepOf[stage]].filter(Boolean).join(" · ");
  const head = <Head title={w.waiting} sub={sub} chip={w.chip.waiting} feedbackId={card.feedbackId} muted={!live} />;
  if (!live || !onGuided) {
    return (
      <div className="flex flex-col gap-2">
        <CardFrame look="raised" head={head} />
        {steps}
      </div>
    );
  }
  const on = { feedback_id: card.feedbackId, stage };
  return (
    <div className="flex flex-col gap-2">
      {card.kind === "needs" ? (
        <NeedsCard feedback={f} head={head} on={on} onGuided={onGuided} disabled={disabled} />
      ) : (
        <RoutesCard
          feedback={f}
          routes={note?.stage === "routes" ? note.routes : card.kind === "routes" ? card.routes : []}
          head={head}
          on={on}
          onGuided={onGuided}
          disabled={disabled}
        />
      )}
      {steps}
    </div>
  );
}

type On = { feedback_id: number; stage: StageCard["kind"] };

function NeedsCard({
  feedback: f,
  head,
  on,
  onGuided,
  disabled,
}: {
  feedback: FeedbackDetail | undefined;
  head: ReactNode;
  on: On;
  onGuided: OnGuided;
  disabled: boolean;
}) {
  const t = useT();
  const locale = useLocale();
  const w = t.chat.guided.stage;
  const note = useStageNote(on.feedback_id);
  const needs = f?.reading?.needs ?? [];
  const press = (action: GuidedButton["action"], said: string) => void onGuided({ action, ...on }, said);
  const actions: CardAction[] = [
    { id: "validate", label: w.validateNeeds, tone: "primary", onSelect: () => press("validate", w.said.validate) },
    { id: "later", label: w.later, tone: "secondary", onSelect: () => press("later", w.said.later) },
  ];
  const menu: MenuAction[] = [
    { id: "reread", label: w.reread, description: w.hints.reread, icon: Sparkles, onSelect: () => press("reread", w.said.reread) },
    { id: "exclude", label: w.exclude, description: w.hints.exclude, icon: Ban, onSelect: () => press("exclude", w.said.exclude) },
  ];
  return (
    <CardFrame
      look="raised"
      head={head}
      footer={<ActionRow actions={actions} menu={{ label: w.more, items: menu }} disabled={disabled || !f} />}
    >
      <ol className="flex flex-col gap-2">
        {needs.map((need, i) => (
          <li key={need.id}>
            <NeedCard
              need={need}
              i={i}
              siblings={null}
              flagged={(f?.suspicious_instruction ?? false) || need.flagged}
              title={null}
              reveal={null}
              linked={false}
              onLink={() => undefined}
              backlog={undefined}
              locale={locale}
              t={t}
              answers={<NeedAnswers need={need} n={i + 1} stage={note} />}
              below={false}
            />
          </li>
        ))}
      </ol>
      {f && (
        <AddNeed
          feedback={f.id}
          text={f.text}
          kind={f.kind === "bug" ? "bug" : "feature"}
          t={t}
          threadId={note?.threadId ?? null}
          onApplied={(view) => note?.note(view, needs.length + 1, w.said.added)}
        />
      )}
    </CardFrame>
  );
}

function RoutesCard({
  feedback: f,
  routes,
  head,
  on,
  onGuided,
  disabled,
}: {
  feedback: FeedbackDetail | undefined;
  routes: NeedRoute[];
  head: ReactNode;
  on: On;
  onGuided: OnGuided;
  disabled: boolean;
}) {
  const t = useT();
  const locale = useLocale();
  const w = t.chat.guided.stage;
  const needs = f?.reading?.needs ?? [];
  const route = (r: NeedRoute, draft: RouteDraft) =>
    void onGuided(
      { action: "route", ...on, route: { need: r.need, ...draft } },
      w.said.route(r.n, routeWhere({ to: draft.to, request: draft.request ?? null, kind: draft.kind ?? null }, t.chat.guided)),
    );
  // « Valider » applies the routes of the needs still in play: those moved since are left as they are
  const inPlay = f ? routes.filter((r) => movedSince(needs.find((n) => n.id === r.need)) === null).length : routes.length;
  const actions: CardAction[] = [
    {
      id: "validate",
      label: w.validateRoutes(inPlay),
      tone: "primary",
      onSelect: () => void onGuided({ action: "validate", ...on }, w.said.validateRoutes(inPlay)),
    },
    { id: "later", label: w.later, tone: "secondary", onSelect: () => void onGuided({ action: "later", ...on }, w.said.later) },
  ];
  return (
    <CardFrame look="raised" head={head} footer={<ActionRow actions={actions} disabled={disabled || !f} />}>
      <ol className="flex flex-col gap-2">
        {routes.map((r) => {
          const need = needs.find((n) => n.id === r.need);
          if (!need) return null;
          return (
            <li key={r.need}>
              <NeedCard
                need={need}
                i={r.n - 1}
                siblings={null}
                flagged={(f?.suspicious_instruction ?? false) || need.flagged}
                title={null}
                reveal={null}
                linked={false}
                onLink={() => undefined}
                backlog={undefined}
                locale={locale}
                t={t}
                below={<RouteChoice route={r} need={need} disabled={disabled} onRoute={(d) => route(r, d)} />}
              />
            </li>
          );
        })}
      </ol>
    </CardFrame>
  );
}

/**
 * One need's route on the routes card: René's, then the PO's choice; « votre choix » and the way back to his. A need
 * placed or set aside since (`movedSince`, from the need as the database has it) says where it is, with no choice.
 */
export function RouteChoice({
  route,
  need,
  disabled,
  onRoute,
}: {
  route: NeedRoute;
  /** The need as the panel reads it now (`["feedback", id]`). */
  need: NeedView;
  disabled: boolean;
  onRoute: (draft: RouteDraft) => void;
}) {
  const t = useT();
  const w = t.chat.guided.stage;
  const rene = route.suggested;
  const moved = movedSince(need);
  if (moved !== null && moved.to !== "gone") {
    return (
      <p className="flex min-w-0 flex-wrap items-center gap-1.5 pt-1 text-xs text-muted-foreground">
        {moved.to === "request" ? (
          <>
            {w.movedNow.request}
            <PanelChip type="request" id={moved.request} className="max-w-full min-w-0 shrink" />
          </>
        ) : (
          w.movedNow.excluded
        )}
      </p>
    );
  }
  const answered = rene.to === "answered";
  // René's why for his request or his « plus tard »; for a need the documentation answers, grounding's sentence
  const why = answered ? need.reason : (route.why ?? (rene.why ? w.whyAside[rene.why] : null));
  return (
    <div className="flex min-w-0 flex-col gap-2 pt-1">
      {rene.to !== "request" && !answered && (
        <AiText lang="fr" className="text-xs break-words">
          {routeWhere(rene, t.chat.guided)}
          {why ? ` : ${why}` : ""}
        </AiText>
      )}
      <RoutePicker
        id={`route-${route.need}`}
        kind={need.kind}
        statement={need.statement}
        suggested={rene}
        why={rene.to === "request" || answered ? why : null}
        cited={answered ? need.cited : []}
        value={draftOf(finalRoute(route))}
        disabled={disabled}
        onChange={onRoute}
      />
      {route.chosen && (
        <div className="flex items-center gap-2 text-[11px] text-muted-foreground">
          <PoMark />
          {w.yours}
          <Button size="xs" variant="ghost" disabled={disabled} onClick={() => onRoute(draftOf(rene))}>
            <CornerUpLeft aria-hidden />
            {w.backToRene}
          </Button>
        </div>
      )}
    </div>
  );
}

/** Step 1 behind: the card folded to its head (« Besoins de FB-931 validés · 1 reformulé par vous »). */
export function NeedsValidated({ feedbackId }: { feedbackId: number }) {
  const w = useT().chat.guided.stage;
  const f = useFeedback(feedbackId).data;
  const mine = (f?.reading?.needs ?? []).filter((n) => statementByPo(n)).length;
  return (
    <CardFrame
      look="raised"
      head={<Head title={w.validated.title(formatKey("feedback", feedbackId))} sub={w.validated.sub(mine)} chip={w.chip.validated} feedbackId={feedbackId} />}
    />
  );
}

/** The feedback's end (« Valider les n » went through): the folded card and a line per need. */
export function AnalysisEnded({ feedbackId, routed }: { feedbackId: number; routed: Routed[] }) {
  const w = useT().chat.guided.stage;
  const rows = [...routed].sort((a, b) => a.n - b.n);
  return (
    <CardFrame
      look="raised"
      head={
        <Head
          title={w.ended.title(formatKey("feedback", feedbackId))}
          sub={w.ended.sub(routed.length, routedCounts(routed))}
          chip={w.chip.ended}
          feedbackId={feedbackId}
        />
      }
    >
      <ol className="flex flex-col gap-1.5 text-xs">
        {rows.map((r) => (
          <li key={r.need} className="flex min-w-0 flex-wrap items-center gap-1.5">
            <span className="flex size-[18px] shrink-0 items-center justify-center rounded-full bg-muted text-[11px] font-semibold tabular-nums">
              {r.n}
            </span>
            {!r.done ? (
              <span className="text-warn">{w.endRow.moved}</span>
            ) : r.to === "request" || r.to === "new" ? (
              <>
                <Check aria-hidden className="size-3.5 text-muted-foreground" />
                <span>{r.to === "new" ? w.endRow.opens : w.endRow.joins}</span>
                {r.request !== null && <PanelChip type="request" id={r.request} className="max-w-full min-w-0 shrink" />}
              </>
            ) : r.to === "answered" ? (
              <>
                <BookOpen aria-hidden className="size-3.5 text-muted-foreground" />
                <span className="text-muted-foreground">{w.endRow.answered[r.resolution ?? "exists"]}</span>
              </>
            ) : (
              <>
                {r.to === "later" ? <Clock aria-hidden className="size-3.5 text-muted-foreground" /> : <Ban aria-hidden className="size-3.5 text-muted-foreground" />}
                <span className="text-muted-foreground">{r.to === "later" ? w.endRow.later : w.endRow.excluded}</span>
              </>
            )}
          </li>
        ))}
      </ol>
    </CardFrame>
  );
}
