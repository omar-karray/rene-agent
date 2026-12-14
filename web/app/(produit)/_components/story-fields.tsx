"use client";

import { useId, useMemo, useRef, useState, type KeyboardEvent, type ReactNode, type RefObject } from "react";
import { useMutation } from "@tanstack/react-query";
import { Plus, X } from "lucide-react";
import { MarkedEdit } from "@/components/kit/marked/marked-edit";
import { markedRuns, wordCounts } from "@/components/kit/marked/runs";
import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { api } from "@/lib/api";
import type { Dictionary } from "@/lib/i18n/fr";
import type { Criterion, StoryOutcome, StoryView, UserStory } from "@/lib/product";
import { editedFields } from "@/lib/stories";
import {
  CRITERION_PARTS,
  POINT_SCALE,
  TEXT_LENGTHS,
  canAddCriterion,
  canAddItem,
  canRemoveCriterion,
  criterionBase,
  criterionProblem,
  editBody,
  listItemBase,
  partByPo,
  pointsOf,
  reneStory,
  storyByPo,
  textBase,
  textProblem,
  withCriterion,
  withListItem,
  withText,
  withoutCriterion,
  withoutListItem,
  type FieldProblem,
  type ListField,
  type TextField,
} from "@/lib/story-edit";
import { titleByPo } from "@/lib/written-by";
import { cn } from "@/lib/utils";
import { AiBlock, AiMark, PoMark, PoWords } from "./ai";
import { InPlaceFoot, IN_PLACE_CONTROLS, IN_PLACE_ROW, useInPlace } from "./edit/in-place";
import { PANEL_EDIT } from "./edit/need-edit";
import { ErrorNote } from "./error-note";
import { ReviewSection } from "./review-parts";
import { Num } from "./text";

/*
 * A story read and edited in place, the analysis's way (ADR-127 rule 5, owner 2026-12-14: « I like the analysis way of
 * editing »): each part (the title, the story sentence's three parts, each criterion, each list item, the points) reads
 * as text with its own pencil on hover and on focus (`in-place.tsx`, the need's pencil); the pencil puts the marked edit
 * in that text's place (René's words violet, the PO's on their band, René's removed words struck while open), the rest
 * of the story stays as read. Enter saves that one part, Esc leaves it, the focus comes back to its pencil. A criterion
 * opens its three parts together (Tab between them); « + » after the last criterion or item opens a new one in place;
 * a criterion or an item is removed at once, beside its pencil.
 *
 * Each save sends the story as the server holds it now with that one change (lib/story-edit.ts), through the story's
 * edit (`POST /stories/{id}/resume`, `edit`): a part René rewrote meanwhile elsewhere is kept. Saved, the PO's words
 * show on their band with their mark, René's stay as he wrote them, and the part's label says « modifié ».
 *
 * `editable` false (a story sent to Plane, approved, being drafted): the same text, no pencil.
 */

/** What every part needs: the story, whether it can be edited, how a save lands, the panel's open fields. */
export type StoryParts = {
  view: StoryView;
  editable: boolean;
  storyKey: string;
  /** A save's answer: the workspace keeps it and reads the story again (resolves once read). */
  settle: (answer: StoryOutcome) => Promise<unknown>;
  /** A field opened or closed: the panel holds its decision while one is open. */
  onOpenChange: (id: string, open: boolean) => void;
  t: Dictionary;
};

type EditSent = { story?: UserStory; points?: number };

/** One save of the story's edit, its answer settled before the field closes (no old text between). */
function useStorySave(parts: StoryParts) {
  return useMutation({
    mutationFn: (sent: EditSent) => api.editStory(parts.view.story_id, sent),
    onSuccess: parts.settle,
  });
}

/** The story's words with one change, as a save sends them; null when nothing changed. */
function storyChange(view: StoryView, next: UserStory): EditSent | null {
  const points = pointsOf(view).points;
  return editBody(view.story, next, points, points);
}

function problemText(problem: FieldProblem | null, t: Dictionary): string | null {
  const p = t.changes.po.problems;
  if (problem?.kind === "short") return p.short(problem.min);
  if (problem?.kind === "too_long") return p.too_long(problem.max);
  return null; // empty: « Enregistrer » stays off, nothing to say
}

