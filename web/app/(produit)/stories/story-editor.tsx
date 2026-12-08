"use client";

import { useState, type ReactNode } from "react";
import { useMutation } from "@tanstack/react-query";
import { Check, ExternalLink, Plus, RotateCcw, X } from "lucide-react";
import { ObjectKey } from "@/components/object-key";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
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
import { AiChip } from "../_components/ai";
import { ErrorNote } from "../_components/error-note";
import { PanelLink } from "../_components/feedback-sheet";
import { StoryChain } from "../_components/story-detail";
import { TitledKey } from "../_components/titled-key";
import { StoryChecks } from "./story-checks";
import { WorkingNote } from "./working-note";

type ListField = "out_of_scope" | "dependencies" | "open_questions";
const LIST_FIELDS: readonly ListField[] = ["out_of_scope", "dependencies", "open_questions"];

/**
 * The open story (T7.0, T7.3): the words the PO edits on the left, the agent's checks (INVEST, estimate, evidence)
 * on the right, then the decision: approve (the only path to Plane), regenerate or reject. Persona and evidence are
 * shown, never edited. Remount it (`key`) when the server answers a new version: the PO's working copy restarts.
 */
export function StoryEditor({
  view,
  outcome,
  onAnswer,
  t,
}: {
  view: StoryView;
  outcome: StoryOutcome | null;
  onAnswer: (answer: StoryOutcome, requestId: number) => void;
  t: Dictionary;
}) {
  const s = t.stories;
  const [edits, setEdits] = useState<UserStory>(view.story);
  const resume = useMutation({
    mutationFn: ({ action, story }: { action: StoryAction; story?: UserStory }) =>
      api.resumeStory(view.story_id, action, story),
    onSuccess: (answer) => onAnswer(answer, view.request_id),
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
    <section className="flex flex-col gap-4" aria-labelledby="open-story">
      <StoryChain view={view} />
      <div className="flex flex-wrap items-center gap-3">
        <h2 id="open-story" className="text-lg font-semibold">
          {s.heading} <ObjectKey type="story" id={view.story_id} />
        </h2>
        <Badge variant={view.status === "rejected" ? "destructive" : view.waiting ? "outline" : "secondary"}>
          {s.statuses[view.status]}
        </Badge>
        <PanelLink
          to={{ kind: "request", id: view.request_id }}
          className="rounded text-sm text-muted-foreground underline-offset-4 outline-none hover:text-foreground hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
        >
          {s.request} <TitledKey type="request" id={view.request_id} />
        </PanelLink>
        {view.waiting && changed && <span className="text-xs text-warn">{s.edited}</span>}
      </div>

      <Outcome view={view} outcome={outcome} t={t} />

      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_22rem] xl:grid-cols-[minmax(0,1fr)_26rem]">
        <div className="flex min-w-0 flex-col gap-5 rounded-xl border bg-background p-5">
          {/* The words are the model's until the PO edits them: its chip, then the PO's own mark. */}
          <p className="-mb-1 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
            <AiChip by={view.generated_by} showRun />
            {view.waiting && (changed ? <span className="text-warn">{s.edited}</span> : t.ai.draft)}
          </p>
          <Field label={s.fields.title}>
            <Input value={edits.title} onChange={(e) => set("title", e.target.value)} disabled={!editable} lang="fr" />
          </Field>
          <div className="grid gap-3 md:grid-cols-3">
            <Field label={s.fields.as_a}>
              <Textarea
                value={edits.as_a}
                onChange={(e) => set("as_a", e.target.value)}
                disabled={!editable}
                lang="fr"
              />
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
            <p className="text-xs text-muted-foreground">{s.readOnly}</p>
          </dl>

          {resume.isError && (
            <ErrorNote
              error={resume.error}
              byStatus={{ 404: s.errors.notFound, 409: s.errors.conflict, 422: s.errors.invalid }}
            />
          )}
          {resume.isPending && resume.variables?.action === "regenerate" && <WorkingNote kind="regenerate" />}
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
        </div>

        <StoryChecks view={view} edited={view.waiting && changed} t={t} />
      </div>
    </section>
  );
}

/** What happened to a decided story: the Plane ref and the export after approval, or the rejection. */
function Outcome({ view, outcome, t }: { view: StoryView; outcome: StoryOutcome | null; t: Dictionary }) {
  const s = t.stories;
  if (view.waiting) return null;
  if (view.status === "rejected") return <p className="text-sm text-muted-foreground">{s.rejected}</p>;
  // The readable ref (CAD-185) comes with the story (read from Plane's snapshot) or with the approval's answer; Plane's
  // internal id only while neither knows it yet (a push of the last minute, Plane unreachable).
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
