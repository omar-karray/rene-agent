"use client";

import { useState, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, FolderOpen, Plus, RotateCcw, Sparkles, X } from "lucide-react";
import { useT } from "@/components/locale";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/lib/api";
import type { Dictionary } from "@/lib/i18n/fr";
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
import { cn } from "@/lib/utils";
import { ErrorNote } from "../_components/error-note";

type ListField = "out_of_scope" | "dependencies" | "open_questions";
const LIST_FIELDS: readonly ListField[] = ["out_of_scope", "dependencies", "open_questions"];

/**
 * User stories, bare (T7.0): pick a request, draft (one model call), edit the words, then approve (the only path to
 * Plane), regenerate or reject. A story can be reopened by its number.
 */
export function StoryEditor() {
  const t = useT();
  const queryClient = useQueryClient();
  const [storyId, setStoryId] = useState<number | null>(null);
  // Plane's readable ref and the export key come with the decision's answer only (`GET /stories/{id}` has neither).
  const [outcome, setOutcome] = useState<StoryOutcome | null>(null);

  const show = (answer: StoryOutcome) => {
    queryClient.setQueryData<StoryView>(["story", answer.story_id], answer);
    setOutcome(answer);
    setStoryId(answer.story_id);
  };
  const story = useQuery({
    queryKey: ["story", storyId],
    queryFn: () => api.story(storyId as number),
    enabled: storyId !== null,
    retry: false,
  });

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-1">
        <h1 className="text-2xl font-semibold tracking-tight">{t.screens.stories.label}</h1>
        <p className="max-w-4xl text-muted-foreground">{t.stories.subtitle}</p>
      </div>
      <div className="grid gap-4 lg:grid-cols-[2fr_1fr]">
        <DraftPanel t={t} onDrafted={show} />
        <OpenPanel t={t} onOpen={(id) => setStoryId(id)} />
      </div>
      {storyId !== null &&
        (story.isPending ? (
          <p className="text-sm text-muted-foreground">{t.common.loading}</p>
        ) : story.isError ? (
          <ErrorNote error={story.error} byStatus={{ 404: t.stories.errors.notFound }} />
        ) : (
          <StoryForm
            // A new answer from the server (a new draft, a decision) resets the PO's working copy.
            key={`${story.data.story_id}:${story.data.status}:${JSON.stringify(story.data.story)}`}
            view={story.data}
            outcome={outcome?.story_id === story.data.story_id ? outcome : null}
            onAnswer={show}
            t={t}
          />
        ))}
    </div>
  );
}