function SaveError({ error, t }: { error: Error | null; t: Dictionary }) {
  const s = t.stories;
  if (!error) return null;
  return <ErrorNote error={error} byStatus={{ 404: s.errors.notFound, 409: s.errors.conflict, 422: s.errors.invalid }} />;
}

/** The marks of who wrote a part's words: the PO's when theirs. */
function WhoMark({ byPo, t }: { byPo: boolean; t: Dictionary }) {
  return byPo ? <PoMark className="mr-1 -mt-0.5" title={t.ai.rewordedByYou} /> : null;
}

/** A part's words as read: the PO's on their band against René's last ones, his own as they are. */
function Words({ byPo, base, text, t }: { byPo: boolean; base: string; text: string; t: Dictionary }) {
  return (
    <>
      <WhoMark byPo={byPo} t={t} />
      {byPo ? <PoWords base={base} text={text} /> : text}
    </>
  );
}

function EditedMark({ text }: { text: string }) {
  return <span className="rounded bg-warn-subtle px-1 text-[10px] font-medium text-warn">{text}</span>;
}

/** A part as read: its words, its controls at the end of the line (shown on hover and focus). */
function ReadRow({ children, controls, className }: { children: ReactNode; controls?: ReactNode; className?: string }) {
  if (!controls) return <div className={className}>{children}</div>;
  return (
    <div className={cn(IN_PLACE_ROW, "flex min-w-0 items-start gap-2", className)}>
      <div className="min-w-0 flex-1">{children}</div>
      <div data-slot="in-place-controls" className={cn("-my-0.5 -mr-1 flex shrink-0 items-center gap-0.5", IN_PLACE_CONTROLS)}>
        {controls}
      </div>
    </div>
  );
}

/** « Retirer », beside a pencil: applied at once. */
function RemoveButton({ label, onRemove, disabled, t }: { label: string; onRemove: () => void; disabled: boolean; t: Dictionary }) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <Button
          variant="ghost"
          size="icon-xs"
          className="text-muted-foreground hover:text-destructive"
          aria-label={label}
          onClick={onRemove}
          disabled={disabled}
        >
          <X aria-hidden />
        </Button>
      </TooltipTrigger>
      <TooltipContent>{t.stories.remove}</TooltipContent>
    </Tooltip>
  );
}

/** The quiet « + » after the last criterion or item. */
function AddButton({
  label,
  onAdd,
  children,
  ref,
}: {
  label?: string;
  onAdd: () => void;
  children: ReactNode;
  ref?: RefObject<HTMLButtonElement | null>;
}) {
  return (
    <Button
      ref={ref}
      variant="ghost"
      size="xs"
      className="w-fit text-muted-foreground hover:text-foreground"
      aria-label={label}
      onClick={onAdd}
    >
      <Plus aria-hidden />
      {children}
    </Button>
  );
}

/**
 * One text in the marked edit, in its words' place: René's last words for it as the base, its lengths, what the story
 * becomes with the PO's words (`change`). Enter saves (unchanged: leaves), Esc leaves.
 */
function TextEdit({
  parts,
  label,
  base,
  initial,
  byPo,
  lengths,
  change,
  onDone,
  className,
}: {
  parts: StoryParts;
  label: string;
  base: string;
  initial: string;
  byPo: boolean;
  lengths?: { min: number; max: number };
  change: (text: string) => UserStory;
  onDone: () => void;
  className: string;
}) {
  const { t } = parts;
  const m = t.changes.po.marked;
  const e = t.stories.edit;
  const [text, setText] = useState(initial);
  const yours = useMemo(() => wordCounts(markedRuns(base, text)).person, [base, text]);
  const problem = textProblem(text, lengths);
  const save = useStorySave(parts);
  const sent = problem ? null : storyChange(parts.view, change(text));
  const submit = () => {
    if (save.isPending) return;
    if (sent) save.mutate(sent, { onSuccess: onDone });
    else if (!problem) onDone(); // nothing changed: Enter leaves
  };
  return (
    <div {...{ [PANEL_EDIT]: "" }} className="flex min-w-0 flex-col gap-1.5">
      <MarkedEdit
        autoFocus
        lang="fr"
        base={base}
        value={text}
        onChange={setText}
        onSubmit={submit}
        onCancel={onDone}
        label={label}
        words={m}
        describe={(counts) => m.describe(counts, t.ai.label)}
        leading={byPo ? <PoMark title={t.ai.rewordedByYou} /> : <AiMark />}
        invalid={problem?.kind === "short" || problem?.kind === "too_long"}
        className={className}
      />
      <FieldNote problem={problemText(problem, t)} />
      <SaveError error={save.error} t={t} />
      <InPlaceFoot
        onSave={submit}
        onCancel={onDone}
        ready={sent !== null}
        saving={save.isPending}
        yours={yours > 0 ? m.yourWords(yours) : null}
        keys={e.keys}
        words={{ save: t.stories.decision.save, saving: t.stories.decision.saving, cancel: t.stories.decision.cancel }}
      />
    </div>
  );
}

