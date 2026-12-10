"use client";

import { ChevronRight, Copy, FileUp, History, MessagesSquare, Pencil, Play } from "lucide-react";
import Link from "next/link";
import { Fragment, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { READ_ONLY_HOVER } from "@/app/console/_components/can-act";
import { cn } from "@/lib/utils";
import { CopyButton } from "../copy-button";
import { BENCH } from "../dictionary";
import type { SetSummary } from "./api";
import { hiddenVersions, listedSets, questionsEditable, setMarks, titleEditable, type SetMark } from "./listing";
import { SetTitle } from "./set-title";

const W = BENCH.sets;
const MARK = "rounded border px-1.5 py-0.5 font-mono text-[10px] leading-none text-muted-foreground";

/** What the Sets page does to a set; the page wires each to the API. */
export type SetActions = {
  onRename: (setId: string, title: string | null) => void;
  onDuplicate: (setId: string) => void;
  onEdit: (setId: string) => void;
  onImport: () => void;
  onFromThread: () => void;
  onOlder: (shown: boolean) => void;
  onExpand: (setId: string | null) => void;
};

/** Where a new session on this set starts: the Sessions page's dialog, the set picked. */
export const newSessionHref = (setId: string) => `/console/bench?new=${encodeURIComponent(setId)}`;

function markText(mark: SetMark, s: SetSummary): string {
  if (mark === "source") return W.marks.source(s.source ?? "", s.version ?? 0);
  if (mark === "writes") return W.marks.writes(s.writes ?? 0);
  return W.marks[mark];
}

function markTitle(mark: SetMark, s: SetSummary): string | undefined {
  if (mark === "imported") return W.marks.importedHint(s.imported_from ?? null);
  if (mark === "conversation") return W.marks.conversationHint(s.thread ?? "");
  if (mark === "copy") return W.marks.copyHint(s.copy_of ?? "");
  return W.marksHint[mark];
}

/**
 * The Sets page (ADR-120): every question set, its title edited in place, where it came from, and what may be done to
 * it (a new session on it, a copy, its questions edited); « Import set » and « From a conversation » above. The system
 * under test's own pieces come as props: `makers` (how it writes or refreshes sets) and `details` (how one set was made, shown
 * when its row is unfolded).
 */
export function SetsView({
  sets,
  older,
  expanded,
  canAct,
  busy,
  error,
  notice,
  makers,
  details,
  actions,
}: {
  sets: SetSummary[];
  older: boolean;
  expanded: string | null;
  canAct: boolean;
  /** The set an action runs on (a copy being made): its row's actions wait. */
  busy: string | null;
  error: string | null;
  notice?: ReactNode;
  makers?: ReactNode;
  details?: (setId: string) => ReactNode;
  actions: SetActions;
}) {
  const hidden = hiddenVersions(sets);
  const shown = listedSets(sets, older);
  const act = (title?: string) => (canAct ? title : BENCH.common.readOnly);
  return (
    <div className="space-y-4">
      <header className="flex flex-wrap items-end gap-3">
        <div className="min-w-0 flex-1 space-y-1">
          <h1 className="text-lg font-semibold">{W.title}</h1>
          <p className="max-w-3xl text-sm text-muted-foreground">{W.intro}</p>
        </div>
        <Button size="sm" variant="outline" disabled={!canAct} title={act()} className={READ_ONLY_HOVER} onClick={actions.onImport}>
          <FileUp aria-hidden /> {W.importSet}
        </Button>
        <Button size="sm" variant="outline" disabled={!canAct} title={act(W.fromThreadHint)} className={READ_ONLY_HOVER} onClick={actions.onFromThread}>
          <MessagesSquare aria-hidden /> {W.fromThread}
        </Button>
      </header>

      {makers}
      {notice}
      {error && (
        <p role="alert" className="text-xs text-bad">
          {error}
        </p>
      )}

      {sets.length === 0 ? (
        <p className="rounded-xl border border-dashed px-4 py-6 text-center text-sm text-muted-foreground">{W.empty}</p>
      ) : (
        <section aria-label={W.title} className="overflow-x-auto rounded-xl border bg-background">
          <table className="w-full text-sm">
            <thead className="border-b text-left text-[11px] tracking-wide text-muted-foreground uppercase">
              <tr>
                <th className="w-8" />
                {W.columns.map((c) => (
                  <th key={c} className="px-2 py-2 font-medium">
                    {c}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {shown.map((s) => {
                const open = expanded === s.set;
                return (
                  <Fragment key={s.set}>
                    <tr className={cn("border-b last:border-0", open && "bg-muted/20")}>
                      <td className="pl-2 align-top">
                        <Button
                          variant="ghost"
                          size="icon-xs"
                          aria-expanded={open}
                          aria-label={open ? W.fold(s.set) : W.unfold(s.set)}
                          onClick={() => actions.onExpand(open ? null : s.set)}
                          className="mt-1 text-muted-foreground"
                        >
                          <ChevronRight aria-hidden className={cn("transition-transform motion-reduce:transition-none", open && "rotate-90")} />
                        </Button>
                      </td>
                      <td className="max-w-md px-2 py-1.5 align-top">
                        <SetTitle
                          key={`${s.set}:${s.title ?? ""}`}
                          set={s}
                          readOnly={!titleEditable(s)}
                          canAct={canAct}
                          onRename={(title) => actions.onRename(s.set, title)}
                        />
                        <span className="flex items-center gap-1 pl-1.5 font-mono text-[11px] text-muted-foreground">
                          {s.set}
                          <CopyButton text={s.set} label={W.copyId} />
                        </span>
                      </td>
                      <td className="px-2 py-1.5 align-top text-xs tabular-nums">{W.questionCount(s.questions, s.threads)}</td>
                      <td className="px-2 py-1.5 align-top">
                        <span className="flex flex-wrap gap-1">
                          {setMarks(s).map((m) => (
                            <span key={m} className={MARK} title={markTitle(m, s)}>
                              {markText(m, s)}
                            </span>
                          ))}
                          {setMarks(s).length === 0 && <span className="text-xs text-muted-foreground">{W.marks.generated(s.model)}</span>}
                        </span>
                      </td>
                      <td className="px-2 py-1.5 align-top text-xs text-muted-foreground tabular-nums">{W.date(s.created_at)}</td>
                      <td className="px-2 py-1.5 align-top">
                        <span className="flex flex-wrap justify-end gap-1">
                          <Button size="xs" variant="outline" asChild>
                            <Link href={newSessionHref(s.set)}>
                              <Play aria-hidden /> {W.newSession}
                            </Link>
                          </Button>
                          <Button
                            size="xs"
                            variant="ghost"
                            disabled={!canAct || busy === s.set}
                            title={act(W.duplicateHint)}
                            className={READ_ONLY_HOVER}
                            onClick={() => actions.onDuplicate(s.set)}
                          >
                            <Copy aria-hidden /> {busy === s.set ? W.duplicating : W.duplicate}
                          </Button>
                          {questionsEditable(s) && (
                            <Button size="xs" variant="ghost" disabled={!canAct} title={act()} className={READ_ONLY_HOVER} onClick={() => actions.onEdit(s.set)}>
                              <Pencil aria-hidden /> {W.editQuestions}
                            </Button>
                          )}
                        </span>
                      </td>
                    </tr>
                    {open && details && (
                      <tr className="border-b bg-muted/20 last:border-0">
                        <td />
                        <td colSpan={W.columns.length} className="px-2 pb-3">
                          {details(s.set)}
                        </td>
                      </tr>
                    )}
                  </Fragment>
                );
              })}
            </tbody>
          </table>
        </section>
      )}

      {hidden > 0 && (
        <Button size="xs" variant="ghost" className="text-muted-foreground" title={W.olderHint} onClick={() => actions.onOlder(!older)}>
          <History aria-hidden /> {older ? W.olderShown(hidden) : W.showOlder(hidden)}
        </Button>
      )}
    </div>
  );
}
