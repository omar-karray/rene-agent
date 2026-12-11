"use client";

import { useState, type ReactNode } from "react";
import { useMutation, useQueryClient, type QueryClient } from "@tanstack/react-query";
import { Check, ExternalLink, Plus, RotateCcw, Send, X } from "lucide-react";
import { useLocale } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { ApiError, api } from "@/lib/api";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES } from "@/lib/i18n/locale";
import { useStoryDetail } from "@/lib/objects";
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
import { editedFields, storyState, type EditableField, type StoryState } from "@/lib/stories";
import { cn } from "@/lib/utils";
import { AiChip } from "./ai";
import { ErrorNote } from "./error-note";
import { PanelLink } from "./feedback-sheet";
import { PlanePreviewCard } from "./plane-preview";
import { SignalBadge, type Signal } from "./status";
import { StoryBasis } from "./story-basis";
import { StoryChecks } from "./story-checks";
import { TitledKey } from "./titled-key";
import { WorkingNote } from "./working-note";

/*
 * One story, whole, with its editor and its decisions (TV.1 review §8.6): the same component on the story's page
 * (/stories/[id]) and in the side panel (`compact`, its fields stacked), so a story opened from René's chat is
 * decided where the PO is. In reading order: its state, the problem it solves and the needs behind it (René's words
 * violet, the customers' quotes neutral, each feedback key opening the evidence panel), the story the PO edits (René's
 * until she changes a field, each changed field marked « modifié »), the checks (INVEST, the estimate), the Plane
 * preview exactly as it will be sent, then approve (the only path to Plane, rule 4), regenerate or reject, one story
 * at a time. An approved story whose push failed shows the error and « Réessayer l'envoi ».
 *
 * Its data: `["story", id]` (`GET /stories/{id}`). A decision or a retried push marks `["story", id]`, `["stories"]`,
 * `["request"]` and `["plan"]` stale (René's chat invalidates the same keys after a draft).
 */

type ListField = "out_of_scope" | "dependencies" | "open_questions";
const LIST_FIELDS: readonly ListField[] = ["out_of_scope", "dependencies", "open_questions"];

const STATE_SIGNAL: Record<StoryState, Signal> = {
  waiting: "attention",
  push_failed: "attention",
  draft: "neutral",
  approved: "ok",
  pushed: "ok",
  rejected: "quiet",
  deleted: "quiet",
};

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
export function StoryWorkspaceById({ id, compact = false }: { id: number; compact?: boolean }) {
  const t = DICTIONARIES[useLocale()];
  const story = useStoryDetail(id);
  // Plane's readable ref and the export key come with a decision's answer only.
  const [outcome, setOutcome] = useState<StoryOutcome | null>(null);
  if (story.isPending) {
    return (
      <div className="flex flex-col gap-3" aria-busy>
        <Skeleton className="h-7 w-64" />
        <Skeleton className="h-96 w-full" />
      </div>
    );
  }
  if (story.isError) return <ErrorNote error={story.error} byStatus={{ 404: t.stories.errors.notFound }} />;
  return (
    <StoryWorkspace
      key={`${story.data.story_id}:${story.data.status}:${story.data.push_error ?? ""}:${JSON.stringify(story.data.story)}`}
      view={story.data}
      outcome={outcome?.story_id === story.data.story_id ? outcome : null}
      onOutcome={setOutcome}
      compact={compact}
    />
  );
}