function FieldNote({ problem }: { problem: string | null }) {
  return (
    <div aria-live="polite" className="empty:hidden">
      {problem && <p className="text-xs text-warn">{problem}</p>}
    </div>
  );
}

// ── The title ─────────────────────────────────────────────────────────────────────────────────────────────────

/** The title, its mark (whoever wrote it last), its pencil. `page`: the story's page shows it large, in René's rule. */
export function StoryTitle({ parts, page, pencilRef }: { parts: StoryParts; page: boolean; pencilRef?: RefObject<HTMLButtonElement | null> }) {
  const { view, t } = parts;
  const s = t.stories;
  const field = s.fields.title;
  const edit = useInPlace({
    label: s.edit.pencilLabel(field, parts.storyKey),
    tooltip: s.decision.edit,
    onOpenChange: (open) => parts.onOpenChange("title", open),
    pencilRef,
  });
  const byPo = titleByPo(view) || partByPo(view, "title");
  const look = page ? "text-2xl font-semibold tracking-tight" : "text-lg leading-[26px] font-semibold";
  if (edit.editing) {
    return (
      <TextEdit
        parts={parts}
        label={s.edit.label(field, parts.storyKey)}
        base={textBase(reneStory(view), "title")}
        initial={view.story.title}
        byPo={byPo}
        lengths={TEXT_LENGTHS.title}
        change={(text) => withText(view.story, "title", text)}
        onDone={edit.close}
        className={look}
      />
    );
  }
  const Heading = page ? "h1" : "h3";
  const title = (
    <Heading className={look} lang="fr">
      {byPo && <PoMark className="mr-1.5 -mt-0.5 inline" />}
      {storyByPo(view) ? <PoWords base={reneStory(view).title} text={view.story.title} /> : view.story.title}
    </Heading>
  );
  return (
    <ReadRow controls={parts.editable && edit.button} className={page ? "items-center" : undefined}>
      {page ? <AiBlock>{title}</AiBlock> : title}
    </ReadRow>
  );
}

// ── The story sentence ───────────────────────────────────────────────────────────────────────────────────────

const SENTENCE_PARTS = ["as_a", "i_want", "so_that"] as const;

/** « En tant que / je veux / afin que », its labels in a narrow column, each part with its own pencil. */
export function StorySentence({ parts }: { parts: StoryParts }) {
  const edited = editedFields(reneStory(parts.view), parts.view.story);
  return (
    <dl className="grid grid-cols-[5.5rem_minmax(0,1fr)] gap-x-3 gap-y-1.5" lang="fr">
      {SENTENCE_PARTS.map((part) => (
        <SentencePart key={part} parts={parts} part={part} edited={edited.has(part)} />
      ))}
    </dl>
  );
}