function DraftPanel({ t, onDrafted }: { t: Dictionary; onDrafted: (answer: StoryOutcome) => void }) {
  const s = t.stories;
  const features = useQuery({ queryKey: ["features"], queryFn: api.features });
  const [picked, setPicked] = useState<string>("");
  const draft = useMutation({ mutationFn: api.draftStory, onSuccess: onDrafted });
  const feature = features.data?.find((f) => String(f.id) === picked);

  return (
    <section className="flex flex-col gap-3 rounded-xl border bg-background p-4">
      <label className="flex flex-col gap-1 text-sm">
        <span className="text-muted-foreground">{s.pick}</span>
        <Select value={picked} onValueChange={setPicked} disabled={!features.data}>
          <SelectTrigger className="w-full">
            <SelectValue placeholder={features.isPending ? t.common.loading : s.pickPlaceholder} />
          </SelectTrigger>
          <SelectContent>
            {features.data?.map((f) => (
              // The stories graph refuses a bug (422): listed, not draftable.
              <SelectItem key={f.id} value={String(f.id)} disabled={f.kind === "bug"}>
                <span lang="fr">{f.title}</span>
                {f.kind === "bug" && <span className="text-muted-foreground"> ({s.bugOption})</span>}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </label>
      {features.isError && <ErrorNote error={features.error} />}
      {feature && (
        <p className="text-sm text-muted-foreground">
          <span lang="fr">{feature.description}</span> · {s.evidence(feature.evidence_count)}
          {feature.matched_ref && ` · ${t.ranking.matched(feature.matched_ref)}`}
        </p>
      )}
      <div className="flex flex-wrap items-center gap-3">
        <Button onClick={() => feature && draft.mutate(feature.id)} disabled={!feature || draft.isPending}>
          <Sparkles className={cn(draft.isPending && "animate-pulse")} />
          {draft.isPending ? s.drafting : s.draft}
        </Button>
        <p className="text-xs text-muted-foreground">{s.draftHint}</p>
      </div>
      {draft.isError && (
        <ErrorNote error={draft.error} byStatus={{ 404: s.errors.draftNotFound, 422: s.errors.draftBug }} />
      )}
    </section>
  );
}

function OpenPanel({ t, onOpen }: { t: Dictionary; onOpen: (id: number) => void }) {
  const [value, setValue] = useState("");
  const id = Number(value);
  const valid = Number.isInteger(id) && id > 0;
  return (
    <form
      className="flex flex-col gap-3 rounded-xl border bg-background p-4"
      onSubmit={(e) => {
        e.preventDefault();
        if (valid) onOpen(id);
      }}
    >
      <label className="flex flex-col gap-1 text-sm">
        <span className="text-muted-foreground">{t.stories.open}</span>
        <Input inputMode="numeric" value={value} onChange={(e) => setValue(e.target.value.trim())} />
      </label>
      <div>
        <Button type="submit" variant="outline" disabled={!valid}>
          <FolderOpen />
          {t.stories.openButton}
        </Button>
      </div>
    </form>
  );
}

/** The story as the PO edits it: the words only. Persona and evidence are shown, never edited. */
function StoryForm({
  view,
  outcome,
  onAnswer,
  t,
}: {
  view: StoryView;
  outcome: StoryOutcome | null;
  onAnswer: (answer: StoryOutcome) => void;
  t: Dictionary;
}) {
  const s = t.stories;
  const [edits, setEdits] = useState<UserStory>(view.story);
  const resume = useMutation({
    mutationFn: ({ action, story }: { action: StoryAction; story?: UserStory }) =>
      api.resumeStory(view.story_id, action, story),
    onSuccess: onAnswer,
  });
  const editable = view.waiting && !resume.isPending;
  const cleaned = clean(edits);
  const changed = JSON.stringify(cleaned) !== JSON.stringify(view.story);

  const set = <K extends keyof UserStory>(field: K, value: UserStory[K]) => setEdits((e) => ({ ...e, [field]: value }));
  const setCriterion = (i: number, part: keyof Criterion, value: string) =>
    set(
      "acceptance_criteria",
      edits.acceptance_criteria.map((c, j) => (j === i ? { ...c, [part]: value } : c)),
    );
  const decide = (action: StoryAction) =>
    resume.mutate(action === "approve" && changed ? { action, story: cleaned } : { action });

  return (
    <section className="flex flex-col gap-5 rounded-xl border bg-background p-5">
      <div className="flex flex-wrap items-center gap-3">
        <h2 className="text-lg font-semibold">{s.heading(view.story_id)}</h2>
        <Badge variant={view.status === "rejected" ? "destructive" : view.waiting ? "outline" : "secondary"}>
          {s.statuses[view.status]}
        </Badge>
        {view.waiting && changed && <span className="text-xs text-amber-700">{s.edited}</span>}
      </div>

      <Outcome view={view} outcome={outcome} t={t} />

      <Field label={s.fields.title}>
        <Input value={edits.title} onChange={(e) => set("title", e.target.value)} disabled={!editable} lang="fr" />
      </Field>
      <div className="grid gap-3 md:grid-cols-3">
        <Field label={s.fields.as_a}>
          <Textarea value={edits.as_a} onChange={(e) => set("as_a", e.target.value)} disabled={!editable} lang="fr" />
        </Field>
        <Field label={s.fields.i_want}>
          <Textarea
            value={edits.i_want}
            onChange={(e) => set("i_want", e.target.value)}
            disabled={!editable}
            lang="fr"
          />
        </Field>
        <Field label={s.fields.so_that}>
          <Textarea
            value={edits.so_that}
            onChange={(e) => set("so_that", e.target.value)}
            disabled={!editable}
            lang="fr"
          />
        </Field>
      </div>

      <div className="flex flex-col gap-2">
        <h3 className="text-sm font-medium">
          {s.fields.criteria}{" "}
          <span className="text-xs font-normal text-muted-foreground">
            {s.criteriaBounds(MIN_CRITERIA, MAX_CRITERIA)}
          </span>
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
                    onClick={() =>
                      set(
                        "acceptance_criteria",
                        edits.acceptance_criteria.filter((_, j) => j !== i),
                      )
                    }
                  >
                    <X />
                    {s.remove}
                  </Button>
                )}
              </div>
              <div className="grid gap-2 md:grid-cols-3">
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
              onClick={() =>
                set("acceptance_criteria", [...edits.acceptance_criteria, { given: "", when: "", then: "" }])
              }
            >
              <Plus />
              {s.addCriterion}
            </Button>
          </div>
        )}
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        {LIST_FIELDS.map((field) => (
          <ListEditor
            key={field}
            label={s.fields[field]}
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
        <div className="flex flex-wrap gap-2">
          <dt className="text-muted-foreground">{s.fields.evidence}</dt>
          <dd>{view.story.evidence_ids.map((id) => `#${id}`).join(", ")}</dd>
        </div>
        <p className="text-xs text-muted-foreground">{s.readOnly}</p>
      </dl>

      {resume.isError && (
        <ErrorNote
          error={resume.error}
          byStatus={{ 404: s.errors.notFound, 409: s.errors.conflict, 422: s.errors.invalid }}
        />
      )}
      {view.waiting && (
        <div className="flex flex-wrap gap-2">
          <Button onClick={() => decide("approve")} disabled={resume.isPending}>
            <Check />
            {resume.isPending && resume.variables?.action === "approve" ? s.working.approve : s.actions.approve}
          </Button>
          <Button variant="outline" onClick={() => decide("regenerate")} disabled={resume.isPending}>
            <RotateCcw />
            {resume.isPending && resume.variables?.action === "regenerate"
              ? s.working.regenerate
              : s.actions.regenerate}
          </Button>
          <Button variant="destructive" onClick={() => decide("reject")} disabled={resume.isPending}>
            <X />
            {resume.isPending && resume.variables?.action === "reject" ? s.working.reject : s.actions.reject}
          </Button>
        </div>
      )}
    </section>
  );
}

/** What happened to a decided story: the Plane ref and the export after approval, or the rejection. */
function Outcome({ view, outcome, t }: { view: StoryView; outcome: StoryOutcome | null; t: Dictionary }) {
  const s = t.stories;
  if (view.waiting) return null;
  if (view.status === "rejected") return <p className="text-sm text-muted-foreground">{s.rejected}</p>;
  // The readable ref (CAD-185) comes with the approval's answer; a reopened story only has Plane's internal id.
  const ref = outcome?.plane_ref;
  return (
    <div className="flex flex-col gap-1 rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-900">
      {ref ? (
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

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="flex flex-col gap-1 text-sm">
      <span className="text-muted-foreground">{label}</span>
      {children}
    </label>
  );
}

function ListEditor({
  label,
  items,
  onChange,
  editable,
  t,
}: {
  label: string;
  items: string[];
  onChange: (items: string[]) => void;
  editable: boolean;
  t: Dictionary;
}) {
  const s = t.stories;
  return (
    <div className="flex flex-col gap-2">
      <h3 className="text-sm font-medium">{label}</h3>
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
            <Button
              variant="ghost"
              size="icon-sm"
              aria-label={s.remove}
              onClick={() => onChange(items.filter((_, j) => j !== i))}
            >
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
