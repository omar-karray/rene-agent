"use client";

import { useState, type FormEvent, type ReactNode } from "react";
import { ArrowRight, Check, Pencil, Undo2, X } from "lucide-react";
import { useLocale } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import {
  MAX_TITLE,
  cleanTitle,
  targetKey,
  titleProblem,
  useHistories,
  useRename,
  useUndo,
  type ChangeView,
  type TargetType,
} from "@/lib/changes";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES, formatDateTime, type Locale } from "@/lib/i18n/locale";
import { AiBlock, AiMark, AiText } from "./ai";
import { changeLine } from "./analysis-edit";
import { ErrorNote } from "./error-note";
import { Num, SectionLabel } from "./text";

/*
 * The PO's changes on an object's page (René v2 P3, ADR-063): her own title for a request or a theme, and the
 * « Historique » of the changes made to it. The generated title is the model's (violet); the PO's own is not: once
 * she sets one it shows plain, marked « fixé par la PO », with the generated one beside it.
 * Merge, move, « Pas une demande » and place (ADR-065) live in analysis-edit.tsx; their lines read here too.
 */

/**
 * A request's or a theme's heading: its title, « Renommer », and what was generated when a title stands in its place.
 * Whoever wrote the words shown carries the mark (lib/written-by.ts): the assistant's accepted rename stays his.
 */
export function NamedHeading({
  type,
  id,
  shown,
  generated,
  byPo,
  children,
}: {
  type: TargetType;
  id: number;
  /** The title every screen shows (hers when set). */
  shown: string;
  /** The generated title when another stands in its place; null: the title shown is the generated one. */
  generated: string | null | undefined;
  /** The PO wrote the title shown (`title_by` « po »): their words, plain, « fixé par la PO ». */
  byPo: boolean;
  /** What follows the title (the model's description or summary). */
  children?: ReactNode;
}) {
  const t = DICTIONARIES[useLocale()];
  const c = t.changes;
  const [editing, setEditing] = useState(false);
  const own = generated != null;
  // The assistant's words (the analysis's, or his rename the PO applied) carry his mark and rule; the PO's neither.
  const title = (
    <h1 className="text-2xl font-semibold tracking-tight" lang="fr">
      {!byPo && <AiMark className="mr-2 -mt-1 size-4" />}
      {shown}
    </h1>
  );
  return (
    <div className="flex max-w-4xl flex-col gap-2">
      {editing ? (
        <RenameForm type={type} id={id} shown={shown} onDone={() => setEditing(false)} t={t} />
      ) : (
        <div className="flex flex-wrap items-start gap-x-3 gap-y-1">
          {byPo ? title : <AiBlock>{title}</AiBlock>}
          <Button variant="ghost" size="sm" className="mt-0.5" onClick={() => setEditing(true)} aria-label={c.renameLabel[type]}>
            <Pencil aria-hidden />
            {c.rename}
          </Button>
        </div>
      )}
      {own && (
        <p className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
          {byPo && (
            <span
              title={c.fixedByPoHint}
              className="inline-flex h-4 items-center rounded border bg-background px-1 text-[10px] leading-none font-medium"
            >
              {c.fixedByPo}
            </span>
          )}
          <AiText lang="fr">{c.generated[type](generated)}</AiText>
        </p>
      )}
      {children}
    </div>
  );
}

function RenameForm({
  type,
  id,
  shown,
  onDone,
  t,
}: {
  type: TargetType;
  id: number;
  shown: string;
  onDone: () => void;
  t: Dictionary;
}) {
  const c = t.changes;
  const [text, setText] = useState(shown);
  const rename = useRename(type, id);
  const problem = titleProblem(text, type, shown);
  const shownProblem = problem === "too_long" ? c.problems.too_long(MAX_TITLE[type]) : problem === "empty" ? c.problems.empty : null;
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (problem !== null) return;
    rename.mutate(cleanTitle(text), { onSuccess: onDone });
  };
  return (
    <form onSubmit={submit} className="flex flex-col gap-2">
      <label className="flex flex-col gap-1 text-xs text-muted-foreground">
        {c.fieldLabel[type]}
        <Input
          autoFocus
          lang="fr"
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => e.key === "Escape" && onDone()}
          aria-invalid={shownProblem !== null}
          className="text-base text-foreground"
        />
      </label>
      {shownProblem && <p className="text-xs text-warn">{shownProblem}</p>}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" size="sm" disabled={problem !== null || rename.isPending}>
          <Check aria-hidden />
          {rename.isPending ? c.saving : c.save}
        </Button>
        <Button type="button" size="sm" variant="ghost" onClick={onDone} disabled={rename.isPending}>
          <X aria-hidden />
          {c.cancel}
        </Button>
      </div>
      {rename.isError && <ErrorNote error={rename.error} />}
    </form>
  );
}

