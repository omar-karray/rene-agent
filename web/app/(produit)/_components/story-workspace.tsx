"use client";

import { useCallback, useEffect, useRef, useState, useSyncExternalStore, type ReactNode } from "react";
import { useMutation, useQueryClient, type QueryClient } from "@tanstack/react-query";
import { Check, ExternalLink, PauseCircle, RotateCcw, Send, Trash2, Undo2 } from "lucide-react";
import { Fold } from "@/components/kit/panel/fold";
import { ReneMark } from "@/components/kit/rene-mark";
import { useLocale } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError, api } from "@/lib/api";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES } from "@/lib/i18n/locale";
import { formatKey } from "@/lib/keys";
import { useStoryDetail } from "@/lib/objects";
import { placeOf } from "@/lib/plan";
import type { StoryAction, StoryOutcome, StoryView } from "@/lib/product";
import { stateOf, storyCommand } from "@/lib/stories";
import { storyByPo } from "@/lib/story-edit";
import { askedNow, subscribeEditAsks, takeEditRequest } from "@/lib/story-editing";
import { cn } from "@/lib/utils";
import { usePlan } from "../priorisation/use-plan";
import { AiChip, PoChip } from "./ai";
import { BacklogKey } from "./backlog-key";
import { ChangeHistory } from "./changes";
import { useChat, useChatSelection } from "./chat/chat-context";
import { ErrorNote } from "./error-note";
import { PanelChip } from "./object-chip";
import { descriptionLines, PlanePreviewCard } from "./plane-preview";
import { focusAsked } from "./edit/in-place";
import { DecisionBar, DeletedLine, MoreChoices, PaneHeader, ReviewMark } from "./review-parts";
import { StoryBasis } from "./story-basis";
import { StoryChecks } from "./story-checks";
import { StoryCriteria, StoryLists, StoryPoints, StorySentence, StoryTitle, type StoryParts } from "./story-fields";
import { WorkingNote } from "./working-note";
import { ReneStrip } from "./live/rene-work";

/*
 * One story, the same component in the Stories reading pane, the side panel and /stories/[id] (design-2/stories/spec.md,
 * board 3). Read first: the title and its meta line (state, request, place in the plan, Plane's key once sent), René's
 * line (his chip, the persona), the story as sentences, the criteria numbered with Given / When / Then, the short lists;
 * then « Contrôles » (the check strip), « Pourquoi » (the evidence), the compact Plane preview, « Détails » folded.
 * Each part is edited in place, the analysis's way (story-fields.tsx, ADR-127 rule 5): its pencil puts the marked edit
 * in its words' place, Enter saves that part; there is no edit mode. The chat card's « Modifier » opens the panel with
 * the focus on the title's pencil (lib/story-editing.ts). The decision bar sits at the foot: « Valider et envoyer dans
 * Plane » is the only path to Plane (rule 4); « Autres choix » holds Régénérer, Laisser de côté, Supprimer (red); the
 * bar waits while a field is open (its words are not saved yet). A failed send offers « Réessayer l'envoi »; a set-aside
 * story « Reprendre » and « Supprimer » (its words and points stay editable); a deleted one « Annuler ». The PO's saved
 * words show on their band, with their « Vous » chip beside René's.
 *
 * `frame`: `pane` (the reading pane, with its own header: copy, « Revoir avec René », the page, close), `panel` (the
 * side panel, whose header says the rest), `page` (the story's page, whose header holds the title).
 *
 * Its data: `["story", id]` (`GET /stories/{id}`). Every call is today's (`resume`, `edit`, `push`, `delete`,
 * `restore`); each answer marks `["story", id]`, `["stories"]`, `["request"]` and `["plan"]` stale. The workspace is
 * not remounted when the words change (an open field keeps the PO's words while René's land elsewhere in the story);
 * it is when the story's state does (a decision, « Régénérer »: the story is written again, an open field closes).
 */

export type ReviewFrame = "pane" | "panel" | "page";

