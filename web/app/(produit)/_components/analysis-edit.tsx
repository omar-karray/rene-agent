"use client";

import { useState, type ReactNode } from "react";
import { Ban, CornerDownRight, FolderInput, GitMerge, MoreHorizontal, Undo2 } from "lucide-react";
import { useLocale } from "@/components/locale";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import {
  targetKey,
  useApply,
  useFate,
  usePreview,
  useUndo,
  type ChangeDetail,
  type ChangeOperation,
  type Named,
  type OperationArgs,
  type PageOperation,
} from "@/lib/changes";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES } from "@/lib/i18n/locale";
import { formatKey } from "@/lib/keys";
import { editLine, isPanelOperation } from "@/lib/po-edits";
import type { RequestNeed } from "@/lib/product";
import { statementByPo } from "@/lib/written-by";
import { AiText } from "./ai";
import { useRequests, useThemes } from "./catalog";
import { ErrorNote } from "./error-note";
import { PanelChip } from "./object-chip";
import { SectionLabel } from "./text";

/*
 * The PO reshapes the analysis on a page (ADR-065): « Fusionner avec… », « Déplacer vers… », « Pas une demande » on a
 * request, « Placer dans… » on one of its needs. Each one is proposed, then confirmed: the dialog asks the API what
 * would change (`POST /changes/preview`, nothing written) and shows it, or why it cannot apply; only « confirmer »
 * writes (`POST /changes`). Every change lands in the « Historique » with its « Annuler ». What she shapes here is kept
 * by « Reset analysis ». A request merged away or set aside answers 404: `RequestGone` says what became of it.
 *
 * The same pieces serve the side panel and the full pages; objects open in the panel (their chips), never a new page.
 */

/** A request as the menu acts on it. */
export type EditedRequest = { id: number; title: string; theme_id: number | null };

const ICONS: Record<PageOperation, typeof GitMerge> = {
  merge: GitMerge,
  move: FolderInput,
  delete: Ban,
  place: CornerDownRight,
};

/**
 * « Modifier » on a request: merge, move, « Pas une demande », each in its dialog. `icon`: a ⋯ button named « Plus
 * d'actions » (the side panel's header, a card's corner), its name in a tooltip; `extra`: menu items after the edits
 * (« Voir dans Priorisation » in the panel's header).
 */
export function RequestEditMenu({
  request,
  t,
  className,
  icon = false,
  extra,
}: {
  request: EditedRequest;
  t: Dictionary;
  className?: string;
  icon?: boolean;
  extra?: ReactNode;
}) {
  const e = t.changes.edit;
  const [open, setOpen] = useState<Exclude<PageOperation, "place"> | null>(null);
  const close = (next: boolean) => !next && setOpen(null);
  const key = formatKey("request", request.id);
  return (
    <>
      <DropdownMenu>
        {icon ? (
          <Tooltip>
            <TooltipTrigger asChild>
              <DropdownMenuTrigger asChild>
                <Button variant="ghost" size="icon-sm" className={className} aria-label={t.objects.panel.moreActionsOn(key)}>
                  <MoreHorizontal aria-hidden />
                </Button>
              </DropdownMenuTrigger>
            </TooltipTrigger>
            <TooltipContent>{t.objects.panel.moreActions}</TooltipContent>
          </Tooltip>
        ) : (
          <DropdownMenuTrigger asChild>
            <Button variant="ghost" size="sm" className={className} aria-label={e.menuLabel(key)}>
              <MoreHorizontal aria-hidden />
              {e.menu}
            </Button>
          </DropdownMenuTrigger>
        )}
        <DropdownMenuContent align={icon ? "end" : undefined}>
          {(["merge", "move", "delete"] as const).map((op) => {
            const Icon = ICONS[op];
            return (
              <DropdownMenuItem key={op} onSelect={() => setOpen(op)}>
                <Icon aria-hidden />
                {e.actions[op]}
              </DropdownMenuItem>
            );
          })}
          {extra && (
            <>
              <DropdownMenuSeparator />
              {extra}
            </>
          )}
        </DropdownMenuContent>
      </DropdownMenu>
      {open === "merge" && <MergeDialog request={request} onOpenChange={close} t={t} />}
      {open === "move" && <MoveDialog request={request} onOpenChange={close} t={t} />}
      {open === "delete" && (
        <OperationDialog
          operation="delete"
          subject={key}
          args={{ operation: "delete", request: request.id }}
          onOpenChange={close}
          t={t}
        />
      )}
    </>
  );
}

