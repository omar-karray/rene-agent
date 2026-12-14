"use client";

import type { ReactNode } from "react";
import { CircleCheck, FileText, RotateCcw } from "lucide-react";
import { ReneMark } from "@/components/kit/rene-mark";
import { ObjectKey } from "@/components/object-key";
import type { BugStatus } from "@/lib/bugs";
import { canDraftSheet, sheetState, type SheetState } from "@/lib/bug-rows";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatDayMonth, type Locale } from "@/lib/i18n/locale";
import type { BugItem } from "@/lib/plan";
import { bugColumnWidth, type BugColumn } from "@/lib/plan-columns";
import { cn } from "@/lib/utils";
import { SeverityBadge } from "../_components/bug-triage";
import { useFeedbackSheet } from "../_components/feedback-sheet";
import { Num } from "../_components/text";
import { FoldRow, ReneHead, usePlanFolds } from "./plan-blocks";
import { ActionButton, CELL, ROW, ROW_OPEN, RowActions, rowOpener, useComposeAbout } from "./plan-row";

/*
 * The plan's second view (rev 2 « Tableau », board 4): one row per bug, most severe first, as the lane orders them.
 * Its severity (the kit's one mark: the PO's carries their glyph, code's level in its tooltip), its key and title
 * (René's), how many accounts report it and when last, the PO's status, and where its sheet stands. On hover,
 * « Rédiger la fiche » when no sheet is going, and « Demander à René ». Bugs carry no points: no line cuts this list.
 * Then « Sortis de la voie » folded: fixed in Plane, or « ne sera pas corrigé ».
 */

const RIGHT = new Set<BugColumn>(["position", "accounts"]);

