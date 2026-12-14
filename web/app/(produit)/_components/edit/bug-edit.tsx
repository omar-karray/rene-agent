"use client";

import { useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { Pencil } from "lucide-react";
import { useT } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { Textarea } from "@/components/ui/textarea";
import type { BugStatus, Severity } from "@/lib/changes";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatKey } from "@/lib/keys";
import { bugSeverityBody, bugStatusBody, ready } from "@/lib/po-edits";
import { cn } from "@/lib/utils";
import { PreviewNote, useChangeFlow } from "./change-dialog";
import { PANEL_EDIT, problemOf, problemText } from "./need-edit";

/*
 * A bug's triage, the PO's (R5, LB.1, ADR-119), in the bug sheet's « Triage »: « Modifier » beside the severity opens
 * its choices in place (S1, S2, S3, or code's again) with an optional note; beside the status, « À trier » · « À
 * corriger » · « Ne sera pas corrigé » (with the PO's reason). Code's severity stays shown; the PO's carries « Vous ».
 * Preview as they choose, then « Enregistrer »; Esc leaves it as it was, the focus back on « Modifier ».
 */

const SEVERITIES: readonly Severity[] = ["S1", "S2", "S3"];
const STATUSES: readonly BugStatus[] = ["to_triage", "to_fix", "wont_fix"];

/** « Modifier » and, while open, the editor in its place; the focus comes back to the button when it closes. */
function useInlineEdit(label: string, t: Dictionary): { open: boolean; button: ReactNode; close: () => void } {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLButtonElement>(null);
  const close = () => {
    setOpen(false);
    requestAnimationFrame(() => ref.current?.focus());
  };
  const button = (
    <Button ref={ref} variant="ghost" size="xs" className="text-muted-foreground hover:text-foreground" aria-label={label} onClick={() => setOpen(true)}>
      <Pencil aria-hidden />
      {t.changes.po.bug.change}
    </Button>
  );
  return { open, button, close };
}

/** The editor's frame: the fields, the preview, « Enregistrer » / « Annuler »; Esc cancels. */
function InlineFrame({
  flow,
  problem,
  onDone,
  children,
  t,
}: {
  flow: ReturnType<typeof useChangeFlow>;
  problem: string | null;
  onDone: () => void;
  children: ReactNode;
  t: Dictionary;
}) {
  const w = t.changes.po.need;
  const keys = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key === "Escape") {
      event.preventDefault();
      event.stopPropagation();
      onDone();
    }
  };
  return (
    <div {...{ [PANEL_EDIT]: "" }} onKeyDown={keys} className="flex flex-col gap-2 rounded-md border bg-muted/30 p-3">
      {children}
      <PreviewNote flow={flow} problem={problem} t={t} compact />
      <div className="flex flex-wrap gap-1.5">
        <Button size="xs" onClick={() => flow.confirm(onDone)} disabled={!flow.ready}>
          {flow.apply.isPending ? w.saving : w.save}
        </Button>
        <Button size="xs" variant="ghost" onClick={onDone} disabled={flow.apply.isPending}>
          {w.cancel}
        </Button>
      </div>
    </div>
  );
}

/** The severity's line in « Triage »: what shows (code's, or the PO's with « Vous » and code's beside it), « Modifier ». */
export function SeverityEdit({
  request,
  code,
  override,
  shown,
}: {
  request: number;
  /** Code's severity, always shown. */
  code: Severity;
  /** The PO's, when they set one. */
  override: Severity | null;
  /** The line as it reads when not editing. */
  shown: ReactNode;
}) {
  const t = useT();
  const b = t.changes.po.bug;
  const key = formatKey("request", request);
  const edit = useInlineEdit(b.severityLabel(key), t);
  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center gap-2">
        {shown}
        {!edit.open && edit.button}
      </div>
      {edit.open && <SeverityForm request={request} code={code} override={override} onDone={edit.close} t={t} />}
    </div>
  );
}