/**
 * The dialog every operation shares: its pickers (`children`), then what the API says would change, or why it cannot,
 * then « Annuler » / « confirmer ». `args` null: something is still to choose.
 */
function OperationDialog({
  operation,
  subject,
  args,
  onOpenChange,
  t,
  children,
}: {
  operation: PageOperation;
  /** The key the dialog's title names. */
  subject: string;
  args: OperationArgs | null;
  onOpenChange: (open: boolean) => void;
  t: Dictionary;
  children?: ReactNode;
}) {
  const e = t.changes.edit;
  const preview = usePreview(args);
  const apply = useApply();
  const ready = args !== null && preview.isSuccess && preview.data.refused === null && !preview.isFetching;
  return (
    <Dialog open onOpenChange={onOpenChange}>
      <DialogContent closeLabel={e.cancel} className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{e.titles[operation](subject)}</DialogTitle>
          <DialogDescription>{e.hints[operation]}</DialogDescription>
        </DialogHeader>
        {children}
        {args !== null && (
          <div aria-live="polite" className="flex flex-col gap-2">
            {preview.isPending || preview.isFetching ? (
              <p className="text-xs text-muted-foreground">{e.previewing}</p>
            ) : preview.isError ? (
              <ErrorNote error={preview.error} />
            ) : preview.data.refused !== null ? (
              <p role="alert" className="rounded-md border border-warn-line bg-warn-subtle px-3 py-2 text-sm text-warn">
                {e.refused[preview.data.refused]}
              </p>
            ) : preview.data.detail ? (
              <div className="flex flex-col gap-1 rounded-md border px-3 py-2">
                <SectionLabel>{e.willDo}</SectionLabel>
                <p className="text-sm" lang="fr">
                  {changeLine(operation, preview.data.detail, t)}
                </p>
                <p className="text-xs text-muted-foreground">{e.kept}</p>
              </div>
            ) : null}
          </div>
        )}
        {apply.isError && <ErrorNote error={apply.error} byStatus={{ 409: e.conflict }} tone="warn" />}
        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)} disabled={apply.isPending}>
            {e.cancel}
          </Button>
          <Button
            variant={operation === "delete" ? "destructive" : "default"}
            disabled={!ready || apply.isPending}
            onClick={() => args && apply.mutate(args, { onSuccess: () => onOpenChange(false) })}
          >
            {apply.isPending ? e.applying : e.confirm[operation]}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

/** « Fusionner avec… »: the other request, then which of the two is kept (this one, unless she says otherwise). */
function MergeDialog({
  request,
  onOpenChange,
  t,
}: {
  request: EditedRequest;
  onOpenChange: (open: boolean) => void;
  t: Dictionary;
}) {
  const e = t.changes.edit;
  const requests = useRequests();
  const [other, setOther] = useState<number | null>(null);
  const [keep, setKeep] = useState<"this" | "other">("this");
  const here = formatKey("request", request.id);
  const args: OperationArgs | null =
    other === null
      ? null
      : keep === "this"
        ? { operation: "merge", absorbed: other, into: request.id }
        : { operation: "merge", absorbed: request.id, into: other };
  const choices = (requests.data ?? []).filter((r) => r.id !== request.id);
  return (
    <OperationDialog operation="merge" subject={here} args={args} onOpenChange={onOpenChange} t={t}>
      <Picker
        label={e.other}
        value={other}
        onChange={setOther}
        options={choices.map((r) => ({ id: r.id, text: `${formatKey("request", r.id)} · ${r.title}` }))}
        t={t}
      />
      {other !== null && (
        <fieldset className="flex flex-col gap-1.5">
          <legend className="mb-1 text-xs text-muted-foreground">{e.keep}</legend>
          <RadioGroup value={keep} onValueChange={(v) => setKeep(v as "this" | "other")} className="gap-1.5">
            {(["this", "other"] as const).map((side) => {
              const id = side === "this" ? request.id : other;
              return (
                <label key={side} htmlFor={`merge-keep-${side}`} className="flex cursor-pointer items-center gap-2 text-sm">
                  <RadioGroupItem value={side} id={`merge-keep-${side}`} />
                  {e.keepThis(formatKey("request", id))}
                </label>
              );
            })}
          </RadioGroup>
        </fieldset>
      )}
    </OperationDialog>
  );
}

