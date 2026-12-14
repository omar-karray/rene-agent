"use client";

import { useState, type ReactNode } from "react";
import { Ban, CornerUpLeft, GitMerge, MoreHorizontal, Plus, Split } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { Textarea } from "@/components/ui/textarea";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import type { ChangeView, NeedAside, NeedKind } from "@/lib/changes";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatKey } from "@/lib/keys";
import {
  MAX_QUOTES,
  addNeedBody,
  cleanText,
  mergeNeedsBody,
  partProblem,
  ready,
  releaseBody,
  splitNeedBody,
  type EditProblem,
  type PartDraft,
} from "@/lib/po-edits";
import { STATEMENT } from "@/lib/proposal-line";
import { ChangeDialog } from "./change-dialog";

/*
 * A need's own edits, in the side panel only (R5): the PO rewords it in place (`need-reword.tsx`), and its « ⋯ » holds
 * the rest: split it in two, merge it with another need of the same feedback, take it out of its request
 * (« Plus tard » or « Sans suite », the PO's choice, never a default), delete it. « Ajouter un besoin » sits at the
 * foot of the feedback's needs. The same flow as every page operation (change-dialog.tsx): preview, then confirm.
 *
 * Lists, cards and rows elsewhere stay read-only; they show the PO's mark when the PO wrote the words.
 */

/** A need as its edits read it (a feedback's reading, or a request's need). */
export type EditedNeed = { id: number; feedback_id: number; statement: string; quotes?: readonly string[]; request_id?: number | null };

/** A menu item that removes something: the destructive tone, its icon too. */
export const DESTRUCTIVE_ITEM = "text-destructive focus:bg-destructive/10 focus:text-destructive [&_svg]:text-destructive";

/** The attribute that tells the side panel an edit is under way here: its Esc belongs to the field, not the panel. */
export const PANEL_EDIT = "data-panel-edit";

/** What a problem says, in the dialog's or the field's words. */
export function problemText(problem: EditProblem | null, t: Dictionary): string | null {
  const p = t.changes.po.problems;
  switch (problem) {
    case null:
    case "unchanged":
      return null;
    case "short":
      return p.short(STATEMENT.min);
    case "too_long":
      return p.too_long(STATEMENT.max);
    case "too_many_quotes":
      return p.too_many_quotes(MAX_QUOTES);
    default:
      return p[problem];
  }
}

/** The problem a body builder answered, or none (a body, or nothing chosen yet). */
export function problemOf(body: object | EditProblem | null): EditProblem | null {
  return typeof body === "string" ? body : null;
}

type NeedDialog = "split" | "merge" | "release" | "delete";

/**
 * The need's « ⋯ »: split, merge with another need of the same feedback (`siblings`), out of its request, delete.
 * `n`: its number in the reading, for the dialogs' words.
 */
export function NeedMenu({
  need,
  n,
  name,
  siblings,
  t,
}: {
  need: EditedNeed;
  n: number;
  name: string;
  /** The feedback's other needs, by their number in the reading. */
  siblings: readonly { need: EditedNeed; n: number }[];
  t: Dictionary;
}) {
  const w = t.changes.po;
  const [open, setOpen] = useState<NeedDialog | null>(null);
  const close = (next: boolean) => !next && setOpen(null);
  const request = need.request_id == null ? null : formatKey("request", need.request_id);
  return (
    <>
      <DropdownMenu modal={false}>
        <Tooltip>
          <TooltipTrigger asChild>
            <DropdownMenuTrigger asChild>
              <Button variant="ghost" size="icon-xs" className="text-muted-foreground hover:text-foreground" aria-label={w.need.more(name)}>
                <MoreHorizontal aria-hidden />
              </Button>
            </DropdownMenuTrigger>
          </TooltipTrigger>
          <TooltipContent>{t.objects.panel.moreActions}</TooltipContent>
        </Tooltip>
        <DropdownMenuContent align="end">
          <DropdownMenuItem onSelect={() => setOpen("split")}>
            <Split aria-hidden />
            {w.menu.split}
          </DropdownMenuItem>
          {siblings.length > 0 && (
            <DropdownMenuItem onSelect={() => setOpen("merge")}>
              <GitMerge aria-hidden />
              {w.menu.merge}
            </DropdownMenuItem>
          )}
          {request && (
            <DropdownMenuItem onSelect={() => setOpen("release")}>
              <CornerUpLeft aria-hidden />
              {w.menu.release(request)}
            </DropdownMenuItem>
          )}
          <DropdownMenuSeparator />
          <DropdownMenuItem className={DESTRUCTIVE_ITEM} onSelect={() => setOpen("delete")}>
            <Ban aria-hidden />
            {w.menu.delete}
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
      {open === "split" && <SplitDialog need={need} n={n} name={name} onOpenChange={close} t={t} />}
      {open === "merge" && <MergeNeedsDialog need={need} name={name} siblings={siblings} onOpenChange={close} t={t} />}
      {open === "release" && <ReleaseDialog need={need} name={name} onOpenChange={close} t={t} />}
      {open === "delete" && (
        <ChangeDialog
          operation="delete_need"
          subject={name}
          args={{ operation: "delete_need", need: need.id }}
          onOpenChange={close}
          t={t}
        />
      )}
    </>
  );
}

