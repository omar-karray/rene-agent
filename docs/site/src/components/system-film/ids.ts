// A counter for the film's element ids: every instance gets its own, so a page with two films has no duplicate.
let n = 0;
export const nextId = () => ++n;