/** What a story's decision changes on screen: the story, the lists, its request's stories and Effort. */
export function invalidateStory(queryClient: QueryClient, storyId: number): Promise<unknown> {
  return Promise.all([
    queryClient.invalidateQueries({ queryKey: ["story", storyId] }),
    queryClient.invalidateQueries({ queryKey: ["stories"] }),
    queryClient.invalidateQueries({ queryKey: ["request"] }),
    queryClient.invalidateQueries({ queryKey: ["plan"] }),
  ]);
}

/** The story by id, loaded, then its workspace; remounted when the server answers a new version. */
export function StoryWorkspaceById({
  id,
  frame = "page",
  onClose,
}: {
  id: number;
  frame?: ReviewFrame;
  /** The board's side sheet: its close button. */
  onClose?: () => void;
}) {
  const t = DICTIONARIES[useLocale()];
  const story = useStoryDetail(id);
  // Plane's readable ref and the export key come with a decision's answer only.
  const [outcome, setOutcome] = useState<StoryOutcome | null>(null);
  const key = formatKey("story", id);
  const header =
    frame === "pane" ? (
      <PaneHeader title={t.stories.pane.storyTitle(key)} copyText={key} pageHref={`/stories/${id}`} onClose={onClose} />
    ) : null;
  if (story.isPending) return <ReviewSkeleton header={header} />;
  if (story.isError) {
    return (
      <div className="flex flex-col">
        {header}
        <div className="p-4">
          <ErrorNote error={story.error} byStatus={{ 404: t.stories.errors.notFound }} />
        </div>
      </div>
    );
  }
  return (
    <StoryWorkspace
      key={`${story.data.story_id}:${story.data.status}:${story.data.waiting}:${story.data.push_error ?? ""}`}
      view={story.data}
      outcome={outcome?.story_id === story.data.story_id ? outcome : null}
      onOutcome={setOutcome}
      frame={frame}
      onClose={onClose}
    />
  );
}

/** The pane's own shape while the item loads: its header is real at once (its key is known). */
export function ReviewSkeleton({ header }: { header: ReactNode }) {
  return (
    <div className="flex flex-col" aria-busy>
      {header}
      <div className="flex flex-col gap-5 p-4">
        <Skeleton className="h-6 w-3/4" />
        <div className="flex gap-2">
          <Skeleton className="h-4 w-20" />
          <Skeleton className="h-4 w-44" />
        </div>
        {["w-full", "w-11/12", "w-2/3"].map((w) => (
          <Skeleton key={w} className={`h-4 ${w}`} />
        ))}
        <Skeleton className="h-32 w-full rounded-lg" />
        <Skeleton className="h-24 w-full rounded-lg" />
      </div>
    </div>
  );
}

