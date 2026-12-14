"use client";

import { useId, useState, type ReactNode } from "react";
import { useMutation, useQueryClient, type QueryClient } from "@tanstack/react-query";
import { Check, ExternalLink, Pencil, Plus, RotateCcw, Send, Trash2, X } from "lucide-react";
import { Fold } from "@/components/kit/panel/fold";
import { ReneMark } from "@/components/kit/rene-mark";
import { useLocale } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { ApiError, api } from "@/lib/api";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES } from "@/lib/i18n/locale";
import { formatKey } from "@/lib/keys";
import { useStoryDetail } from "@/lib/objects";
import { placeOf } from "@/lib/plan";
import {
  MAX_CRITERIA,
  MAX_LIST,
  MIN_CRITERIA,
  type Criterion,
  type StoryAction,
  type StoryOutcome,
  type StoryView,
  type UserStory,
} from "@/lib/product";
import { editedFields, stateOf, storyCommand, type EditableField } from "@/lib/stories";
import { cn } from "@/lib/utils";
import { usePlan } from "../priorisation/use-plan";
import { AiChip, PoMark } from "./ai";
import { titleByPo } from "@/lib/written-by";
import { BacklogKey } from "./backlog-key";
import { ChangeHistory } from "./changes";
import { useChat, useChatSelection } from "./chat/chat-context";
import { ErrorNote } from "./error-note";
import { PanelChip } from "./object-chip";
import { descriptionLines, PlanePreviewCard } from "./plane-preview";
import { DecisionBar, DeletedLine, MoreChoices, PaneHeader, ReviewMark, ReviewSection } from "./review-parts";
import { StoryBasis } from "./story-basis";
import { StoryChecks } from "./story-checks";
import { WorkingNote } from "./working-note";
import { ReneStrip } from "./live/rene-work";

/*
 * One story, the same component in the Stories reading pane, the side panel and /stories/[id] (design-2/stories/spec.md,
 * board 3). Read first: the title and its meta line (state, request, place in the plan, Plane's key once sent), René's
 * line (his chip, the persona), the story as sentences, the criteria numbered with Given / When / Then, the short lists;
 * then « Contrôles » (the check strip), « Pourquoi » (the evidence), the compact Plane preview, « Détails » folded. The
 * decision bar sits at the foot: « Modifier » turns on today's fields (each changed one marked « modifié »),
 * « Enregistrer » keeps the story waiting with the PO's words, « Valider et envoyer dans Plane » is the only path to Plane
 * (rule 4); « Autres choix » holds Régénérer, Rejeter, Supprimer. A failed send offers « Réessayer l'envoi », a rejected
 * story « Supprimer », a deleted one « Annuler ».
 *
 * `frame`: `pane` (the reading pane, with its own header: copy, « Revoir avec René », the page, close), `panel` (the
 * side panel, whose header says the rest), `page` (the story's page, whose header holds the title).
 *
 * Its data: `["story", id]` (`GET /stories/{id}`). Every call is today's (`resume`, `edit`, `push`, `delete`,
 * `restore`); each answer marks `["story", id]`, `["stories"]`, `["request"]` and `["plan"]` stale.
 */

export type ReviewFrame = "pane" | "panel" | "page";