function SentencePart({ parts, part, edited }: { parts: StoryParts; part: TextField; edited: boolean }) {
  const { view, t } = parts;
  const s = t.stories;
  const field = s.fields[part];
  const edit = useInPlace({
    label: s.edit.pencilLabel(field, parts.storyKey),
    tooltip: s.decision.edit,
    onOpenChange: (open) => parts.onOpenChange(part, open),
  });
  const byPo = partByPo(view, part);
  const base = textBase(reneStory(view), part);
  return (
    <div className="contents">
      <dt className="flex flex-col items-start gap-1 pt-1 text-xs text-muted-foreground" lang={undefined}>
        {field}
        {edited && <EditedMark text={s.fieldEdited} />}
      </dt>
      <dd className="min-w-0 text-base leading-[26px]">
        {edit.editing ? (
          <TextEdit
            parts={parts}
            label={s.edit.label(field, parts.storyKey)}
            base={base}
            initial={view.story[part]}
            byPo={byPo}
            lengths={TEXT_LENGTHS[part]}
            change={(text) => withText(view.story, part, text)}
            onDone={edit.close}
            className="text-base leading-[26px]"
          />
        ) : (
          <ReadRow controls={parts.editable && edit.button}>
            <Words byPo={byPo} base={base} text={view.story[part]} t={t} />
          </ReadRow>
        )}
      </dd>
    </div>
  );
}

// ── The criteria ─────────────────────────────────────────────────────────────────────────────────────────────

/** The criteria numbered with Given / When / Then; each with its pencil and « Retirer »; « + » after the last. */
export function StoryCriteria({ parts }: { parts: StoryParts }) {
  const { view, t } = parts;
  const s = t.stories;
  const id = useId();
  const criteria = view.story.acceptance_criteria;
  const plus = useRef<HTMLButtonElement>(null);
  const add = useInPlace({
    label: s.addCriterion,
    tooltip: s.addCriterion,
    onOpenChange: (open) => parts.onOpenChange("criterion:new", open),
    pencilRef: plus,
  });
  const remove = useStorySave(parts);
  const edited = editedFields(reneStory(view), view.story).has("acceptance_criteria");
  return (
    <ReviewSection
      id={`${id}-criteria`}
      title={s.sections.criteria}
      meta={
        <span className="inline-flex items-center gap-1.5">
          {edited && <EditedMark text={s.fieldEdited} />}
          {s.sections.criteriaCount(criteria.length)}
        </span>
      }
    >
      <ol className="flex flex-col gap-3" lang="fr">
        {criteria.map((c, i) => (
          <CriterionRow
            key={i}
            parts={parts}
            index={i}
            criterion={c}
            onRemove={
              parts.editable && canRemoveCriterion(view.story)
                ? () => {
                    const next = withoutCriterion(view.story, i);
                    const sent = next && storyChange(view, next);
                    if (sent) remove.mutate(sent);
                  }
                : undefined
            }
            removing={remove.isPending}
          />
        ))}
        {add.editing && (
          <li className="grid grid-cols-[1.25rem_minmax(0,1fr)] gap-x-2 text-sm">
            <span className="pt-1.5 font-mono text-xs text-muted-foreground tabular-nums">{criteria.length + 1}</span>
            <CriterionEdit parts={parts} index={criteria.length} initial={{ given: "", when: "", then: "" }} onDone={add.close} />
          </li>
        )}
      </ol>
      <SaveError error={remove.error} t={t} />
      {parts.editable && !add.editing && canAddCriterion(view.story) && (
        <AddButton ref={plus} onAdd={add.open}>
          {s.addCriterion}
        </AddButton>
      )}
    </ReviewSection>
  );
}

function CriterionRow({
  parts,
  index,
  criterion,
  onRemove,
  removing,
}: {
  parts: StoryParts;
  index: number;
  criterion: Criterion;
  onRemove?: () => void;
  removing: boolean;
}) {
  const { view, t } = parts;
  const s = t.stories;
  const name = s.criterion(index + 1);
  const edit = useInPlace({
    label: s.edit.pencilLabel(name, parts.storyKey),
    tooltip: s.decision.edit,
    onOpenChange: (open) => parts.onOpenChange(`criterion:${index}`, open),
  });
  const rene = reneStory(view);
  const byPo = storyByPo(view);
  return (
    <li className="grid grid-cols-[1.25rem_minmax(0,1fr)] gap-x-2 text-sm">
      <span className="pt-0.5 font-mono text-xs text-muted-foreground tabular-nums">{index + 1}</span>
      {edit.editing ? (
        <CriterionEdit parts={parts} index={index} initial={criterion} onDone={edit.close} />
      ) : (
        <ReadRow
          controls={
            parts.editable && (
              <>
                {edit.button}
                {onRemove && (
                  <RemoveButton label={s.edit.removeLabel(name, parts.storyKey)} onRemove={onRemove} disabled={removing} t={t} />
                )}
              </>
            )
          }
        >
          <div className="grid grid-cols-[5.5rem_minmax(0,1fr)] gap-x-2 gap-y-0.5">
            {CRITERION_PARTS.map((part) => {
              const base = criterionBase(rene, index, part);
              return (
                <div key={part} className="contents">
                  <span className="text-xs leading-5 text-muted-foreground" lang={undefined}>
                    {s.fields[part]}
                  </span>
                  <span>
                    <Words byPo={byPo && base !== criterion[part]} base={base} text={criterion[part]} t={t} />
                  </span>
                </div>
              );
            })}
          </div>
        </ReadRow>
      )}
    </li>
  );
}