/** A labelled field of a dialog, its problem under it. */
function Field({ label, hint, problem, children }: { label: string; hint?: ReactNode; problem?: string | null; children: ReactNode }) {
  return (
    <label className="flex flex-col gap-1 text-xs text-muted-foreground">
      {label}
      {children}
      {problem ? <span className="text-warn">{problem}</span> : hint ? <span>{hint}</span> : null}
    </label>
  );
}

const area = "min-h-0 text-sm text-foreground md:text-sm";

function SplitDialog({
  need,
  n,
  name,
  onOpenChange,
  t,
}: {
  need: EditedNeed;
  n: number;
  name: string;
  onOpenChange: (open: boolean) => void;
  t: Dictionary;
}) {
  const s = t.changes.po.split;
  const [parts, setParts] = useState<[PartDraft, PartDraft]>([
    { statement: need.statement, quotes: (need.quotes ?? []).join("\n") },
    { statement: "", quotes: "" },
  ]);
  const [touched, setTouched] = useState([false, false]);
  const body = splitNeedBody(need, parts[0], parts[1]);
  const edit = (i: 0 | 1, part: Partial<PartDraft>) => {
    setParts((was) => (i === 0 ? [{ ...was[0], ...part }, was[1]] : [was[0], { ...was[1], ...part }]));
    setTouched((was) => was.map((v, k) => v || k === i));
  };
  const part = (i: 0 | 1) => (
    <fieldset className="flex flex-col gap-2 rounded-md border p-3">
      <legend className="px-1 text-xs font-medium text-foreground">{i === 0 ? s.first(n) : s.second}</legend>
      <Field label={s.statement} problem={touched[i] ? problemText(partProblem(parts[i]), t) : null}>
        <Textarea lang="fr" rows={2} value={parts[i].statement} onChange={(e) => edit(i, { statement: e.target.value })} className={area} />
      </Field>
      <Field label={s.quotes} hint={t.changes.po.add.quotesHint}>
        <Textarea lang="fr" rows={2} value={parts[i].quotes} onChange={(e) => edit(i, { quotes: e.target.value })} className={area} />
      </Field>
    </fieldset>
  );
  return (
    <ChangeDialog operation="split_need" subject={name} args={ready(body)} onOpenChange={onOpenChange} t={t}>
      {part(0)}
      {part(1)}
    </ChangeDialog>
  );
}

function MergeNeedsDialog({
  need,
  name,
  siblings,
  onOpenChange,
  t,
}: {
  need: EditedNeed;
  name: string;
  siblings: readonly { need: EditedNeed; n: number }[];
  onOpenChange: (open: boolean) => void;
  t: Dictionary;
}) {
  const m = t.changes.po.merge;
  const [other, setOther] = useState<number | null>(siblings.length === 1 ? siblings[0].need.id : null);
  const [text, setText] = useState(need.statement);
  const [touched, setTouched] = useState(false);
  const body = mergeNeedsBody(need, other, text);
  return (
    <ChangeDialog
      operation="merge_needs"
      subject={name}
      args={ready(body)}
      problem={touched ? problemText(problemOf(body), t) : null}
      onOpenChange={onOpenChange}
      t={t}
    >
      <fieldset className="flex flex-col gap-1.5">
        <legend className="mb-1 text-xs text-muted-foreground">{m.other}</legend>
        <RadioGroup value={other === null ? "" : String(other)} onValueChange={(v) => setOther(Number(v))} className="gap-1.5">
          {siblings.map(({ need: sibling, n }) => (
            <label key={sibling.id} htmlFor={`merge-need-${sibling.id}`} className="flex cursor-pointer items-start gap-2 text-sm">
              <RadioGroupItem value={String(sibling.id)} id={`merge-need-${sibling.id}`} className="mt-0.5" />
              <span className="font-mono text-xs text-muted-foreground tabular-nums">{n}</span>
              <span lang="fr">{sibling.statement}</span>
            </label>
          ))}
        </RadioGroup>
      </fieldset>
      <Field label={m.statement}>
        <Textarea
          lang="fr"
          rows={2}
          value={text}
          onChange={(e) => {
            setText(e.target.value);
            setTouched(true);
          }}
          className={area}
        />
      </Field>
    </ChangeDialog>
  );
}