function StoryWorkspace({
  view,
  outcome,
  onOutcome,
  frame,
  onClose,
}: {
  view: StoryView;
  outcome: StoryOutcome | null;
  onOutcome: (answer: StoryOutcome) => void;
  frame: ReviewFrame;
  onClose?: () => void;
}) {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const s = t.stories;
  const d = s.decision;
  const queryClient = useQueryClient();
  const chat = useChat();
  const key = formatKey("story", view.story_id);
  useChatSelection("story", frame === "pane" ? view.story_id : null); // the reading pane is René's context
  // A set-aside story stays editable (ADR-127): its words and points, never its send.
  const editable = view.waiting || view.status === "set_aside";
  // The fields open now, by part: the decision waits while one is open (its words are not saved yet).
  const [open, setOpen] = useState<ReadonlySet<string>>(new Set());
  const onOpenChange = useCallback((id: string, on: boolean) => {
    setOpen((now) => {
      if (now.has(id) === on) return now;
      const next = new Set(now);
      if (on) next.add(id);
      else next.delete(id);
      return next;
    });
  }, []);
  // The chat card's « Modifier » (lib/story-editing.ts): the focus on the title's pencil, as the panel mounts or while
  // it is already open on this story; the ask is used up.
  const titlePencil = useRef<HTMLButtonElement>(null);
  const asked = useSyncExternalStore(subscribeEditAsks, askedNow, askedNow).has(view.story_id);
  useEffect(() => {
    // Taking the ask re-renders this panel (the ask is gone): the focus waits for the frame, never cancelled by it.
    if (asked && takeEditRequest(view.story_id) && editable) requestAnimationFrame(() => focusAsked(titlePencil.current));
  }, [asked, editable, view.story_id]);

  const settle = (answer: StoryOutcome) => {
    onOutcome(answer);
    return invalidateStory(queryClient, view.story_id);
  };
  const resume = useMutation({
    mutationFn: (action: StoryAction) => api.resumeStory(view.story_id, action),
    onSuccess: settle,
  });
  const push = useMutation({ mutationFn: () => api.pushStory(view.story_id), onSuccess: settle });
  const refresh = () => void invalidateStory(queryClient, view.story_id);
  const remove = useMutation({ mutationFn: () => api.deleteStory(view.story_id), onSuccess: refresh });
  const restore = useMutation({ mutationFn: () => api.restoreStory(view.story_id), onSuccess: refresh });

  const busy = resume.isPending || push.isPending || remove.isPending;
  const held = open.size > 0;
  const state = stateOf({ ...view, push_error: outcome?.push_error ?? view.push_error });
  const deletable = editable;
  const parts: StoryParts = { view, editable, storyKey: key, settle, onOpenChange, t };

  const header =
    frame === "pane" ? (
      <PaneHeader
        title={s.pane.storyTitle(key)}
        copyText={key}
        onReview={chat ? () => chat.ask(storyCommand(key)) : undefined}
        pageHref={`/stories/${view.story_id}`}
        onClose={onClose}
      />
    ) : null;

  if (view.deleted_at) {
    return (
      <div className="flex flex-col">
        {header}
        <DeletedLine
          text={s.deleted.toast(key)}
          onUndo={() => restore.mutate()}
          undoing={restore.isPending}
          error={restore.isError && <ErrorNote error={restore.error} byStatus={{ 404: d.errors.restore, 409: d.errors.restore }} />}
        />
      </div>
    );
  }

  const errors = (
    <>
      {resume.isError && (
        <ErrorNote error={resume.error} byStatus={{ 404: s.errors.notFound, 409: s.errors.conflict, 422: s.errors.invalid }} />
      )}
      {push.isError && (
        <ErrorNote
          error={push.error}
          byStatus={{ 409: s.push.conflict }}
          tone={push.error instanceof ApiError && push.error.status === 409 ? "warn" : undefined}
        />
      )}
      {remove.isError && <ErrorNote error={remove.error} byStatus={{ 409: d.errors.notDeletable }} />}
    </>
  );

  const body = (
    <div className={cn("flex flex-col gap-6", frame !== "page" && "p-4")}>
      <StoryTitle parts={parts} page={frame === "page"} pencilRef={titlePencil} />
      <MetaLine view={view} outcome={outcome} t={t} />
      <ReneLine view={view} t={t} />

      {resume.isPending && resume.variables === "regenerate" && <WorkingNote kind="regenerate" />}
      <Outcome view={view} outcome={outcome} t={t} />

      {state === "drafting" ? (
        <Drafting view={view} t={t} />
      ) : (
        <div className="flex flex-col gap-6">
          <StorySentence parts={parts} />
          <StoryCriteria parts={parts} />
          <StoryPoints parts={parts} />
          <StoryLists parts={parts} />
        </div>
      )}

      {state !== "drafting" && <StoryChecks view={view} t={t} />}
      <StoryBasis view={view} t={t} />
      {view.waiting && view.plane_preview && (
        <PlanePreviewCard
          id={`story-plane-${view.story_id}`}
          preview={view.plane_preview}
          descriptionMeta={s.sections.descriptionMeta(descriptionLines(view.plane_preview.description_html))}
          t={t}
        />
      )}
      <Fold label={s.sections.details} summary={s.sections.detailsMeta}>
        <ChangeHistory target={key} framed={false} quiet />
      </Fold>
      {errors}
    </div>
  );

  const approving = resume.isPending && resume.variables === "approve";
  const off = busy || held;
  const decision = view.waiting ? (
    <DecisionBar note={!held}>
      {held && <p className="line-clamp-2 min-w-0 flex-1 text-xs text-muted-foreground">{s.edit.openNote}</p>}
      <MoreChoices
        disabled={off}
        items={[
          { id: "regenerate", label: s.actions.regenerate, description: d.hints.regenerate, icon: RotateCcw, onSelect: () => resume.mutate("regenerate") },
          { id: "set_aside", label: s.actions.set_aside, description: d.hints.setAside, icon: PauseCircle, onSelect: () => resume.mutate("set_aside") },
          { id: "delete", label: d.delete, description: d.hints.delete, icon: Trash2, danger: true, onSelect: () => remove.mutate() },
        ]}
      />
      <Button size="sm" onClick={() => resume.mutate("approve")} disabled={off}>
        <Check aria-hidden />
        {approving ? s.working.approve : s.actions.approve}
      </Button>
    </DecisionBar>
  ) : state === "push_failed" ? (
    <DecisionBar note={false}>
      <p className="line-clamp-2 min-w-0 flex-1 text-xs text-warn">{d.pushFailedLine}</p>
      <Button size="sm" onClick={() => push.mutate()} disabled={busy}>
        <Send aria-hidden />
        {push.isPending ? s.push.retrying : s.push.retry}
      </Button>
    </DecisionBar>
  ) : state === "set_aside" && deletable ? (
    // Set aside (ADR-127): kept, editable, taken back with « Reprendre »; « Supprimer » stays undoable.
    <DecisionBar note={false}>
      <p className="line-clamp-2 min-w-0 flex-1 text-xs text-muted-foreground">{held ? s.edit.openNote : d.setAsideLine}</p>
      <Button size="sm" variant="ghost" className="text-destructive hover:text-destructive" onClick={() => remove.mutate()} disabled={off}>
        <Trash2 aria-hidden />
        {remove.isPending ? d.deleting : d.delete}
      </Button>
      <Button size="sm" onClick={() => resume.mutate("take_back")} disabled={off}>
        <Undo2 aria-hidden />
        {resume.isPending && resume.variables === "take_back" ? s.working.take_back : s.actions.take_back}
      </Button>
    </DecisionBar>
  ) : null;

  if (frame === "pane") {
    return (
      <section aria-label={s.pane.storyTitle(key)} className="@container/review flex h-full min-h-0 flex-col bg-background">
        {header}
        {/* René at work on this story (R7 board 6b): the panels' strip, under the pane's header. */}
        <ReneStrip kind="story" id={view.story_id} />
        <div className="scroll-thin min-h-0 flex-1 overflow-y-auto">{body}</div>
        {decision}
      </section>
    );
  }
  return (
    <section aria-label={s.pane.storyTitle(key)} className="@container/review flex flex-col">
      {body}
      {decision}
    </section>
  );
}

