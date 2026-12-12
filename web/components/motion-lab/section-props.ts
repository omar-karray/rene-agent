import type { Choice, MomentId, Picks } from "./picks";
import { variantOf } from "./picks";
import type { VariantId } from "./variants";

/** What every section gets from the lab: the picks (its switchers write them), and whether less motion is asked. */
export type SectionProps = {
  picks: Picks;
  onPick: (id: MomentId, choice: Choice) => void;
  reduced: boolean;
};

/** The intro picked: always one of the four (the intro moment has no `today` or `none`). */
export function introOf(picks: Picks): VariantId {
  return variantOf(picks.intro) ?? "intro-relay";
}
