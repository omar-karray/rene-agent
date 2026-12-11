import { incompleteLines, unansweredLine, type Results } from "@/lib/bench-results";
import { BENCH } from "../dictionary";

/** Results' incomplete-pass warning (FigCraft « Results / Incomplete warning »): what was not answered and its cause,
 * what keeps the pass from being whole; nothing when it is. */
export function Banners({ r }: { r: Results }) {
  const unanswered = unansweredLine(r);
  const missing = incompleteLines(r);
  if (r.complete || (!unanswered && missing.length === 0)) return null;
  return (
    <div role="status" className="space-y-0.5 rounded-md border border-warn-line bg-warn-subtle px-3 py-2 text-sm text-warn">
      <p className="font-medium">{BENCH.results.incomplete}</p>
      {unanswered && <p>{unanswered}.</p>}
      {missing.map((line) => (
        <p key={line}>{line}.</p>
      ))}
    </div>
  );
}