/**
 * A criterion's three parts in the marked edit, in its place: Tab goes from one to the next, Enter in any saves the
 * criterion (`index` = their count: a new one, added at the end), Esc leaves it. The keys said are the need's.
 */
function CriterionEdit({ parts, index, initial, onDone }: { parts: StoryParts; index: number; initial: Criterion; onDone: () => void }) {
  const { view, t } = parts;
  const s = t.stories;
  const m = t.changes.po.marked;
  const [criterion, setCriterion] = useState<Criterion>(initial);
  const rene = reneStory(view);
  const bases = Object.fromEntries(CRITERION_PARTS.map((part) => [part, criterionBase(rene, index, part)])) as Criterion;
  const yours = CRITERION_PARTS.reduce((n, part) => n + wordCounts(markedRuns(bases[part], criterion[part])).person, 0);
  const found = criterionProblem(criterion);
  const said = found && problemText(found.problem, t);
  const save = useStorySave(parts);
  const sent = found ? null : storyChange(view, withCriterion(view.story, index, criterion));
  const submit = () => {
    if (save.isPending) return;
    if (sent) save.mutate(sent, { onSuccess: onDone });
    else if (!found) onDone();
  };
  const name = s.criterion(index + 1);
  return (
    <div {...{ [PANEL_EDIT]: "" }} className="flex min-w-0 flex-col gap-1.5">
      <div className="grid grid-cols-[5.5rem_minmax(0,1fr)] items-start gap-x-2 gap-y-1">
        {CRITERION_PARTS.map((part, p) => {
          const problem = found?.part === part ? found.problem : null;
          return (
            <div key={part} className="contents">
              <span className="pt-1.5 text-xs leading-5 text-muted-foreground">{s.fields[part]}</span>
              <MarkedEdit
                autoFocus={p === 0}
                lang="fr"
                base={bases[part]}
                value={criterion[part]}
                onChange={(value) => setCriterion((c) => ({ ...c, [part]: value }))}
                onSubmit={submit}
                onCancel={onDone}
                label={s.edit.label(`${name}, ${s.fields[part]}`, parts.storyKey)}
                words={m}
                describe={(counts) => m.describe(counts, t.ai.label)}
                leading={bases[part] !== "" && bases[part] === criterion[part] ? <AiMark /> : <PoMark title={t.ai.rewordedByYou} />}
                invalid={problem?.kind === "short" || problem?.kind === "too_long"}
                className="text-sm leading-5"
              />
            </div>
          );
        })}
      </div>
      <FieldNote problem={found && said ? `${s.fields[found.part]} : ${said}` : null} />
      <SaveError error={save.error} t={t} />
      <InPlaceFoot
        onSave={submit}
        onCancel={onDone}
        ready={sent !== null}
        saving={save.isPending}
        yours={yours > 0 ? m.yourWords(yours) : null}
        keys={s.edit.keys}
        words={{ save: s.decision.save, saving: s.decision.saving, cancel: s.decision.cancel }}
      />
    </div>
  );
}

// ── The points ───────────────────────────────────────────────────────────────────────────────────────────────

/**
 * The points: the PO's on the estimate's scale, René's estimate beside them when they differ. Its pencil opens the
 * scale in place; a value saves at once, Esc leaves. Shown while the story can be edited, or while the PO's stand.
 */