function StoryWorkspace({
  view,
  outcome,
  onOutcome,
  compact,
}: {
  view: StoryView;
  outcome: StoryOutcome | null;
  onOutcome: (answer: StoryOutcome) => void;
  compact: boolean;
}) {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const s = t.stories;
  const queryClient = useQueryClient();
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
  const push = useMutation({ mutationFn: () => api.pushStory(view.story_id), onSuccess: settle });
  const editable = view.waiting && !resume.isPending;
  const cleaned = clean(edits);
  const edited = view.waiting ? editedFields(view.story, cleaned) : new Set<EditableField>();
  const changed = edited.size > 0;
  const state = storyState({ ...view, push_error: outcome?.push_error ?? view.push_error });

  const set = <K extends keyof UserStory>(field: K, value: UserStory[K]) => setEdits((e) => ({ ...e, [field]: value }));
  const setCriterion = (i: number, part: keyof Criterion, value: string) =>
    set(
      "acceptance_criteria",
      edits.acceptance_criteria.map((c, j) => (j === i ? { ...c, [part]: value } : c)),
    );
  const decide = (action: StoryAction) =>
    resume.mutate(action === "approve" && changed ? { action, story: cleaned } : { action });
  const mark = (field: EditableField) => (edited.has(field) ? s.fieldEdited : null);

  const editor = (
    <div className="flex min-w-0 flex-col gap-5 rounded-xl border bg-background p-5">
      {/* The words are René's until the PO edits them: his chip, then her marks. */}
      <p className="-mb-1 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
        <AiChip by={view.generated_by} showRun />
        {view.waiting && (changed ? <span className="text-warn">{s.edited}</span> : t.ai.draft)}
      </p>
      <Field label={s.fields.title} edited={mark("title")}>
        <Input value={edits.title} onChange={(e) => set("title", e.target.value)} disabled={!editable} lang="fr" />
      </Field>
      <div className={cn("grid gap-3", !compact && "md:grid-cols-3")}>
        {(["as_a", "i_want", "so_that"] as const).map((field) => (
          <Field key={field} label={s.fields[field]} edited={mark(field)}>
            <Textarea value={edits[field]} onChange={(e) => set(field, e.target.value)} disabled={!editable} lang="fr" />
          </Field>
        ))}
      </div>

      <div className="flex flex-col gap-2">
        <h3 className="flex flex-wrap items-baseline gap-2 text-sm font-medium">
          {s.fields.criteria}
          <span className="text-xs font-normal text-muted-foreground">{s.criteriaBounds(MIN_CRITERIA, MAX_CRITERIA)}</span>
          {mark("acceptance_criteria") && <EditedMark text={s.fieldEdited} />}
        </h3>
        <ol className="flex flex-col gap-3">
          {edits.acceptance_criteria.map((c, i) => (
            <li key={i} className="flex flex-col gap-2 rounded-lg border p-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-muted-foreground">{s.criterion(i + 1)}</span>
                {editable && edits.acceptance_criteria.length > MIN_CRITERIA && (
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
              <div className={cn("grid gap-2", !compact && "md:grid-cols-3")}>
                {(["given", "when", "then"] as const).map((part) => (
                  <Field key={part} label={s.fields[part]}>
                    <Textarea
                      value={c[part]}
                      onChange={(e) => setCriterion(i, part, e.target.value)}
                      disabled={!editable}
                      lang="fr"
                    />
                  </Field>
                ))}
              </div>
            </li>
          ))}
        </ol>
        {editable && edits.acceptance_criteria.length < MAX_CRITERIA && (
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

      <div className={cn("grid gap-4", !compact && "md:grid-cols-3")}>
        {LIST_FIELDS.map((field) => (
          <ListEditor
            key={field}
            label={s.fields[field]}
            edited={mark(field)}
            items={edits[field]}
            onChange={(items) => set(field, items)}
            editable={editable}
            t={t}
          />
        ))}
      </div>

      <dl className="flex flex-col gap-1 rounded-lg bg-muted/40 p-3 text-sm">
        <div className="flex gap-2">
          <dt className="text-muted-foreground">{s.fields.persona}</dt>
          <dd className="font-medium">{view.story.persona_id}</dd>
        </div>
        <p className="text-xs text-muted-foreground">{s.readOnly}</p>
      </dl>
    </div>
  );

  const decision = view.waiting && (
    <div className="flex flex-col gap-3">
      {resume.isError && (
        <ErrorNote error={resume.error} byStatus={{ 404: s.errors.notFound, 409: s.errors.conflict, 422: s.errors.invalid }} />
      )}
      {resume.isPending && resume.variables?.action === "regenerate" && <WorkingNote kind="regenerate" />}
      <div className="flex flex-wrap gap-2">
        <Button onClick={() => decide("approve")} disabled={resume.isPending}>
          <Check />
          {resume.isPending && resume.variables?.action === "approve" ? s.working.approve : s.actions.approve}
        </Button>
        <Button variant="outline" onClick={() => decide("regenerate")} disabled={resume.isPending}>
          <RotateCcw />
          {resume.isPending && resume.variables?.action === "regenerate" ? s.working.regenerate : s.actions.regenerate}
        </Button>
        <Button variant="destructive" onClick={() => decide("reject")} disabled={resume.isPending}>
          <X />
          {resume.isPending && resume.variables?.action === "reject" ? s.working.reject : s.actions.reject}
        </Button>
      </div>
    </div>
  );

  const preview = view.waiting && view.plane_preview && <PlanePreviewCard preview={view.plane_preview} t={t} />;
  const checks = <StoryChecks view={view} edited={changed} t={t} />;

  return (
    <section className="flex flex-col gap-4" aria-label={s.heading}>
      <div className="flex flex-wrap items-center gap-2">
        <SignalBadge signal={STATE_SIGNAL[state]}>{s.state[state]}</SignalBadge>
        {view.request_id == null ? (
          <span className="text-sm text-muted-foreground">{s.noRequest}</span>
        ) : (
          <PanelLink
            to={{ kind: "request", id: view.request_id }}
            className="rounded text-sm text-muted-foreground underline-offset-4 outline-none hover:text-foreground hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
          >
            {s.request} <TitledKey type="request" id={view.request_id} />
          </PanelLink>
        )}
        {view.parent_story_id != null && (
          <PanelLink
            to={{ kind: "story", id: view.parent_story_id }}
            className="rounded text-sm text-muted-foreground underline-offset-4 outline-none hover:text-foreground hover:underline"
          >
            {t.stories.basis.parent} <TitledKey type="story" id={view.parent_story_id} />
          </PanelLink>
        )}
      </div>

      <Outcome view={view} outcome={outcome} push={push} t={t} />

      {compact ? (
        <div className="flex flex-col gap-5">
          <StoryBasis view={view} locale={locale} t={t} />
          {editor}
          {checks}
          {preview}
          {decision}
        </div>
      ) : (
        <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_26rem]">
          <div className="flex min-w-0 flex-col gap-5">
            <StoryBasis view={view} locale={locale} t={t} />
            {editor}
            {preview}
            {decision}
          </div>
          {checks}
        </div>
      )}
    </section>
  );
}

/**
 * What happened to a decided story: the push error and « Réessayer l'envoi », the Plane ref after approval, or the
 * rejection. Nothing while it waits.
 */
function Outcome({
  view,
  outcome,
  push,
  t,
}: {
  view: StoryView;
  outcome: StoryOutcome | null;
  push: { mutate: () => void; isPending: boolean; isError: boolean; error: Error | null };
  t: Dictionary;
}) {
  const s = t.stories;
  if (view.waiting) return null;
  if (view.status === "rejected") return <p className="text-sm text-muted-foreground">{s.rejected}</p>;
  const pushError = outcome?.push_error ?? view.push_error;
  if (view.status === "approved" && pushError) {
    return (
      <div role="alert" className="flex flex-col gap-2 rounded-md border border-warn-line bg-warn-subtle px-3 py-2 text-sm text-warn">
        <p>{s.push.failed}</p>
        <p className="text-xs opacity-75" lang="en">
          {t.common.technicalDetail} {pushError}
        </p>
        <div>
          <Button size="sm" variant="outline" onClick={() => push.mutate()} disabled={push.isPending}>
            <Send aria-hidden />
            {push.isPending ? s.push.retrying : s.push.retry}
          </Button>
        </div>
        {push.isError && (
          <ErrorNote
            error={push.error as Error}
            byStatus={{ 409: s.push.conflict }}
            tone={push.error instanceof ApiError && push.error.status === 409 ? "warn" : undefined}
          />
        )}
      </div>
    );
  }
  // The readable ref (CAD-185) comes with the story (read from Plane's snapshot) or with the approval's answer.
  const ref = view.plane_ref ?? outcome?.plane_ref ?? null;
  const url = view.plane_url ?? null;
  return (
    <div className="flex flex-col gap-1 rounded-md border border-ok-line bg-ok-subtle px-3 py-2 text-sm text-ok">
      {ref && url ? (
        <p className="font-medium">
          <a
            href={url}
            target="_blank"
            rel="noreferrer"
            aria-label={t.objects.chain.planeOpen(ref)}
            className="inline-flex items-center gap-1 rounded underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
          >
            {s.pushed(ref)}
            <ExternalLink className="size-3.5" aria-hidden />
          </a>
        </p>
      ) : ref ? (
        <p className="font-medium">{s.pushed(ref)}</p>
      ) : view.plane_issue_id ? (
        <p>{s.pushedId(view.plane_issue_id)}</p>
      ) : (
        <p>{s.notWaiting}</p>
      )}
      {outcome?.export_key && (
        <p className="text-xs">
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
  editable,
  t,
}: {
  label: string;
  edited: string | null;
  items: string[];
  onChange: (items: string[]) => void;
  editable: boolean;
  t: Dictionary;
}) {
  const s = t.stories;
  return (
    <div className="flex flex-col gap-2">
      <h3 className="flex items-center gap-2 text-sm font-medium">
        {label}
        {edited && <EditedMark text={edited} />}
      </h3>
      {items.length === 0 && <p className="text-sm text-muted-foreground">{s.none}</p>}
      {items.map((item, i) => (
        <div key={i} className="flex items-start gap-1">
          <Textarea
            value={item}
            onChange={(e) => onChange(items.map((x, j) => (j === i ? e.target.value : x)))}
            disabled={!editable}
            className="min-h-10"
            lang="fr"
          />
          {editable && (
            <Button variant="ghost" size="icon-sm" aria-label={s.remove} onClick={() => onChange(items.filter((_, j) => j !== i))}>
              <X />
            </Button>
          )}
        </div>
      ))}
      {editable && items.length < MAX_LIST && (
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