/**
 * « Historique »: the object's changes, newest first, each with « Annuler » while it can be undone. A request or a theme
 * by type and id; any other key (« US-5 ») as `target`; several logs as one as `targets` (a feedback and its needs, R5).
 * `quiet`: a log that cannot answer for this key shows nothing.
 */
export function ChangeHistory({
  framed = true,
  quiet = false,
  ...of
}: ({ type: TargetType; id: number } | { target: string } | { targets: readonly string[] }) & {
  framed?: boolean;
  quiet?: boolean;
}) {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const h = t.changes.history;
  const keys = "targets" in of ? of.targets : ["target" in of ? of.target : targetKey(of.type, of.id)];
  const history = useHistories(keys);
  const undo = useUndo("screen");
  const label = `history-${keys[0] ?? "none"}`;
  if (quiet && history.error) return null;
  return (
    <section
      aria-labelledby={label}
      className={framed ? "flex flex-col gap-3 rounded-xl border bg-background p-5" : "flex flex-col gap-2"}
    >
      <SectionLabel id={label}>{h.title}</SectionLabel>
      <p className="text-xs text-muted-foreground">{h.hint}</p>
      {history.isPending ? (
        <Skeleton className="h-12 w-full rounded-lg" aria-label={h.loading} />
      ) : history.error ? (
        <ErrorNote error={history.error} />
      ) : history.data.length === 0 ? (
        <p className="text-sm text-muted-foreground">{h.empty}</p>
      ) : (
        <ol className="flex flex-col divide-y">
          {history.data.map((entry) => (
            <HistoryEntry
              key={entry.id}
              entry={entry}
              onUndo={() => undo.mutate(entry.id)}
              undoing={undo.isPending && undo.variables === entry.id}
              disabled={undo.isPending}
              locale={locale}
              t={t}
            />
          ))}
        </ol>
      )}
      {undo.isError && <ErrorNote error={undo.error} byStatus={{ 409: h.undoConflict }} tone="warn" />}
    </section>
  );
}

function HistoryEntry({
  entry,
  onUndo,
  undoing,
  disabled,
  locale,
  t,
}: {
  entry: ChangeView;
  onUndo: () => void;
  undoing: boolean;
  disabled: boolean;
  locale: Locale;
  t: Dictionary;
}) {
  const h = t.changes.history;
  // An undo says which entry it undid; an entry undone says by which; « ne s'annule pas » goes without saying.
  const note =
    entry.undoes_id !== null
      ? h.undid(entry.undoes_id)
      : entry.undone_by !== null
        ? h.undoneBy(entry.undone_by)
        : entry.undo.refused && entry.undo.refused !== "not_undoable"
          ? h.refused[entry.undo.refused]
          : null;
  // A rename reads « before → after »; the PO's other operations (ADR-065) one sentence each, from what the log kept.
  const line = entry.operation === "rename" ? null : changeLine(entry.operation, entry.detail, t);
  return (
    <li className="flex flex-col gap-1 py-2 text-sm first:pt-0 last:pb-0">
      <p className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-muted-foreground">
        <Num>#{entry.id}</Num>
        <span className="font-medium text-foreground">{h.operations[entry.operation]}</span>
        <span>
          · {h.actor[entry.actor]} {h.via[entry.via]}
        </span>
        <time dateTime={entry.at} className="tabular-nums">
          · {formatDateTime(entry.at, locale)}
        </time>
      </p>
      {line ? (
        <p lang="fr">{line}</p>
      ) : (
        <p className="flex flex-wrap items-center gap-1.5" lang="fr">
          <span className="text-muted-foreground line-through decoration-muted-foreground/50">{entry.before}</span>
          <ArrowRight className="size-3.5 shrink-0 text-muted-foreground" aria-hidden />
          <span>{entry.after}</span>
        </p>
      )}
      <div className="flex flex-wrap items-center gap-2">
        {note && <span className="text-xs text-muted-foreground">{note}</span>}
        {entry.undo.possible && (
          <Button variant="outline" size="xs" className="ml-auto" onClick={onUndo} disabled={disabled}>
            <Undo2 aria-hidden />
            {undoing ? h.undoing : h.undo}
          </Button>
        )}
      </div>
    </li>
  );
}