/** « Déplacer vers… »: another theme. */
function MoveDialog({
  request,
  onOpenChange,
  t,
}: {
  request: EditedRequest;
  onOpenChange: (open: boolean) => void;
  t: Dictionary;
}) {
  const themes = useThemes();
  const [theme, setTheme] = useState<number | null>(null);
  const choices = (themes.data ?? []).filter((th) => th.id !== request.theme_id);
  return (
    <OperationDialog
      operation="move"
      subject={formatKey("request", request.id)}
      args={theme === null ? null : { operation: "move", request: request.id, theme }}
      onOpenChange={onOpenChange}
      t={t}
    >
      <Picker
        label={t.changes.edit.theme}
        value={theme}
        onChange={setTheme}
        options={choices.map((th) => ({ id: th.id, text: `${formatKey("theme", th.id)} · ${th.label}` }))}
        t={t}
      />
    </OperationDialog>
  );
}

/** « Placer dans… » on one need (a request's evidence card in the side panel): the button and its dialog. */
export function PlaceNeed({ need, from, t }: { need: RequestNeed; from: number; t: Dictionary }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button
        variant="ghost"
        size="xs"
        className="shrink-0 text-muted-foreground hover:text-foreground"
        onClick={() => setOpen(true)}
        aria-label={t.changes.needs.placeLabel(formatKey("feedback", need.feedback_id))}
      >
        <CornerDownRight aria-hidden />
        {t.changes.edit.actions.place}
      </Button>
      {open && <PlaceDialog need={need} from={from} onOpenChange={setOpen} t={t} />}
    </>
  );
}

/** « Placer dans… »: one need into another request. */
function PlaceDialog({
  need,
  from,
  onOpenChange,
  t,
}: {
  need: RequestNeed;
  from: number;
  onOpenChange: (open: boolean) => void;
  t: Dictionary;
}) {
  const requests = useRequests();
  const [into, setInto] = useState<number | null>(null);
  const choices = (requests.data ?? []).filter((r) => r.id !== from);
  return (
    <OperationDialog
      operation="place"
      subject={formatKey("feedback", need.feedback_id)}
      args={into === null ? null : { operation: "place", need: need.id, request: into }}
      onOpenChange={onOpenChange}
      t={t}
    >
      <Picker
        label={t.changes.edit.request}
        value={into}
        onChange={setInto}
        options={choices.map((r) => ({ id: r.id, text: `${formatKey("request", r.id)} · ${r.title}` }))}
        t={t}
      />
    </OperationDialog>
  );
}