export function StoryPoints({ parts }: { parts: StoryParts }) {
  const { view, t } = parts;
  const s = t.stories;
  const e = s.edit;
  const shown = pointsOf(view);
  const edit = useInPlace({
    label: e.pointsLabel,
    tooltip: s.decision.edit,
    onOpenChange: (open) => parts.onOpenChange("points", open),
  });
  const save = useStorySave(parts);
  if (!parts.editable && !shown.byPo) return null;
  const pick = (points: number) => {
    const sent = editBody(view.story, view.story, shown.points, points);
    if (!sent) return edit.close();
    save.mutate(sent, { onSuccess: edit.close });
  };
  const leave = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key !== "Escape") return;
    event.preventDefault();
    event.stopPropagation();
    edit.close();
  };
  const label = <span className="text-[11px] font-medium tracking-wide text-muted-foreground uppercase">{e.points}</span>;
  const estimate =
    shown.rene === null ? (
      <span className="text-xs text-muted-foreground">{e.pointsNone}</span>
    ) : (
      shown.byPo && (
        <span className="text-xs text-muted-foreground">
          <span className="text-ai">{e.pointsByRene(shown.rene)}</span> · {e.pointsRedo}
        </span>
      )
    );
  if (edit.editing) {
    return (
      <div {...{ [PANEL_EDIT]: "" }} className="flex flex-col gap-1.5" onKeyDown={leave}>
        <div className="flex flex-wrap items-center gap-2">
          {label}
          <div role="group" aria-label={e.pointsLabel} className="flex flex-wrap gap-1">
            {POINT_SCALE.map((n) => (
              <Button
                key={n}
                size="xs"
                variant={n === shown.points ? "default" : "outline"}
                autoFocus={n === shown.points || (shown.points === null && n === POINT_SCALE[0])}
                aria-pressed={n === shown.points}
                className={cn("min-w-7 font-mono tabular-nums", n === shown.rene && n !== shown.points && "text-ai")}
                disabled={save.isPending}
                onClick={() => pick(n)}
              >
                {n}
              </Button>
            ))}
          </div>
          {estimate}
        </div>
        <SaveError error={save.error} t={t} />
        <InPlaceFoot
          onCancel={edit.close}
          saving={save.isPending}
          keys={e.pointsKeys}
          words={{ save: s.decision.save, saving: s.decision.saving, cancel: s.decision.cancel }}
        />
      </div>
    );
  }
  return (
    <ReadRow controls={parts.editable && edit.button}>
      <p className="flex flex-wrap items-center gap-2 text-sm">
        {label}
        {shown.points === null ? (
          <span className="text-muted-foreground">—</span>
        ) : (
          <span className="inline-flex items-center">
            {shown.byPo && <PoMark className="mr-1" title={t.ai.changedByYou} />}
            <Num className={cn("font-medium", shown.byPo && "rounded-sm bg-po-subtle px-1")}>{shown.points}</Num>
          </span>
        )}
        {estimate}
      </p>
    </ReadRow>
  );
}

// ── The short lists ──────────────────────────────────────────────────────────────────────────────────────────

const LIST_FIELDS: readonly ListField[] = ["out_of_scope", "dependencies", "open_questions"];

/**
 * « Hors périmètre », « Dépendances », « Questions ouvertes »: each item with its pencil and « Retirer », « + » after
 * the last. An empty list shows only while the story can be edited, as one quiet « + » in a row at the end.
 */
export function StoryLists({ parts }: { parts: StoryParts }) {
  const { view, t } = parts;
  const s = t.stories;
  const [starting, setStarting] = useState<ListField | null>(null);
  const empty = LIST_FIELDS.filter((field) => view.story[field].length === 0 && field !== starting);
  return (
    <>
      {LIST_FIELDS.filter((field) => view.story[field].length > 0 || field === starting).map((field) => (
        <StoryList key={field} parts={parts} field={field} startAdding={field === starting} onAdded={() => setStarting(null)} />
      ))}
      {parts.editable && empty.length > 0 && (
        <div className="-mt-3 flex flex-wrap items-center gap-1">
          {empty.map((field) => (
            <AddButton key={field} label={s.edit.addItemLabel(s.fields[field])} onAdd={() => setStarting(field)}>
              {s.fields[field]}
            </AddButton>
          ))}
        </div>
      )}
    </>
  );
}