function SeverityForm({
  request,
  code,
  override,
  onDone,
  t,
}: {
  request: number;
  code: Severity;
  override: Severity | null;
  onDone: () => void;
  t: Dictionary;
}) {
  const b = t.changes.po.bug;
  const [choice, setChoice] = useState<Severity | "code">(override ?? "code");
  const [note, setNote] = useState("");
  const severity = choice === "code" ? null : choice;
  const body = bugSeverityBody(request, severity, note);
  // Nothing to preview until the PO picks another severity or writes a note.
  const changed = choice !== (override ?? "code") || note.trim() !== "";
  const flow = useChangeFlow(changed ? ready(body) : null);
  const options: { value: Severity | "code"; label: string; hint?: string }[] = [
    ...SEVERITIES.map((s) => ({ value: s, label: s, hint: t.triage.levels[s] })),
    { value: "code", label: b.code(code) },
  ];
  return (
    <InlineFrame flow={flow} problem={problemText(problemOf(body), t)} onDone={onDone} t={t}>
      <RadioGroup
        aria-label={b.severity}
        value={choice}
        onValueChange={(v) => setChoice(v as Severity | "code")}
        className="flex flex-wrap gap-x-4 gap-y-1.5"
      >
        {options.map((o) => (
          <label key={o.value} htmlFor={`severity-${request}-${o.value}`} title={o.hint} className="flex cursor-pointer items-center gap-1.5 text-sm">
            <RadioGroupItem autoFocus={o.value === choice} value={o.value} id={`severity-${request}-${o.value}`} />
            <span className={cn(o.value !== "code" && "font-mono tabular-nums")}>{o.label}</span>
          </label>
        ))}
      </RadioGroup>
      {severity !== null && (
        <label className="flex flex-col gap-1 text-xs text-muted-foreground">
          {b.note}
          <Input lang="fr" value={note} onChange={(e) => setNote(e.target.value)} className="h-8 text-sm text-foreground" />
        </label>
      )}
    </InlineFrame>
  );
}

/** The status's line in « Triage »: the PO's decision, « Modifier ». */
export function StatusEdit({ request, status, shown }: { request: number; status: BugStatus; shown: ReactNode }) {
  const t = useT();
  const key = formatKey("request", request);
  const edit = useInlineEdit(t.changes.po.bug.statusLabel(key), t);
  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center gap-2">
        {shown}
        {!edit.open && edit.button}
      </div>
      {edit.open && <StatusForm request={request} status={status} onDone={edit.close} t={t} />}
    </div>
  );
}

function StatusForm({ request, status, onDone, t }: { request: number; status: BugStatus; onDone: () => void; t: Dictionary }) {
  const b = t.changes.po.bug;
  const [choice, setChoice] = useState<BugStatus>(status);
  const [note, setNote] = useState("");
  const [touched, setTouched] = useState(false);
  const body = bugStatusBody(request, choice, note);
  const flow = useChangeFlow(choice !== status ? ready(body) : null);
  return (
    <InlineFrame flow={flow} problem={touched ? problemText(problemOf(body), t) : null} onDone={onDone} t={t}>
      <RadioGroup aria-label={b.status} value={choice} onValueChange={(v) => setChoice(v as BugStatus)} className="gap-1.5">
        {STATUSES.map((s) => (
          <label key={s} htmlFor={`status-${request}-${s}`} className="flex cursor-pointer items-center gap-2 text-sm">
            <RadioGroupItem autoFocus={s === choice} value={s} id={`status-${request}-${s}`} />
            {t.chat.bug.statuses[s]}
          </label>
        ))}
      </RadioGroup>
      {choice === "wont_fix" && (
        <label className="flex flex-col gap-1 text-xs text-muted-foreground">
          {b.reason}
          <Textarea
            lang="fr"
            rows={2}
            value={note}
            onChange={(e) => {
              setNote(e.target.value);
              setTouched(true);
            }}
            className="min-h-0 text-sm text-foreground md:text-sm"
          />
        </label>
      )}
    </InlineFrame>
  );
}
