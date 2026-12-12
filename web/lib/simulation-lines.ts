/**
 * What a simulation in René's chat says of its horizon (conversation map §2.2 B, rev 2 layer 4b): on another horizon
 * than the strategy's (« et sur 2 sprints ? »), « Sur {h} sprints ({p} points) : » comes before the moves. Pure: the
 * preview's `horizon` as the API sends it (`prioritization/views.py` `HorizonView`); anything else → null.
 */

/** The trial horizon a preview was computed on, or null when it is the strategy's own (or unreadable). */
export function trialHorizon(horizon: Record<string, unknown>): { sprints: number; points: number } | null {
  const { sprints, default_sprints: base, total_points: points } = horizon;
  if (typeof sprints !== "number" || typeof base !== "number" || typeof points !== "number") return null;
  return sprints === base ? null : { sprints, points };
}