function ReleaseDialog({
  need,
  name,
  onOpenChange,
  t,
}: {
  need: EditedNeed;
  name: string;
  onOpenChange: (open: boolean) => void;
  t: Dictionary;
}) {
  const r = t.changes.po.release;
  const [choice, setChoice] = useState<NeedAside | null>(null);
  const options: { value: NeedAside; label: string; hint: string }[] = [
    { value: "later", label: r.later, hint: r.laterHint },
    { value: "excluded", label: r.excluded, hint: r.excludedHint },
  ];
  return (
    <ChangeDialog operation="release" subject={name} args={releaseBody(need.id, choice)} onOpenChange={onOpenChange} t={t}>
      <RadioGroup value={choice ?? ""} onValueChange={(v) => setChoice(v as NeedAside)} className="gap-2">
        {options.map((o) => (
          <label key={o.value} htmlFor={`release-${o.value}`} className="flex cursor-pointer items-start gap-2 text-sm">
            <RadioGroupItem value={o.value} id={`release-${o.value}`} className="mt-0.5" />
            <span className="flex flex-col gap-0.5">
              <span className="font-medium">{o.label}</span>
              <span className="text-xs text-muted-foreground">{o.hint}</span>
            </span>
          </label>
        ))}
      </RadioGroup>
    </ChangeDialog>
  );
}

/**
 * « Ajouter un besoin », at the foot of a feedback's needs: a need René missed, in the PO's words, on the customer's
 * own (words selected in the message when the button is pressed come in as its first quote).
 */
export function AddNeed({
  feedback,
  text,
  kind,
  t,
  threadId = null,
  onApplied,
}: {
  feedback: number;
  text: string;
  kind: NeedKind;
  t: Dictionary;
  /** A step's card of that conversation (ADR-127): logged in its thread, and told there (`onApplied`). */
  threadId?: string | null;
  onApplied?: (view: ChangeView) => void;
}) {
  const a = t.changes.po.add;
  const [open, setOpen] = useState<{ quotes: string; picked: boolean } | null>(null);
  const start = () => {
    const picked = cleanText(window.getSelection()?.toString() ?? "");
    const inMessage = picked.length > 0 && cleanText(text).includes(picked);
    setOpen({ quotes: inMessage ? picked : "", picked: inMessage });
  };
  return (
    <>
      <Button
        variant="ghost"
        size="xs"
        className="w-fit text-muted-foreground hover:text-foreground"
        // Keeps the words selected in the message: a pointer press would clear the selection before the click.
        onMouseDown={(event) => event.preventDefault()}
        onClick={start}
      >
        <Plus aria-hidden />
        {a.button}
      </Button>
      {open && (
        <AddNeedDialog
          feedback={feedback}
          kind={kind}
          quotes={open.quotes}
          picked={open.picked}
          onOpenChange={(next) => !next && setOpen(null)}
          t={t}
          threadId={threadId}
          onApplied={onApplied}
        />
      )}
    </>
  );
}

function AddNeedDialog({
  feedback,
  kind: first,
  quotes: firstQuotes,
  picked,
  onOpenChange,
  t,
  threadId,
  onApplied,
}: {
  feedback: number;
  kind: NeedKind;
  quotes: string;
  picked: boolean;
  onOpenChange: (open: boolean) => void;
  t: Dictionary;
  threadId: string | null;
  onApplied?: (view: ChangeView) => void;
}) {
  const a = t.changes.po.add;
  const [kind, setKind] = useState<NeedKind>(first);
  const [statement, setStatement] = useState("");
  const [quotes, setQuotes] = useState(firstQuotes);
  const [touched, setTouched] = useState(false);
  const body = addNeedBody(feedback, kind, statement, quotes);
  return (
    <ChangeDialog
      operation="add_need"
      subject={formatKey("feedback", feedback)}
      args={ready(body)}
      problem={touched ? problemText(problemOf(body), t) : null}
      onOpenChange={onOpenChange}
      t={t}      threadId={threadId}
      onApplied={onApplied}
    >
      <fieldset className="flex flex-col gap-1.5">
        <legend className="mb-1 text-xs text-muted-foreground">{a.kind}</legend>
        <RadioGroup value={kind} onValueChange={(v) => setKind(v as NeedKind)} className="flex gap-4">
          {(["feature", "bug"] as const).map((k) => (
            <label key={k} htmlFor={`add-need-${k}`} className="flex cursor-pointer items-center gap-2 text-sm">
              <RadioGroupItem value={k} id={`add-need-${k}`} />
              {t.catalogue[k]}
            </label>
          ))}
        </RadioGroup>
      </fieldset>
      <Field label={a.statement}>
        <Textarea
          autoFocus
          lang="fr"
          rows={2}
          value={statement}
          onChange={(e) => {
            setStatement(e.target.value);
            setTouched(true);
          }}
          className={area}
        />
      </Field>
      <Field label={a.quotes} hint={picked ? a.fromSelection : a.quotesHint}>
        <Textarea
          lang="fr"
          rows={2}
          value={quotes}
          onChange={(e) => {
            setQuotes(e.target.value);
            setTouched(true);
          }}
          className={area}
        />
      </Field>
    </ChangeDialog>
  );
}