function StoryList({
  parts,
  field,
  startAdding,
  onAdded,
}: {
  parts: StoryParts;
  field: ListField;
  /** Opened from the empty lists' row: its new item's field is open at once. */
  startAdding: boolean;
  onAdded: () => void;
}) {
  const { view, t } = parts;
  const s = t.stories;
  const id = useId();
  const items = view.story[field];
  const label = s.fields[field];
  const plus = useRef<HTMLButtonElement>(null);
  const add = useInPlace({
    label: s.edit.addItemLabel(label),
    tooltip: s.add,
    onOpenChange: (open) => parts.onOpenChange(`${field}:new`, open),
    pencilRef: plus,
    initiallyOpen: startAdding,
  });
  const remove = useStorySave(parts);
  const edited = editedFields(reneStory(view), view.story).has(field);
  const doneAdding = () => {
    onAdded();
    add.close();
  };
  return (
    <ReviewSection id={`${id}-${field}`} title={label} meta={edited && <EditedMark text={s.fieldEdited} />}>
      <ul className="flex list-disc flex-col gap-1 pl-5 text-sm marker:text-muted-foreground" lang="fr">
        {items.map((item, i) => (
          <ListItem
            key={i}
            parts={parts}
            field={field}
            index={i}
            item={item}
            onRemove={() => {
              const sent = storyChange(view, withoutListItem(view.story, field, i));
              if (sent) remove.mutate(sent);
            }}
            removing={remove.isPending}
          />
        ))}
        {add.editing && (
          <li>
            <ItemEdit parts={parts} field={field} index={items.length} initial="" byPo onDone={doneAdding} />
          </li>
        )}
      </ul>
      <SaveError error={remove.error} t={t} />
      {parts.editable && !add.editing && canAddItem(view.story, field) && (
        <AddButton ref={plus} label={s.edit.addItemLabel(label)} onAdd={add.open}>
          {s.add}
        </AddButton>
      )}
    </ReviewSection>
  );
}

function ListItem({
  parts,
  field,
  index,
  item,
  onRemove,
  removing,
}: {
  parts: StoryParts;
  field: ListField;
  index: number;
  item: string;
  onRemove: () => void;
  removing: boolean;
}) {
  const { view, t } = parts;
  const s = t.stories;
  const name = `${s.fields[field]} ${index + 1}`;
  const edit = useInPlace({
    label: s.edit.pencilLabel(name, parts.storyKey),
    tooltip: s.decision.edit,
    onOpenChange: (open) => parts.onOpenChange(`${field}:${index}`, open),
  });
  const byPo = partByPo(view, { list: field, index });
  if (edit.editing) {
    return (
      <li>
        <ItemEdit parts={parts} field={field} index={index} initial={item} byPo={byPo} onDone={edit.close} />
      </li>
    );
  }
  return (
    <li>
      <ReadRow
        controls={
          parts.editable && (
            <>
              {edit.button}
              <RemoveButton label={s.edit.removeLabel(name, parts.storyKey)} onRemove={onRemove} disabled={removing} t={t} />
            </>
          )
        }
      >
        <Words byPo={byPo} base={listItemBase(reneStory(view), field, index)} text={item} t={t} />
      </ReadRow>
    </li>
  );
}

function ItemEdit({
  parts,
  field,
  index,
  initial,
  byPo,
  onDone,
}: {
  parts: StoryParts;
  field: ListField;
  index: number;
  initial: string;
  byPo: boolean;
  onDone: () => void;
}) {
  const s = parts.t.stories;
  return (
    <TextEdit
      parts={parts}
      label={s.edit.label(`${s.fields[field]} ${index + 1}`, parts.storyKey)}
      base={listItemBase(reneStory(parts.view), field, index)}
      initial={initial}
      byPo={byPo}
      change={(text) => withListItem(parts.view.story, field, index, text)}
      onDone={onDone}
      className="text-sm leading-5"
    />
  );
}