/** State · request · place in the plan · Plane's key once sent. */
function MetaLine({ view, outcome, t }: { view: StoryView; outcome: StoryOutcome | null; t: Dictionary }) {
  const s = t.stories;
  const plan = usePlan(null);
  const place = view.request_id == null ? null : placeOf(plan.data, view.request_id);
  const ref = view.plane_ref ?? outcome?.plane_ref ?? null;
  const state = stateOf({ ...view, push_error: outcome?.push_error ?? view.push_error });
  return (
    <p className="-mt-3 flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted-foreground">
      <ReviewMark state={state} />
      <span aria-hidden>·</span>
      {view.request_id == null ? (
        <span>{s.noRequest}</span>
      ) : (
        <PanelChip type="request" id={view.request_id} className="max-w-72 min-w-0" />
      )}
      {place?.lane === "feature" && (
        <>
          <span aria-hidden>·</span>
          <span className="font-mono tabular-nums">{s.pane.planPlace(place.item.position)}</span>
        </>
      )}
      {ref && (
        <>
          <span aria-hidden>·</span>
          <BacklogKey refText={ref} url={view.plane_url ?? null} />
        </>
      )}
      {view.parent_story_id != null && (
        <>
          <span aria-hidden>·</span>
          <span>{s.basis.parent}</span>
          <PanelChip type="story" id={view.parent_story_id} className="max-w-56 min-w-0" />
        </>
      )}
    </p>
  );
}

