/*
 * The clean stop of René's loops (SPEC.md §6 « Stop and start »): when the mark goes back to rest, the loop's class
 * stays until the cycle in progress ends, so a petal never snaps. Pure state here (`stepLoop`), the DOM side in three
 * small functions (`finishLoops`, `resumeLoops`, `loopsSettled`); `ReneMark` wires them (rene-mark.tsx).
 *
 * Why each animation finishes its own cycle rather than the class going on the first `animationiteration`: the
 * petals run out of phase (B's 60 ms stagger; the wave's petals a quarter of a turn apart), so the first petal to
 * loop round would pull the others home mid-move. Every keyframe set of the loops starts and ends at rest, so capping
 * each animation at the end of its current cycle (the spec's `reneStop`) lands the whole mark on itself; the class is
 * dropped once the last one has ended.
 */

/** The loop on the mark: its class (null at rest), whether it is finishing its cycle, and its take (a restart). */
export type LoopState = { playing: string | null; stopping: boolean; take: number };

/** The loop the mark's motion asks for (null: rest), or the cycle in progress has ended. */
export type LoopEvent = { type: "want"; loop: string | null } | { type: "cycleEnd" };

export const loopStart = (loop: string | null): LoopState => ({ playing: loop, stopping: false, take: 0 });

export function stepLoop(state: LoopState, event: LoopEvent): LoopState {
  if (event.type === "cycleEnd") return state.stopping ? { ...state, playing: null, stopping: false } : state;
  const { loop } = event;
  if (loop === null) return state.playing === null || state.stopping ? state : { ...state, stopping: true };
  // asked again while finishing: the same loop carries on (`resumeLoops`); another one starts on a new take, since
  // the capped cycles of the first would cap it too
  if (state.stopping) return state.playing === loop ? { ...state, stopping: false } : { playing: loop, stopping: false, take: state.take + 1 };
  return state.playing === loop ? state : { ...state, playing: loop };
}

/**
 * The spec's `reneStop`, typed: every endless animation under `el` ends with the cycle it is in; a petal still in its
 * start delay is cancelled (it is at rest). Returns how many it lets finish; none (less motion asked, nothing
 * started) means the mark is already at rest.
 */
export function finishLoops(el: Pick<Element, "getAnimations">): number {
  let capped = 0;
  for (const animation of el.getAnimations({ subtree: true })) {
    const effect = animation.effect;
    if (!effect) continue;
    const timing = effect.getComputedTiming();
    if (timing.iterations !== Infinity) continue;
    if (Number(animation.currentTime ?? 0) < Number(effect.getTiming().delay ?? 0)) {
      animation.cancel();
      continue;
    }
    effect.updateTiming({ iterations: Math.floor(timing.currentIteration ?? 0) + 1 });
    capped += 1;
  }
  return capped;
}

/** Asked again before the cycle ended (the pointer back on the launcher): every animation under `el` loops on. */
export function resumeLoops(el: Pick<Element, "getAnimations">): void {
  for (const animation of el.getAnimations({ subtree: true })) animation.effect?.updateTiming({ iterations: Infinity });
}

/** Every animation under `el` has played out (a capped loop rests on its last keyframe, which is the mark at rest). */
export function loopsSettled(el: Pick<Element, "getAnimations">): boolean {
  return el.getAnimations({ subtree: true }).every((animation) => animation.playState === "finished");
}