function Picker({
  label,
  value,
  onChange,
  options,
  t,
}: {
  label: string;
  value: number | null;
  onChange: (id: number) => void;
  options: { id: number; text: string }[];
  t: Dictionary;
}) {
  return (
    <label className="flex flex-col gap-1 text-xs text-muted-foreground">
      {label}
      <Select value={value === null ? "" : String(value)} onValueChange={(v) => onChange(Number(v))}>
        <SelectTrigger className="w-full text-sm text-foreground">
          <SelectValue placeholder={t.changes.edit.pick} />
        </SelectTrigger>
        <SelectContent className="max-h-72">
          {options.map((o) => (
            <SelectItem key={o.id} value={String(o.id)} lang="fr">
              {o.text}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </label>
  );
}

/**
 * « Son besoin / Ses n besoins »: what the request groups, one need per line (René's words, violet; never the words of
 * a feedback flagged as instructions to an AI), its feedback's chip, and « Placer dans… ».
 */
export function RequestNeeds({
  requestId,
  needs,
  t,
  framed = true,
}: {
  requestId: number;
  needs: RequestNeed[];
  t: Dictionary;
  framed?: boolean;
}) {
  const n = t.changes.needs;
  const [placing, setPlacing] = useState<RequestNeed | null>(null);
  const label = `needs-${requestId}`;
  return (
    <section
      aria-labelledby={label}
      className={framed ? "flex flex-col gap-3 rounded-xl border bg-background p-5" : "flex flex-col gap-2"}
    >
      <SectionLabel id={label}>{n.title(needs.length)}</SectionLabel>
      <p className="text-xs text-muted-foreground">{n.hint}</p>
      {needs.length === 0 ? (
        <p className="text-sm text-muted-foreground">{n.empty}</p>
      ) : (
        <ul className="flex flex-col divide-y">
          {needs.map((need) => {
            const key = formatKey("feedback", need.feedback_id);
            return (
              <li key={need.id} className="flex flex-wrap items-start gap-x-2 gap-y-1 py-2 text-sm first:pt-0 last:pb-0">
                <PanelChip type="feedback" id={need.feedback_id} className="shrink-0" />
                <span className="min-w-0 flex-1">
                  {need.flagged ? (
                    <span className="text-xs text-muted-foreground">{n.flagged}</span>
                  ) : (
                    <AiText lang="fr" po={statementByPo(need)} poTitle={t.ai.rewordedByYou}>
                      {need.statement}
                    </AiText>
                  )}
                </span>
                <Button variant="ghost" size="xs" onClick={() => setPlacing(need)} aria-label={n.placeLabel(key)}>
                  <CornerDownRight aria-hidden />
                  {t.changes.edit.actions.place}
                </Button>
              </li>
            );
          })}
        </ul>
      )}
      {placing && (
        <PlaceDialog need={placing} from={requestId} onOpenChange={(open) => !open && setPlacing(null)} t={t} />
      )}
    </section>
  );
}

/**
 * A request that answers 404: if the log says it was merged or set aside, what became of it (the request that holds
 * its needs now opens in the panel) and « Annuler » while it can; otherwise `fallback`, the usual « introuvable ».
 */
export function RequestGone({ id, fallback }: { id: number; fallback: ReactNode }) {
  const t = DICTIONARIES[useLocale()];
  const f = t.changes.fate;
  const key = targetKey("request", id);
  const fate = useFate(key, true);
  const undo = useUndo("screen");
  if (fate.isPending) return null;
  if (fate.isError) return <>{fallback}</>;
  const { data } = fate;
  const shown = formatKey("request", id);
  return (
    <div role="status" className="flex flex-col gap-3 rounded-xl border bg-background p-5 text-sm">
      {data.operation === "merge" && data.into ? (
        <p className="flex flex-wrap items-center gap-2">
          {f.merged(shown)}
          <PanelChip type="request" id={data.into.id} fallback={data.detail.destination?.title ?? null} />
        </p>
      ) : (
        <p>{f.deleted(shown)}</p>
      )}
      <p className="text-xs text-muted-foreground" lang="fr">
        {changeLine(data.operation, data.detail, t)}
      </p>
      <div className="flex flex-wrap items-center gap-2">
        {data.undo.possible ? (
          <Button variant="outline" size="sm" onClick={() => undo.mutate(data.entry_id)} disabled={undo.isPending}>
            <Undo2 aria-hidden />
            {undo.isPending ? f.undoing : f.undo}
          </Button>
        ) : data.undo.refused && data.undo.refused !== "not_undoable" ? (
          <span className="text-xs text-muted-foreground">{f.refused(t.changes.history.refused[data.undo.refused])}</span>
        ) : null}
      </div>
      {undo.isError && <ErrorNote error={undo.error} byStatus={{ 409: t.changes.history.undoConflict }} tone="warn" />}
    </div>
  );
}

function named(value: Named | null): string | null {
  return value ? `${value.key} « ${value.title} »` : null;
}

/**
 * One line for a change other than a rename, from what the API kept of it (the previews, the history, the « C'est fait »
 * line); null: nothing to say beyond the titles.
 */
export function changeLine(operation: ChangeOperation, detail: ChangeDetail, t: Dictionary): string | null {
  const d = t.changes.detail;
  const subject = named(detail.subject);
  const source = named(detail.source);
  const destination = named(detail.destination);
  switch (operation) {
    case "merge":
      return subject && destination ? d.merge(subject, destination, detail.needs ?? 0) : null;
    case "move":
      return subject && destination ? d.move(subject, source, destination) : null;
    case "delete":
      return subject ? d.delete(subject, detail.needs ?? 0) : null;
    case "place":
      return detail.need && destination ? d.place(detail.need.feedback_key, source, destination) : null;
    case "create":
      return subject ? d.create(subject, detail.needs ?? 0) : null;
    default:
      // Rev 2's operations (a need, a feedback in or out, a kind, a theme, a bug's triage): lib/po-edits.ts words them.
      return isPanelOperation(operation) ? editLine(operation, detail, t.changes.po.lines) : null;
  }
}