/** René's line: he wrote it (his mark, the run that did), the persona on the right. */
function ReneLine({ view, t }: { view: StoryView; t: Dictionary }) {
  const s = t.stories;
  return (
    <div className="flex min-w-0 flex-wrap items-center gap-2 text-xs text-muted-foreground">
      <span className="inline-flex items-center gap-1.5 text-foreground">
        <ReneMark size={14} />
        {s.pane.draftedBy}
      </span>
      <AiChip by={view.generated_by} showRun />
      {storyByPo(view) && <PoChip />}
      <span className="ml-auto">{s.pane.persona(view.story.persona_id)}</span>
    </div>
  );
}

/** A draft René writes now (or whose run stopped): what he does, how long it takes, the story's shape meanwhile. */
function Drafting({ view, t }: { view: StoryView; t: Dictionary }) {
  const p = t.stories.pane;
  return (
    <div className="flex flex-col gap-3" aria-busy>
      <p className="flex items-center gap-2 text-sm font-medium text-ai">
        <ReneMark size={14} tone="current" motion="working" />
        {p.drafting(view.request_id == null ? "" : formatKey("request", view.request_id))}
      </p>
      <p className="text-xs text-muted-foreground">{p.draftingSteps}</p>
      {["w-full", "w-11/12", "w-4/5", "w-2/3"].map((w) => (
        <Skeleton key={w} className={`h-4 ${w}`} />
      ))}
      <p className="text-xs text-muted-foreground">{p.draftingNote}</p>
    </div>
  );
}

/**
 * What happened to a decided story: the send failed (the decision bar offers « Réessayer l'envoi »), it is in Plane (its
 * key and page, or Plane cannot be read now), or it was set aside. Nothing while it waits.
 */
function Outcome({ view, outcome, t }: { view: StoryView; outcome: StoryOutcome | null; t: Dictionary }) {
  const s = t.stories;
  if (view.waiting || view.status === "draft") return null;
  if (view.status === "set_aside") return <p className="text-sm text-muted-foreground">{s.setAside}</p>;
  const pushError = outcome?.push_error ?? view.push_error;
  if (view.status === "approved" && pushError) {
    return (
      <div role="alert" className="flex flex-col gap-1 rounded-md border border-warn-line bg-warn-subtle px-3 py-2 text-sm text-warn">
        <p>{s.push.failed}</p>
        <p className="text-xs opacity-75" lang="en">
          {t.common.technicalDetail} {pushError}
        </p>
      </div>
    );
  }
  if (view.status === "approved") return <p className="text-sm text-muted-foreground">{s.itemState.approved}</p>;
  // The readable ref (CAD-185) comes with the story (read from Plane's snapshot) or with the approval's answer.
  const ref = view.plane_ref ?? outcome?.plane_ref ?? null;
  const url = view.plane_url ?? null;
  if (!ref) {
    return (
      <div className="flex flex-col gap-1 rounded-md border border-info-line bg-info-subtle px-3 py-2 text-sm text-info">
        <p className="font-medium">{s.sent.lineNoRef}</p>
        {view.plane_issue_id && <p className="text-xs">{s.sent.unreadable}</p>}
        {outcome?.export_key && (
          <p className="text-xs">
            {s.exportKey} <code>{outcome.export_key}</code>
          </p>
        )}
      </div>
    );
  }
  return (
    <div className="flex flex-wrap items-center gap-2 rounded-md border border-ok-line bg-ok-subtle px-3 py-2 text-sm text-ok">
      <p className="font-medium">{s.sent.line(ref)}</p>
      {url && (
        <a
          href={url}
          target="_blank"
          rel="noreferrer"
          className="ml-auto inline-flex items-center gap-1 rounded text-xs underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
        >
          {s.sent.openPlane}
          <ExternalLink className="size-3.5" aria-hidden />
        </a>
      )}
      {outcome?.export_key && (
        <p className="w-full text-xs">
          {s.exportKey} <code>{outcome.export_key}</code>
        </p>
      )}
    </div>
  );
}
