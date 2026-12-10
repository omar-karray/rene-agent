"use client";

/**
 * The side panel, opened in place on the Results page (never another page): one answer (from « Why it missed »), or
 * a comparison's group, each of its questions with both sides' answers side by side, the clicked one first with its
 * trace unfolded. The frame (a sheet on the right, its title and line) and the two bodies; each answer is an
 * `AnswerCard`.
 */
import type { ReactNode } from "react";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { cn } from "@/lib/utils";
import type { Grade } from "../api";
import { BENCH } from "../dictionary";
import { AnswerCard } from "./answer-card";
import { sideColors } from "./colors";
import type { OpenAnswer, OpenGroup, PanelOpen } from "./open";
import { SideName, Verdicts } from "./versus-marks";
import { groupDiff, tallyLine } from "./versus";
import { SIDE_KEYS, type Group, type Versus } from "./types";

const W = BENCH.results;

export function ResultsPanel({
  open,
  versus,
  scale,
  onClose,
}: {
  open: PanelOpen | null;
  /** The comparison a group belongs to; a group it no longer holds closes the panel. */
  versus: Versus | undefined;
  scale: Grade[];
  onClose: () => void;
}) {
  const group = open?.kind === "group" ? (versus?.groups.find((g) => g.name === open.group) ?? null) : null;
  let title: ReactNode = null;
  let line: ReactNode = null;
  let body: ReactNode = null;
  if (open?.kind === "answer") {
    title = W.panel.session(open.sessionId, open.questionId);
    line = <AnswerLine at={open} />;
    body = <OneAnswer at={open} scale={scale} />;
  } else if (open?.kind === "group" && group && versus) {
    title = <span lang="fr">{group.name}</span>;
    line = <GroupLine v={versus} group={group} />;
    body = <GroupAnswers v={versus} group={group} focus={open.focus} scale={scale} />;
  }
  return (
    <Sheet open={body !== null} onOpenChange={(o) => !o && onClose()}>
      <SheetContent side="right" className="overflow-y-auto data-[side=right]:w-full data-[side=right]:sm:max-w-5xl">
        <SheetHeader>
          <SheetTitle>{title}</SheetTitle>
          <SheetDescription className="flex flex-wrap gap-x-4 gap-y-1 text-xs tabular-nums">{line}</SheetDescription>
        </SheetHeader>
        <div className="px-4 pb-6">{body}</div>
      </SheetContent>
    </Sheet>
  );
}

function AnswerLine({ at }: { at: OpenAnswer }) {
  return (
    <span>
      <span className="font-mono">{at.session}</span> · <span lang="fr">{at.area}</span>
    </span>
  );
}

export function OneAnswer({ at, scale }: { at: OpenAnswer; scale: Grade[] }) {
  return (
    <AnswerCard
      head={<span className="font-mono font-medium">{at.questionId}</span>}
      cell={{ session_id: at.sessionId, answer_id: at.answerId, question_id: at.questionId }}
      scale={scale}
      traceOpen
    />
  );
}

function GroupLine({ v, group }: { v: Versus; group: Group }) {
  const colors = sideColors(v.sides);
  return (
    <>
      {SIDE_KEYS.map((k) => (
        <span key={k} className="flex items-center gap-1.5">
          <SideName v={v} side={k} colors={colors} /> {tallyLine(group[k])}
        </span>
      ))}
      <span className="font-medium">{W.versus.against(groupDiff(group))}</span>
    </>
  );
}

/** Each question of the group, the focused one first: its label, both verdicts when they differ, its text, and the
 * two sides' answers. */
export function GroupAnswers({ v, group, focus, scale }: { v: Versus; group: Group; focus: OpenGroup["focus"]; scale: Grade[] }) {
  const colors = sideColors(v.sides);
  const questions = focus ? [...group.questions].sort((x, y) => Number(y.key === focus) - Number(x.key === focus)) : group.questions;
  return (
    <ol className="space-y-3">
      {questions.map((q) => (
        <li key={q.key} className={cn("space-y-2 rounded-lg border p-2", q.key === focus && "ring-1 ring-ring/40")}>
          <p className="flex flex-wrap items-baseline gap-x-2 text-xs">
            <span className="font-mono font-medium">{q.label}</span>
            {q.change && <Verdicts q={q} colors={colors} />}
            <span lang="fr" className="min-w-0 flex-1 text-muted-foreground">
              {q.text}
            </span>
          </p>
          <div className="grid gap-3 md:grid-cols-2">
            {SIDE_KEYS.map((k) => {
              const head = <SideName v={v} side={k} colors={colors} />;
              const cell = q[k];
              return cell ? (
                <AnswerCard key={k} head={head} cell={cell} scale={scale} traceOpen={q.key === focus} />
              ) : (
                <div key={k} className="min-w-0 space-y-1 text-xs">
                  <p className="flex items-center gap-2">{head}</p>
                  <p className="text-muted-foreground">{W.panel.notAsked}</p>
                </div>
              );
            })}
          </div>
        </li>
      ))}
    </ol>
  );
}
