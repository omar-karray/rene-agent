/**
 * Who wrote which words of a text two writers share: the agent wrote `base`, a person edited it into `value`. Code
 * computes it (a word diff), the model never does; the marked field and its read-only twin draw the runs.
 *
 * - `agent`: the agent's words the person kept;
 * - `person`: words the person added or typed in place of the agent's;
 * - `deleted`: the agent's words the person removed (shown struck while the field is open, gone once saved).
 *
 * The runs always rebuild both texts: the non-deleted runs give `value`, the non-person runs give `base`. Within a
 * change, the agent's removed words come first, then the person's (struck, then the person's on their band).
 */

export type RunBy = "agent" | "person" | "deleted";
export type Run = { by: RunBy; text: string };

/** Words (letters and digits, inner apostrophes and hyphens kept: « l'administrateur », « e-mail »), spaces, marks. */
const TOKEN = /\s+|[\p{L}\p{N}]+(?:['’-][\p{L}\p{N}]+)*|[^\s\p{L}\p{N}]/gu;
const WORD = /[\p{L}\p{N}]/u;

/** Above this many token pairs, no fine diff: the whole text reads as replaced (still exact, never slow). */
const MAX_CELLS = 4_000_000;

export function tokens(text: string): string[] {
  return text.match(TOKEN) ?? [];
}

const isWord = (token: string) => WORD.test(token);

type Item = { eq: string } | { del: string; ins: string };
const isEq = (item: Item): item is { eq: string } => "eq" in item;

/** The longest common subsequence of two token lists, as equal / delete / insert steps (common ends trimmed first). */
function steps(a: readonly string[], b: readonly string[]): Item[] {
  let pre = 0;
  while (pre < a.length && pre < b.length && a[pre] === b[pre]) pre++;
  let suf = 0;
  while (suf < a.length - pre && suf < b.length - pre && a[a.length - 1 - suf] === b[b.length - 1 - suf]) suf++;
  const x = a.slice(pre, a.length - suf);
  const y = b.slice(pre, b.length - suf);
  const items: Item[] = [{ eq: a.slice(0, pre).join("") }];
  if ((x.length + 1) * (y.length + 1) > MAX_CELLS) {
    items.push({ del: x.join(""), ins: y.join("") });
  } else {
    const w = y.length + 1;
    const lcs = new Uint32Array((x.length + 1) * w);
    for (let i = x.length - 1; i >= 0; i--) {
      for (let j = y.length - 1; j >= 0; j--) {
        lcs[i * w + j] = x[i] === y[j] ? lcs[(i + 1) * w + j + 1] + 1 : Math.max(lcs[(i + 1) * w + j], lcs[i * w + j + 1]);
      }
    }
    let i = 0;
    let j = 0;
    while (i < x.length || j < y.length) {
      if (i < x.length && j < y.length && x[i] === y[j]) {
        items.push({ eq: x[i++] });
        j++;
      } else if (j >= y.length || (i < x.length && lcs[(i + 1) * w + j] >= lcs[i * w + j + 1])) {
        items.push({ del: x[i++], ins: "" });
      } else {
        items.push({ del: "", ins: y[j++] });
      }
    }
  }
  items.push({ eq: a.slice(a.length - suf).join("") });
  return merge(items);
}

/** Neighbours of the same sort joined, empty ones dropped. */
function merge(items: readonly Item[]): Item[] {
  const out: Item[] = [];
  for (const item of items) {
    if (isEq(item) ? item.eq === "" : item.del === "" && item.ins === "") continue;
    const last = out.at(-1);
    if (last && isEq(last) && isEq(item)) out[out.length - 1] = { eq: last.eq + item.eq };
    else if (last && !isEq(last) && !isEq(item)) out[out.length - 1] = { del: last.del + item.del, ins: last.ins + item.ins };
    else out.push(item);
  }
  return out;
}

const size = (change: { del: string; ins: string }) => Math.max(change.del.length, change.ins.length);

/**
 * Kept words between two changes that would only chop them up join the change: a space or a mark alone, or a kept
 * stretch no longer than the changes on both sides (« par » kept between two rewritten halves reads as rewritten).
 */
function absorbWeakKept(items: Item[]): Item[] {
  let out = items;
  for (;;) {
    const k = out.findIndex((item, at) => {
      const before = out[at - 1];
      const after = out[at + 1];
      if (!isEq(item) || !before || !after || isEq(before) || isEq(after)) return false;
      return !tokens(item.eq).some(isWord) || item.eq.length <= Math.min(size(before), size(after));
    });
    if (k < 0) return out;
    const [before, kept, after] = out.slice(k - 1, k + 2) as [{ del: string; ins: string }, { eq: string }, { del: string; ins: string }];
    out = merge([
      ...out.slice(0, k - 1),
      { del: before.del + kept.eq + after.del, ins: before.ins + kept.eq + after.ins },
      ...out.slice(k + 2),
    ]);
  }
}

/** A space both sides of a change start or end with is kept, not changed: the band starts on the first new word. */
function keepSharedSpaces(items: readonly Item[]): Item[] {
  const out: Item[] = [];
  for (const item of items) {
    if (isEq(item) || item.del === "" || item.ins === "") {
      out.push(item);
      continue;
    }
    const lead = /^\s+/.exec(item.del)?.[0] ?? "";
    const head = item.ins.startsWith(lead) ? lead : "";
    const del = item.del.slice(head.length);
    const ins = item.ins.slice(head.length);
    const trail = /\s+$/.exec(del)?.[0] ?? "";
    const tail = trail && ins.endsWith(trail) && ins.length > trail.length && del.length > trail.length ? trail : "";
    out.push({ eq: head }, { del: del.slice(0, del.length - tail.length), ins: ins.slice(0, ins.length - tail.length) }, { eq: tail });
  }
  return merge(out);
}

/** The runs of `value` against `base`: who wrote each stretch, in reading order (see the module's note). */
export function markedRuns(base: string, value: string): Run[] {
  const items = keepSharedSpaces(absorbWeakKept(steps(tokens(base), tokens(value))));
  const runs: Run[] = [];
  const push = (by: RunBy, text: string) => {
    if (text === "") return;
    const last = runs.at(-1);
    if (last?.by === by) last.text += text;
    else runs.push({ by, text });
  };
  for (const item of items) {
    if (isEq(item)) push("agent", item.eq);
    else {
      push("deleted", item.del);
      push("person", item.ins);
    }
  }
  return runs;
}

/** The text a set of runs shows now (the deleted ones left out). */
export function shownText(runs: readonly Run[]): string {
  return runs
    .filter((r) => r.by !== "deleted")
    .map((r) => r.text)
    .join("");
}

/** How many words each writer has in the runs (a mark or a space is no word): for a count, or a screen reader's line. */
export function wordCounts(runs: readonly Run[]): Record<RunBy, number> {
  const counts: Record<RunBy, number> = { agent: 0, person: 0, deleted: 0 };
  for (const run of runs) counts[run.by] += tokens(run.text).filter(isWord).length;
  return counts;
}
