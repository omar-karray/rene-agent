/*
 * The port's clean stop (variants.json `stop_js`, typed): every looping animation under `el` finishes the cycle it is
 * in and rests on the mark (the loops' keyframes start and end at rest), so a stop never snaps a petal or leaves the
 * four mid-turn: at most 3.6 s on the eight, 4 s for the small four's turn.
 *
 * The port's `reneStart` (clone the svg and swap it in) is not used: under React the lab remounts the mark with a new
 * key, which restarts its CSS animations the same way without touching React's DOM.
 */

export function reneStop(el: Element): void {
  el.getAnimations({ subtree: true }).forEach((animation) => {
    const effect = animation.effect;
    if (!effect) return;
    const timing = effect.getComputedTiming();
    if (timing.iterations === Infinity) effect.updateTiming({ iterations: Math.floor(timing.currentIteration || 0) + 1 });
  });
}
