"use client";

/**
 * The session's score in a strip: code's verdicts on each question's latest answer (not answered apart, ADR-096; the
 * answers code left to the PO apart), the PO's grades beside them (mean, share at 4 or more, how many graded), and
 * the target's own figures over the same answers, drawn by its renderer.
 */
import type { SessionScore } from "../api";
import { BENCH } from "../dictionary";
import { useTarget } from "../target";

const W = BENCH.session.score;
const C = BENCH.common;

export function ScoreStrip({ score }: { score: SessionScore }) {
  const { name, Summary } = useTarget();
  const t = score.totals;
  const notAnswered = Object.values(t.not_answered ?? {}).reduce((n, k) => n + (k ?? 0), 0);
  const g = score.grades;
  const extra = [
    t.unchecked ? W.unchecked(t.unchecked) : "",
    notAnswered ? W.notAnswered(notAnswered) : "",
    t.unscored ? W.running(t.unscored) : "",
  ].filter(Boolean);
  return (
    <section aria-label={W.title} className="space-y-2 rounded-lg border bg-background p-3 text-xs">
      <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1">
        <span className="font-medium">{W.title}</span>
        <span className="tabular-nums">{W.totals(t.passed ?? 0, t.partial ?? 0, t.failed ?? 0)}</span>
        {extra.length > 0 && <span className="text-muted-foreground">{extra.join(" · ")}</span>}
        <span className="text-violet-700 tabular-nums dark:text-violet-300">
          {W.grades}:{" "}
          {g.graded === 0
            ? W.noGrade
            : [g.mean !== null ? C.mean(g.mean) : "", g.good_share !== null ? C.goodShare(g.good_share) : "", C.graded(g.graded, g.answered)]
                .filter(Boolean)
                .join(" · ")}
        </span>
      </div>
      {score.target && (
        <details>
          <summary className="cursor-pointer text-muted-foreground">{W.target(name)}</summary>
          <div className="mt-1">
            <Summary figures={score.target} />
          </div>
        </details>
      )}
    </section>
  );
}