export function BugsTable({
  bugs,
  out,
  columns,
  width,
  locale,
  t,
}: {
  bugs: readonly BugItem[];
  /** « Sortis de la voie »: absent from an older API. */
  out: readonly BugItem[];
  columns: readonly BugColumn[];
  /** The frame's width, for the columns' (null: not measured yet). */
  width: number | null;
  locale: Locale;
  t: Dictionary;
}) {
  const folds = usePlanFolds();
  const sheet = useFeedbackSheet();
  const openId = sheet?.view?.kind === "request" ? sheet.view.id : null;
  const c = t.plan.bugColumns;
  const label: Record<BugColumn, ReactNode> = {
    position: t.plan.columns.position,
    severity: c.severity,
    key: <span className="sr-only">{t.plan.columns.title}</span>,
    title: <ReneHead>{t.plan.columns.title}</ReneHead>,
    accounts: c.accounts,
    last: c.last,
    status: c.status,
    sheet: c.sheet,
  };
  const row = (bug: BugItem) => (
    <BugRow
      key={bug.request_id}
      bug={bug}
      columns={columns}
      open={openId === bug.request_id}
      onOpen={() => sheet?.open({ kind: "request", id: bug.request_id })}
      locale={locale}
      t={t}
    />
  );
  return (
    <table className="w-full table-fixed border-collapse">
      <colgroup>
        {columns.map((col) => (
          <col key={col} style={col === "title" ? undefined : { width: bugColumnWidth(col, width) }} />
        ))}
      </colgroup>
      <thead>
        <tr className="h-8 border-b bg-muted/40 text-left text-xs text-muted-foreground">
          {columns.map((col) => (
            <th key={col} scope="col" className={cn(CELL, "font-medium", RIGHT.has(col) && "text-right")}>
              {label[col]}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {bugs.length === 0 ? (
          <tr>
            <td colSpan={columns.length} className="p-5 text-sm text-muted-foreground">
              {t.plan.bugsEmpty}
            </td>
          </tr>
        ) : (
          bugs.map(row)
        )}
      </tbody>
      {out.length > 0 && (
        <tbody>
          <FoldRow
            span={columns.length}
            folded={folds.folded("bugs_out")}
            onToggle={() => folds.toggle("bugs_out")}
            showWords
            t={t}
          >
            <span className="font-medium text-foreground">{t.plan.bugsOut}</span>
            <Num className="text-muted-foreground">{t.plan.groupCount(out.length)}</Num>
            <span className="truncate text-muted-foreground">{t.plan.bugsOutHint}</span>
          </FoldRow>
          {!folds.folded("bugs_out") && out.map(row)}
        </tbody>
      )}
    </table>
  );
}

function BugRow({
  bug,
  columns,
  open,
  onOpen,
  locale,
  t,
}: {
  bug: BugItem;
  columns: readonly BugColumn[];
  open: boolean;
  onOpen: () => void;
  locale: Locale;
  t: Dictionary;
}) {
  const b = t.chat.bug;
  const status = bug.status ?? "to_triage";
  const cells: Record<BugColumn, ReactNode> = {
    position: <Num className="font-medium">{bug.position}</Num>,
    severity: <SeverityBadge bug={bug} short t={t} />,
    key: <ObjectKey type="request" id={bug.request_id} className="text-xs" />,
    title: (
      <span className="block truncate" lang="fr" title={bug.title}>
        {bug.title}
      </span>
    ),
    accounts: <Num>{bug.account_count}</Num>,
    last: <span className="text-muted-foreground">{bug.last ? formatDayMonth(bug.last, locale) : "—"}</span>,
    status: <StatusTag status={status} t={t} />,
    sheet: <SheetMark state={sheetState(bug.sheet)} t={t} />,
  };
  const ask = { requestId: bug.request_id, text: b.draftAsk(bug.key) };
  return (
    <tr
      tabIndex={0}
      data-panel-trigger=""
      aria-label={t.objects.panel.openRequest(bug.title)}
      {...rowOpener(onOpen)}
      className={cn(ROW, "cursor-pointer outline-none", open && ROW_OPEN)}
    >
      {columns.map((col, index) => (
        <td
          key={col}
          className={cn(
            CELL,
            RIGHT.has(col) && "text-right",
            col === "title" && "max-w-0",
            index === columns.length - 1 && "relative",
          )}
        >
          {cells[col]}
          {index === columns.length - 1 && (
            <RowActions
              onWhy={null}
              keyText={bug.key}
              ask={{ requestId: bug.request_id, text: t.plan.askWhy(bug.key, bug.position) }}
              primary={canDraftSheet(bug.sheet) ? <DraftSheet ask={ask} label={b.draftSheet} /> : undefined}
              t={t}
            />
          )}
        </td>
      ))}
    </tr>
  );
}

/**
 * « Rédiger la fiche »: the request to René in the composer, the bug as the subject, for the PO to send. The sheet
 * itself is René's chat card, sent to Plane on the PO's validation only.
 */
function DraftSheet({ ask, label }: { ask: { requestId: number; text: string }; label: string }) {
  const compose = useComposeAbout();
  if (!compose) return null;
  return (
    <ActionButton onClick={() => compose(ask.requestId, ask.text)} ai>
      <ReneMark size={12} tone="current" />
      {label}
    </ActionButton>
  );
}

/** The PO's decision as an outline tag; « à trier » dashed and muted: nothing decided yet. */
export function StatusTag({ status, t }: { status: BugStatus; t: Dictionary }) {
  return (
    <span
      className={cn(
        "inline-flex h-5 items-center rounded border px-1.5 align-middle text-xs",
        status === "to_triage" ? "border-dashed text-muted-foreground" : "text-foreground",
      )}
    >
      {t.chat.bug.statuses[status]}
    </span>
  );
}

/** Where the sheet stands, in words, with its glyph: the file, René's violet dot while it waits, the rotate when back. */
export function SheetMark({ state, t }: { state: SheetState; t: Dictionary }) {
  const w = t.chat.bug.sheetState;
  // Narrow, the words truncate; their tooltip keeps them whole.
  const mark = (className: string | undefined, glyph: ReactNode, words: string) => (
    <span title={words} className={cn("inline-flex max-w-full min-w-0 items-center gap-1.5 align-middle text-xs", className)}>
      {glyph}
      <span className="truncate">{words}</span>
    </span>
  );
  const glyph = "size-3.5 shrink-0";
  switch (state.kind) {
    case "none":
      return mark("text-muted-foreground", <FileText className={glyph} aria-hidden />, w.none);
    case "waiting":
      return mark("text-ai", <span className="size-1.5 shrink-0 rounded-full bg-ai" aria-hidden />, w.waiting);
    case "sent":
      return mark(undefined, <FileText className={cn(glyph, "text-muted-foreground")} aria-hidden />, w.sent(state.ref));
    case "fixed":
      return mark("text-ok", <CircleCheck className={glyph} aria-hidden />, w.fixed);
    case "back":
      return mark("text-bad", <RotateCcw className={glyph} aria-hidden />, w.back(state.reports));
  }
}