type ListField = "out_of_scope" | "dependencies" | "open_questions";
const LIST_FIELDS: readonly ListField[] = ["out_of_scope", "dependencies", "open_questions"];
const STORY_PARTS = ["as_a", "i_want", "so_that"] as const;
const CRITERION_PARTS = ["given", "when", "then"] as const;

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
      key={`${story.data.story_id}:${story.data.status}:${story.data.push_error ?? ""}:${JSON.stringify(story.data.story)}`}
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
  const [editing, setEditing] = useState(false);
  const [edits, setEdits] = useState<UserStory>(view.story);

  const settle = (answer: StoryOutcome) => {
    onOutcome(answer);
    void invalidateStory(queryClient, view.story_id);
  };
  const resume = useMutation({
    mutationFn: ({ action, story }: { action: StoryAction; story?: UserStory }) =>
      api.resumeStory(view.story_id, action, story),
    onSuccess: settle,
  });
  const save = useMutation({ mutationFn: (story: UserStory) => api.editStory(view.story_id, story), onSuccess: settle });
  const push = useMutation({ mutationFn: () => api.pushStory(view.story_id), onSuccess: settle });
  const refresh = () => void invalidateStory(queryClient, view.story_id);
  const remove = useMutation({ mutationFn: () => api.deleteStory(view.story_id), onSuccess: refresh });
  const restore = useMutation({ mutationFn: () => api.restoreStory(view.story_id), onSuccess: refresh });

  const busy = resume.isPending || save.isPending || push.isPending || remove.isPending;
  const cleaned = clean(edits);
  const edited = view.waiting && editing ? editedFields(view.story, cleaned) : new Set<EditableField>();
  const changed = edited.size > 0;
  const state = stateOf({ ...view, push_error: outcome?.push_error ?? view.push_error });
  const deletable = view.waiting || view.status === "rejected";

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

  const set = <K extends keyof UserStory>(field: K, value: UserStory[K]) => setEdits((e) => ({ ...e, [field]: value }));
  const mark = (field: EditableField) => (edited.has(field) ? s.fieldEdited : null);
  const cancel = () => {
    setEditing(false);
    setEdits(view.story);
  };

  const errors = (
    <>
      {resume.isError && (
        <ErrorNote error={resume.error} byStatus={{ 404: s.errors.notFound, 409: s.errors.conflict, 422: s.errors.invalid }} />
      )}
      {save.isError && (
        <ErrorNote error={save.error} byStatus={{ 404: s.errors.notFound, 409: s.errors.conflict, 422: s.errors.invalid }} />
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
      {frame !== "page" && (
        <h3 className="text-lg leading-[26px] font-semibold" lang="fr">
          {titleByPo(view) && <PoMark className="mr-1.5 -mt-0.5 inline" />}
          {view.story.title}
        </h3>
      )}
      <MetaLine view={view} outcome={outcome} t={t} />
      <ReneLine view={view} t={t} />

      {resume.isPending && resume.variables?.action === "regenerate" && <WorkingNote kind="regenerate" />}
      <Outcome view={view} outcome={outcome} t={t} />

      {state === "drafting" ? (
        <Drafting view={view} t={t} />
      ) : editing ? (
        <Editor edits={edits} edited={edited} set={set} mark={mark} t={t} />
      ) : (
        <StoryText story={view.story} t={t} />
      )}

      {state !== "drafting" && <StoryChecks view={view} edited={changed} t={t} />}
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

  const decision = view.waiting ? (
    editing ? (
      <DecisionBar note={false}>
        <p className="line-clamp-2 min-w-0 flex-1 text-xs text-muted-foreground">{changed ? d.editedNote(edited.size) : d.personaNote}</p>
        <Button size="sm" variant="ghost" onClick={cancel} disabled={busy}>
          {d.cancel}
        </Button>
        <Button size="sm" variant="outline" onClick={() => save.mutate(cleaned)} disabled={busy || !changed}>
          {save.isPending ? d.saving : d.save}
        </Button>
        <Button
          size="sm"
          onClick={() => resume.mutate(changed ? { action: "approve", story: cleaned } : { action: "approve" })}
          disabled={busy}
        >
          <Check aria-hidden />
          {resume.isPending && resume.variables?.action === "approve"
            ? s.working.approve
            : changed
              ? d.approveEdited
              : s.actions.approve}
        </Button>
      </DecisionBar>
    ) : (
      <DecisionBar>
        <MoreChoices
          disabled={busy}
          items={[
            { id: "regenerate", label: s.actions.regenerate, description: d.hints.regenerate, icon: RotateCcw, onSelect: () => resume.mutate({ action: "regenerate" }) },
            { id: "reject", label: s.actions.reject, description: d.hints.reject, icon: X, onSelect: () => resume.mutate({ action: "reject" }) },
            { id: "delete", label: d.delete, description: d.hints.delete, icon: Trash2, onSelect: () => remove.mutate() },
          ]}
        />
        <Button size="sm" variant="outline" onClick={() => setEditing(true)} disabled={busy}>
          <Pencil aria-hidden />
          {d.edit}
        </Button>
        <Button size="sm" onClick={() => resume.mutate({ action: "approve" })} disabled={busy}>
          <Check aria-hidden />
          {resume.isPending && resume.variables?.action === "approve" ? s.working.approve : s.actions.approve}
        </Button>
      </DecisionBar>
    )
  ) : state === "push_failed" ? (
    <DecisionBar note={false}>
      <p className="line-clamp-2 min-w-0 flex-1 text-xs text-warn">{d.pushFailedLine}</p>
      <Button size="sm" onClick={() => push.mutate()} disabled={busy}>
        <Send aria-hidden />
        {push.isPending ? s.push.retrying : s.push.retry}
      </Button>
    </DecisionBar>
  ) : state === "rejected" && deletable ? (
    <DecisionBar note={false}>
      <p className="line-clamp-2 min-w-0 flex-1 text-xs text-muted-foreground">{d.rejectedLine}</p>
      <Button size="sm" variant="outline" onClick={() => remove.mutate()} disabled={busy}>
        <Trash2 aria-hidden />
        {remove.isPending ? d.deleting : d.delete}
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
      <span className="ml-auto">{s.pane.persona(view.story.persona_id)}</span>
    </div>
  );
}

/** The story as sentences (16/26, its labels in a narrow column), its criteria numbered, the short lists if any. */
function StoryText({ story, t }: { story: UserStory; t: Dictionary }) {
  const s = t.stories;
  const id = useId();
  return (
    <div className="flex flex-col gap-6" lang="fr">
      <dl className="grid grid-cols-[5.5rem_minmax(0,1fr)] gap-x-3 gap-y-1.5">
        {STORY_PARTS.map((part) => (
          <div key={part} className="contents">
            <dt className="pt-1 text-xs text-muted-foreground" lang={undefined}>
              {s.fields[part]}
            </dt>
            <dd className="text-base leading-[26px]">{story[part]}</dd>
          </div>
        ))}
      </dl>
      <ReviewSection
        id={`${id}-criteria`}
        title={s.sections.criteria}
        meta={s.sections.criteriaCount(story.acceptance_criteria.length)}
      >
        <ol className="flex flex-col gap-3">
          {story.acceptance_criteria.map((c, i) => (
            <li key={i} className="grid grid-cols-[1.25rem_5.5rem_minmax(0,1fr)] gap-x-2 gap-y-0.5 text-sm">
              <span className="row-span-3 pt-0.5 font-mono text-xs text-muted-foreground tabular-nums">{i + 1}</span>
              {CRITERION_PARTS.map((part) => (
                <div key={part} className="contents">
                  <span className="text-xs leading-5 text-muted-foreground" lang={undefined}>
                    {s.fields[part]}
                  </span>
                  <span>{c[part]}</span>
                </div>
              ))}
            </li>
          ))}
        </ol>
      </ReviewSection>
      {LIST_FIELDS.filter((field) => story[field].length > 0).map((field) => (
        <ReviewSection key={field} id={`${id}-${field}`} title={s.fields[field]}>
          <ul className="flex list-disc flex-col gap-1 pl-5 text-sm">
            {story[field].map((item, i) => (
              <li key={i}>{item}</li>
            ))}
          </ul>
        </ReviewSection>
      ))}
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

/** Today's fields, turned on by « Modifier »: each changed one marked « modifié ». */
function Editor({
  edits,
  edited,
  set,
  mark,
  t,
}: {
  edits: UserStory;
  edited: ReadonlySet<EditableField>;
  set: <K extends keyof UserStory>(field: K, value: UserStory[K]) => void;
  mark: (field: EditableField) => string | null;
  t: Dictionary;
}) {
  const s = t.stories;
  const setCriterion = (i: number, part: keyof Criterion, value: string) =>
    set(
      "acceptance_criteria",
      edits.acceptance_criteria.map((c, j) => (j === i ? { ...c, [part]: value } : c)),
    );
  return (
    <div className="flex min-w-0 flex-col gap-5">
      {edited.size > 0 && <p className="rounded-md bg-warn-subtle px-2 py-1 text-xs text-warn">{s.decision.editedCritique}</p>}
      <Field label={s.fields.title} edited={mark("title")}>
        <Input value={edits.title} onChange={(e) => set("title", e.target.value)} lang="fr" />
      </Field>
      {STORY_PARTS.map((field) => (
        <Field key={field} label={s.fields[field]} edited={mark(field)}>
          <Textarea value={edits[field]} onChange={(e) => set(field, e.target.value)} lang="fr" className="min-h-14" />
        </Field>
      ))}

      <div className="flex flex-col gap-2">
        <h4 className="flex flex-wrap items-baseline gap-2 text-sm font-medium">
          {s.fields.criteria}
          <span className="text-xs font-normal text-muted-foreground">{s.criteriaBounds(MIN_CRITERIA, MAX_CRITERIA)}</span>
          {mark("acceptance_criteria") && <EditedMark text={s.fieldEdited} />}
        </h4>
        <ol className="flex flex-col gap-3">
          {edits.acceptance_criteria.map((c, i) => (
            <li key={i} className="flex flex-col gap-2 rounded-lg border p-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-muted-foreground">{s.criterion(i + 1)}</span>
                {edits.acceptance_criteria.length > MIN_CRITERIA && (
                  <Button
                    variant="ghost"
                    size="xs"
                    onClick={() => set("acceptance_criteria", edits.acceptance_criteria.filter((_, j) => j !== i))}
                  >
                    <X />
                    {s.remove}
                  </Button>
                )}
              </div>
              {CRITERION_PARTS.map((part) => (
                <Field key={part} label={s.fields[part]}>
                  <Textarea value={c[part]} onChange={(e) => setCriterion(i, part, e.target.value)} lang="fr" className="min-h-10" />
                </Field>
              ))}
            </li>
          ))}
        </ol>
        {edits.acceptance_criteria.length < MAX_CRITERIA && (
          <div>
            <Button
              variant="outline"
              size="sm"
              onClick={() => set("acceptance_criteria", [...edits.acceptance_criteria, { given: "", when: "", then: "" }])}
            >
              <Plus />
              {s.addCriterion}
            </Button>
          </div>
        )}
      </div>

      {LIST_FIELDS.map((field) => (
        <ListEditor key={field} label={s.fields[field]} edited={mark(field)} items={edits[field]} onChange={(items) => set(field, items)} t={t} />
      ))}
      <p className="text-xs text-muted-foreground">{s.readOnly}</p>
    </div>
  );
}

/**
 * What happened to a decided story: the send failed (the decision bar offers « Réessayer l'envoi »), it is in Plane (its
 * key and page, or Plane cannot be read now), or it was rejected. Nothing while it waits.
 */
function Outcome({ view, outcome, t }: { view: StoryView; outcome: StoryOutcome | null; t: Dictionary }) {
  const s = t.stories;
  if (view.waiting || view.status === "draft") return null;
  if (view.status === "rejected") return <p className="text-sm text-muted-foreground">{s.rejected}</p>;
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

function EditedMark({ text }: { text: string }) {
  return <span className="rounded bg-warn-subtle px-1 text-[10px] font-medium text-warn">{text}</span>;
}

function Field({ label, edited = null, children }: { label: string; edited?: string | null; children: ReactNode }) {
  return (
    <label className="flex flex-col gap-1 text-sm">
      <span className="flex items-center gap-2 text-muted-foreground">
        {label}
        {edited && <EditedMark text={edited} />}
      </span>
      {children}
    </label>
  );
}

function ListEditor({
  label,
  edited,
  items,
  onChange,
  t,
}: {
  label: string;
  edited: string | null;
  items: string[];
  onChange: (items: string[]) => void;
  t: Dictionary;
}) {
  const s = t.stories;
  return (
    <div className="flex flex-col gap-2">
      <h4 className="flex items-center gap-2 text-sm font-medium">
        {label}
        {edited && <EditedMark text={edited} />}
      </h4>
      {items.length === 0 && <p className="text-sm text-muted-foreground">{s.none}</p>}
      {items.map((item, i) => (
        <div key={i} className="flex items-start gap-1">
          <Textarea
            value={item}
            onChange={(e) => onChange(items.map((x, j) => (j === i ? e.target.value : x)))}
            className="min-h-10"
            lang="fr"
          />
          <Button variant="ghost" size="icon-sm" aria-label={s.remove} onClick={() => onChange(items.filter((_, j) => j !== i))}>
            <X />
          </Button>
        </div>
      ))}
      {items.length < MAX_LIST && (
        <div>
          <Button variant="outline" size="xs" onClick={() => onChange([...items, ""])}>
            <Plus />
            {s.add}
          </Button>
        </div>
      )}
    </div>
  );
}

/** The story as it would be sent: text trimmed, empty list entries dropped (the API refuses neither, but they are noise). */
function clean(story: UserStory): UserStory {
  const trim = (x: string) => x.trim();
  return {
    ...story,
    title: story.title.trim(),
    as_a: story.as_a.trim(),
    i_want: story.i_want.trim(),
    so_that: story.so_that.trim(),
    acceptance_criteria: story.acceptance_criteria.map((c) => ({
      given: c.given.trim(),
      when: c.when.trim(),
      then: c.then.trim(),
    })),
    out_of_scope: story.out_of_scope.map(trim).filter(Boolean),
    dependencies: story.dependencies.map(trim).filter(Boolean),
    open_questions: story.open_questions.map(trim).filter(Boolean),
  };
}
