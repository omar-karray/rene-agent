/** What Results' charts share on top of the console kit's (`components/kit/console/chart/`): the bench's identity
 * tokens (a model's, a slot's) and the verdicts' status colours and inks. Text never wears these. */
import type { ModelColor } from "@/lib/bench-results";
import type { SideColor } from "@/lib/bench-versus";
import { Swatch as KitSwatch } from "@/components/kit/console/chart/chart-parts";

/** A model's or a slot's token, as a CSS value. */
export const COLOR: Record<SideColor, string> = {
  "model-1": "var(--model-1)",
  "model-2": "var(--model-2)",
  "model-other": "var(--model-other)",
  "slot-a": "var(--slot-a)",
  "slot-b": "var(--slot-b)",
  "slot-c": "var(--slot-c)",
  "slot-d": "var(--slot-d)",
};

/** The verdicts, bottom of a stack first: the console's status colours, always beside their word. */
export const VERDICT_KINDS = [
  { key: "pass", color: "var(--ok-dot)" },
  { key: "partial", color: "var(--warn-dot)" },
  { key: "fail", color: "var(--bad-dot)" },
] as const;
export const VERDICT_TONE: Record<string, string> = { pass: "text-ok", partial: "text-warn", fail: "text-bad" };

export function Swatch({ color, className }: { color: ModelColor | SideColor; className?: string }) {
  return <KitSwatch color={COLOR[color]} className={className} />;
}
