/**
 * The run work log as the screens follow it (R7, ADR-126): what each graph is doing to each object, one row per
 * object as a step begins on it (`start`) and finishes it (`end` / `fail`). The API keeps the rows (`run_work`,
 * `GET /live/work`, `GET /live/stream`); this file is the pure side: the row's shape, the reducer that folds rows
 * into « who is being worked on, by which step, with what result », the objects being written before they have an
 * id (drafts), and the lines code writes from a row (a step's label, an outcome's line). Clock-free: the caller
 * passes the time. React's side: `app/(produit)/_components/live/live-work.tsx` (one stream, the hooks).
 *
 * A row carries keys, codes and numbers, and the assistant's own words only (a request's title, a theme's label it
 * wrote): never a customer's text (rule 11).
 */

// ── The row ──────────────────────────────────────────────────────────────────────────────────────────

export const WORK_KINDS = ["feedback", "need", "request", "theme", "story", "bug"] as const;
export type WorkKind = (typeof WORK_KINDS)[number];
export const WORK_PHASES = ["start", "end", "fail"] as const;
export type WorkPhase = (typeof WORK_PHASES)[number];
/** The kinds whose objects can be written before they have an id (a list shows them « being written »). */
export type DraftKind = "request" | "theme" | "story";

/** One row of `run_work`, as `GET /live/work` and `GET /live/stream` send it. */
export type WorkRow = {
  /** The stream's sequence (`Last-Event-ID`). */
  id: number;
  at: string;
  run_id: number;
  /** The run's graph: `analyze`, `guided_analysis`, `prioritize`, `stories`. */
  graph: string;
  /** The graph's step, verb + object: `read_feedback`, `judge_needs`, `write_requests`… */
  step: string;
  kind: WorkKind;
  /** Null: a request or a theme being written, known by its `draft` key until its save maps it to an id. */
  object_id: number | null;
  draft: string | null;
  phase: WorkPhase;
  /** Written by code: codes, numbers, ids; a title the assistant wrote. */
  outcome: Readonly<Record<string, unknown>>;
  call_seq?: number | null;
};

/** `GET /live/work`: the objects worked on now, the results of the last 30 s, the id the stream resumes after. */
export type LiveWorkSnapshot = { now: WorkRow[]; recent: WorkRow[]; last_id: number };

// ── The state ────────────────────────────────────────────────────────────────────────────────────────

/** What a step is doing, or last did, to one object. */
export type ObjectWork = {
  /** The row it comes from: a later row of the same object replaces it, an earlier one never does. */
  id: number;
  run_id: number;
  graph: string;
  step: string;
  phase: WorkPhase;
  /** The row's time (ms since the epoch, the API's clock). */
  since: number;
  outcome: Readonly<Record<string, unknown>>;
  /**
   * Every outcome this run's rows told of the object, merged in row order (a later key wins): what an earlier step
   * found stays readable while a later one works (a reading's needs while its quotes are checked, a draft's request
   * ids while its theme is named, a request's title while it is matched). A row of another run starts it again.
   */
  facts: Readonly<Record<string, unknown>>;
};

/** An object being written, before its save gives it an id (a request, a theme). */
export type DraftWork = ObjectWork & {
  kind: DraftKind;
  draft: string;
  /** When its first row came (ms): a list keeps its drafts in this order, a draft that ends never moves. */
  opened: number;
};

export type LiveWorkState = {
  /** By `objectKey(kind, id)`. */
  objects: Readonly<Record<string, ObjectWork>>;
  /** By `draftKey(run, kind, draft)`: a draft key is the run's own. */
  drafts: Readonly<Record<string, DraftWork>>;
  /** The highest row id folded in: the stream resumes after it. */
  lastId: number;
};

export const EMPTY_WORK: LiveWorkState = { objects: {}, drafts: {}, lastId: 0 };

/** How long a finished step's result is kept (the API's `RECENT_S`): a screen shows what the step found. */
export const RECENT_MS = 30_000;
/**
 * How long a `start` is kept with no row after it: a step never takes this long on one object, so the run that
 * started it is gone (the API closes the objects a run leaves open, `fail` `unfinished`; a killed process cannot).
 */
export const STALE_MS = 15 * 60_000;

export const objectKey = (kind: WorkKind, id: number) => `${kind}:${id}`;
export const draftKey = (runId: number, kind: WorkKind, draft: string) => `${runId}:${kind}:${draft}`;

const isDraftKind = (kind: WorkKind): kind is DraftKind => kind === "request" || kind === "theme" || kind === "story";

/** The facts a row adds to what its object held: merged within one run, started again by another. */
function factsAfter(held: Pick<ObjectWork, "run_id" | "facts"> | undefined, row: WorkRow): Readonly<Record<string, unknown>> {
  return held !== undefined && held.run_id === row.run_id ? { ...held.facts, ...row.outcome } : row.outcome;
}

function workOf(row: WorkRow, since: number, held?: Pick<ObjectWork, "run_id" | "facts">): ObjectWork {
  return {
    id: row.id,
    run_id: row.run_id,
    graph: row.graph,
    step: row.step,
    phase: row.phase,
    since,
    outcome: row.outcome,
    facts: factsAfter(held, row),
  };
}

function without<V>(record: Readonly<Record<string, V>>, key: string): Readonly<Record<string, V>> {
  if (!(key in record)) return record;
  const next = { ...record };
  delete next[key];
  return next;
}

/** A draft's end that says its group was written as several requests: they carry on under their own keys. */
const splitOf = (row: WorkRow) => Array.isArray(row.outcome.split);

/**
 * One row folded in. Idempotent and order-safe per object: a row older than the one an object holds changes
 * nothing, so a snapshot and the stream may overlap. An object with an id takes the row; a draft (no id yet) is
 * kept apart until a save maps it (a row with both an id and the draft's key) or it fails (never saved); a group's
 * draft that ends `split` goes, its requests come under their own keys.
 */
export function applyWork(state: LiveWorkState, row: WorkRow): LiveWorkState {
  const since = Date.parse(row.at);
  const lastId = Math.max(state.lastId, row.id);
  const drafted = row.draft !== null && isDraftKind(row.kind) ? draftKey(row.run_id, row.kind, row.draft) : null;
  if (row.object_id !== null) {
    const key = objectKey(row.kind, row.object_id);
    // a save that maps a draft: the object starts with what the draft held (its title, its counts)
    const held = state.objects[key] ?? (drafted === null ? undefined : state.drafts[drafted]);
    const objects =
      held !== undefined && held.id >= row.id ? state.objects : { ...state.objects, [key]: workOf(row, since, held) };
    const drafts = drafted === null ? state.drafts : without(state.drafts, drafted);
    if (objects === state.objects && drafts === state.drafts && lastId === state.lastId) return state;
    return { objects, drafts, lastId };
  }
  if (drafted === null || row.draft === null || !isDraftKind(row.kind)) {
    return lastId === state.lastId ? state : { ...state, lastId };
  }
  const held = state.drafts[drafted];
  if (held !== undefined && held.id >= row.id) return lastId === state.lastId ? state : { ...state, lastId };
  const gone = row.phase === "fail" || splitOf(row);
  const drafts = gone
    ? without(state.drafts, drafted)
    : { ...state.drafts, [drafted]: { ...workOf(row, since, held), kind: row.kind, draft: row.draft, opened: held?.opened ?? since } };
  return { ...state, drafts, lastId };
}

/** A snapshot folded in, its rows in id order (`now` and `recent` interleave). */
export function applySnapshot(state: LiveWorkState, snapshot: LiveWorkSnapshot): LiveWorkState {
  const rows = [...snapshot.now, ...snapshot.recent].sort((a, b) => a.id - b.id);
  const next = rows.reduce(applyWork, state);
  return snapshot.last_id > next.lastId ? { ...next, lastId: snapshot.last_id } : next;
}

const kept = (work: ObjectWork, nowMs: number) =>
  work.phase === "start" ? nowMs - work.since < STALE_MS : nowMs - work.since < RECENT_MS;

/** What expired dropped: a result older than `RECENT_MS`, a start older than `STALE_MS`. The same state if none. */
export function pruneWork(state: LiveWorkState, nowMs: number): LiveWorkState {
  const objects = Object.entries(state.objects).filter(([, w]) => kept(w, nowMs));
  // a draft lives until its save maps it: only a stale one goes (its run died before saving)
  const drafts = Object.entries(state.drafts).filter(([, w]) => nowMs - w.since < STALE_MS);
  const sameObjects = objects.length === Object.keys(state.objects).length;
  const sameDrafts = drafts.length === Object.keys(state.drafts).length;
  if (sameObjects && sameDrafts) return state;
  return {
    objects: sameObjects ? state.objects : Object.fromEntries(objects),
    drafts: sameDrafts ? state.drafts : Object.fromEntries(drafts),
    lastId: state.lastId,
  };
}

/** When the next entry expires (ms), for one timer; null when nothing will. */
export function nextExpiry(state: LiveWorkState): number | null {
  let next: number | null = null;
  for (const w of Object.values(state.objects)) {
    const at = w.since + (w.phase === "start" ? STALE_MS : RECENT_MS);
    next = next === null ? at : Math.min(next, at);
  }
  for (const w of Object.values(state.drafts)) {
    const at = w.since + STALE_MS;
    next = next === null ? at : Math.min(next, at);
  }
  return next;
}

/** What is being done, or was just done, to one object; null: nothing. */
export function workOn(state: LiveWorkState, kind: WorkKind, id: number): ObjectWork | null {
  return state.objects[objectKey(kind, id)] ?? null;
}

/** The graphs whose work is on screen now: a step going on, or a result of the last `RECENT_MS` (a page's tab says
 * its run is on, the run's own panel says how far). */
export function graphsAtWork(state: LiveWorkState): ReadonlySet<string> {
  const graphs = new Set<string>();
  for (const w of Object.values(state.objects)) graphs.add(w.graph);
  for (const w of Object.values(state.drafts)) graphs.add(w.graph);
  return graphs;
}

/** A feedback's needs being judged now (the step works on needs, each naming its feedback): how many, since when. */
export function judgingOf(state: LiveWorkState, feedbackId: number): { needs: number; since: number } | null {
  let needs = 0;
  let since = Infinity;
  for (const [key, w] of Object.entries(state.objects)) {
    if (!key.startsWith("need:") || w.phase !== "start" || w.facts.feedback_id !== feedbackId) continue;
    needs += 1;
    since = Math.min(since, w.since);
  }
  return needs === 0 ? null : { needs, since };
}

/**
 * René writing a story for one request now (owner, 2026-12-14: the request's panel, its row and the Stories list follow
 * his drafting as the feedback panel follows his reading): the latest step under way among its new story's draft (no
 * id yet, `draft` `request-n`) and the steps on its saved stories (critic, estimate), each naming `request_id`. Null:
 * none under way (the story's row lands through the same event as the chat's card: `story.drafted`).
 */
export function storyDraftingOf(state: LiveWorkState, requestId: number): ObjectWork | null {
  let found: ObjectWork | null = null;
  const consider = (w: ObjectWork) => {
    if (w.phase === "start" && w.facts.request_id === requestId && (found === null || w.id > found.id)) found = w;
  };
  for (const d of Object.values(state.drafts)) if (d.kind === "story") consider(d);
  for (const [key, w] of Object.entries(state.objects)) if (key.startsWith("story:")) consider(w);
  return found;
}

/** A feedback waiting for its reading in a run: its place in the run's order and the queue's length. */
export function queueOf(work: Pick<ObjectWork, "step" | "phase" | "outcome"> | null): { position: number; of: number } | null {
  if (work === null || work.step !== "load_unread_feedback" || work.phase !== "start") return null;
  const position = num(work.outcome.position);
  const of = num(work.outcome.of);
  return position === null || of === null ? null : { position, of };
}

/** An object a save just made from a draft (its row maps the draft to the id), for the API's window. */
export type SavedDraft = { id: number; work: ObjectWork };

/**
 * The requests, themes or stories a save just made from their drafts (their latest row names the draft), oldest
 * first: a list keeps the draft's card in its place, now with its key, until its data holds the new object.
 */
export function savedDraftsOf(state: LiveWorkState, kind: DraftKind): SavedDraft[] {
  const prefix = `${kind}:`;
  return Object.entries(state.objects)
    .filter(([key, w]) => key.startsWith(prefix) && w.phase === "end" && typeof w.outcome.draft === "string")
    .map(([key, work]) => ({ id: Number(key.slice(prefix.length)), work }))
    .sort((a, b) => a.work.since - b.work.since || a.id - b.id);
}

/** The requests or themes being written, in the order they were begun. */
export function draftsOf(state: LiveWorkState, kind: DraftKind): DraftWork[] {
  return Object.values(state.drafts)
    .filter((d) => d.kind === kind)
    .sort((a, b) => a.opened - b.opened || a.run_id - b.run_id || a.draft.localeCompare(b.draft));
}

// ── Parsing ──────────────────────────────────────────────────────────────────────────────────────────

const isRecord = (v: unknown): v is Record<string, unknown> => typeof v === "object" && v !== null && !Array.isArray(v);
const isInt = (v: unknown): v is number => typeof v === "number" && Number.isInteger(v);
const isKind = (v: unknown): v is WorkKind => WORK_KINDS.includes(v as WorkKind);
const isPhase = (v: unknown): v is WorkPhase => WORK_PHASES.includes(v as WorkPhase);

/** A row as the API sends it, checked; null when it is not one (a stream's event is read, never trusted blind). */
export function parseWork(value: unknown): WorkRow | null {
  if (!isRecord(value)) return null;
  const { id, at, run_id, graph, step, kind, object_id, draft, phase, outcome, call_seq } = value;
  if (!isInt(id) || typeof at !== "string" || !isInt(run_id) || typeof graph !== "string") return null;
  if (typeof step !== "string" || !isKind(kind) || !isPhase(phase)) return null;
  if (object_id !== null && !isInt(object_id)) return null;
  if (draft !== null && typeof draft !== "string") return null;
  if (Number.isNaN(Date.parse(at))) return null;
  return {
    id,
    at,
    run_id,
    graph,
    step,
    kind,
    object_id,
    draft,
    phase,
    outcome: isRecord(outcome) ? outcome : {},
    call_seq: isInt(call_seq) ? call_seq : null,
  };
}

/** `GET /live/work`'s answer, each row checked (one that is not a row is left out). */
export function parseSnapshot(value: unknown): LiveWorkSnapshot {
  const record = isRecord(value) ? value : {};
  const rows = (v: unknown) => (Array.isArray(v) ? v.map(parseWork).filter((r): r is WorkRow => r !== null) : []);
  return { now: rows(record.now), recent: rows(record.recent), last_id: isInt(record.last_id) ? record.last_id : 0 };
}

/** Same origin: Traefik routes /api to the API. The stream resumes after the snapshot's `last_id` (`?after=`). */
export const LIVE_WORK_STREAM_URL = "/api/live/stream";

/** A stream event's data (JSON text); null when it is not a row. */
export function parseWorkEvent(data: string): WorkRow | null {
  try {
    return parseWork(JSON.parse(data));
  } catch {
    return null;
  }
}

// ── The lines ────────────────────────────────────────────────────────────────────────────────────────

/**
 * The words the lines are written with, one locale's (`lib/i18n/live-fr.ts`, `live-en.ts`). The mark on screen
 * carries the assistant's name: these lines are what it does (« lit le retour »), never who.
 */
export type LiveWords = {
  /** By step id, verb + object, what the step does to the object (« lit le retour »). */
  steps: Readonly<Record<string, string>>;
  /** A step the table does not name yet. */
  working: string;
  /** A feedback waiting for its reading: its place in the run's order (« en file, 3e sur 12 »). */
  queue: (position: number, of: number) => string;
  /** How long the step has been going on (`elapsed`: code's duration, « 12 s »). */
  since: (elapsed: string) => string;
  /** A request open needs join while the run goes on (« rattache 2 besoins »). */
  attaching: (needs: number) => string;
  /** A saved theme taking requests (« range 2 demandes ici »). */
  assigning: (requests: number) => string;
  /** A request that took needs, once saved (« a grandi · +2 besoins »). */
  grew: (needs: number) => string;
  /** Requests a theme just took (« +2 demandes »). */
  joined: (requests: number) => string;
  /** A new theme's requests, gathered (« 3 réunies »). */
  gathered: (requests: number) => string;
  /** A request being written: what it comes from (code's counts). */
  fromNeeds: (needs: number, accounts: number) => string;
  /** A request being written: the backlog is checked after. */
  matchNext: string;
  /** A story's steps in the chain the list shows (« rédige › relit (INVEST) › corrige › estime »), by step id. */
  chain: Readonly<Record<string, string>>;
  /** After a failure: the data is as it was. */
  unchanged: string;
  /** A nav tab's mark, read by a screen reader after the name: its page's run is on. */
  runOn: string;
  /** The strip a panel shows while the assistant works on its object; the mark and the name come before. */
  strip: {
    /** By kind: « travaille sur cette demande ». */
    working: Readonly<Record<string, string>>;
    done: string;
    failed: string;
    justNow: string;
  };
  /** A failure, by `reason` code. */
  reasons: Readonly<Record<string, string>>;
  /** A failure whose reason the table does not name. */
  failed: string;
  needs: (n: number) => string;
  bugs: (n: number) => string;
  natures: Readonly<Record<string, string>>;
  flagged: string;
  quotesDropped: (n: number) => string;
  quotesKept: string;
  resolutions: Readonly<Record<string, string>>;
  /** A need judged with the documentation's sections cited. */
  documented: string;
  /** A need code decided (the answer was invalid twice). */
  fallback: string;
  /** A need below the floor, decided by code with no call. */
  skipped: string;
  /** A group written as several requests. */
  split: (n: number) => string;
  /** A request kind other than a feature, said after its title (« bug »). */
  requestKinds: Readonly<Record<string, string>>;
  /** A request code completed or wrote. */
  recovered: string;
  saved: string;
  matched: (ref: string) => string;
  unmatched: string;
  requests: (n: number) => string;
  placedIn: (requestKey: string) => string;
  placedNew: string;
  /** A feedback ingest just stored, or one it found already known (the same words from another channel). */
  arrived: string;
  known: string;
  impactLevels: Readonly<Record<string, string>>;
  impact: (level: string, size: string) => string;
  moscow: Readonly<Record<string, string>>;
  cited: (n: number) => string;
  passed: string;
  notPassed: string;
  revisions: (n: number) => string;
  points: (n: number) => string;
  drafted: string;
};

/** What a step does to its object, in product words (« lit le retour »). */
export function stepLabel(step: string, words: LiveWords): string {
  return words.steps[step] ?? words.working;
}

/** What a step going on does, with the count its row carries when it has one (« rattache 2 besoins »). */
export function workingLabel(work: Pick<ObjectWork, "step" | "outcome">, words: LiveWords): string {
  const queue = queueOf({ ...work, phase: "start" });
  if (queue !== null) return words.queue(queue.position, queue.of);
  const attached = num(work.outcome.attached);
  if (work.step === "attach_to_requests" && attached !== null) return words.attaching(attached);
  const requests = num(work.outcome.requests);
  if (work.step === "assign_to_themes" && requests !== null) return words.assigning(requests);
  return stepLabel(work.step, words);
}

const num = (v: unknown): number | null => (typeof v === "number" && Number.isFinite(v) ? v : null);
const str = (v: unknown): string | null => (typeof v === "string" && v !== "" ? v : null);
const word = (table: Readonly<Record<string, string>>, v: unknown): string | null => {
  const code = str(v);
  return code === null ? null : (table[code] ?? null);
};
const joined = (parts: readonly (string | null)[]): string | null => {
  const kept = parts.filter((p): p is string => p !== null);
  return kept.length === 0 ? null : kept.join(", ");
};
const quoted = (title: string) => `« ${title} »`;

function readLine(o: Readonly<Record<string, unknown>>, w: LiveWords): string | null {
  const needs = num(o.needs);
  const bugs = num(o.bugs) ?? 0;
  const nature = needs === null ? word(w.natures, o.nature) : null;
  const counts = needs === null ? null : bugs > 0 ? joined([w.needs(needs - bugs), w.bugs(bugs)]) : w.needs(needs);
  const told = needs !== null && needs - bugs === 0 && bugs > 0 ? w.bugs(bugs) : counts;
  return joined([told ?? nature, o.flagged === true ? w.flagged : null]);
}

function judgedLine(o: Readonly<Record<string, unknown>>, w: LiveWords): string | null {
  const cited = num(o.cited) ?? 0;
  return joined([
    word(w.resolutions, o.resolution),
    cited > 0 ? w.documented : null,
    o.skipped === true ? w.skipped : o.fallback === true ? w.fallback : null,
  ]);
}

function writtenLine(o: Readonly<Record<string, unknown>>, w: LiveWords): string | null {
  if (Array.isArray(o.split)) return w.split(o.split.length);
  const title = str(o.title);
  if (title === null) return null;
  return joined([quoted(title), word(w.requestKinds, o.kind), o.recovered === true ? w.recovered : null]);
}

function endLine(step: string, o: Readonly<Record<string, unknown>>, w: LiveWords): string | null {
  const attached = num(o.attached);
  switch (step) {
    case "save_feedback":
      return o.new === true ? w.arrived : o.new === false ? w.known : null;
    case "read_feedback":
      return readLine(o, w);
    case "check_readings": {
      const dropped = num(o.quotes_dropped) ?? 0;
      return dropped > 0 ? w.quotesDropped(dropped) : w.quotesKept;
    }
    case "judge_needs":
      return judgedLine(o, w);
    case "write_requests":
      return writtenLine(o, w);
    case "save_requests":
    case "attach_to_requests":
      return attached !== null ? w.grew(attached) : w.saved;
    case "match_to_backlog": {
      // `backlog_key` (null: nothing near); `matched`, the rows written before it
      const ref = str(o.backlog_key) ?? str(o.matched) ?? (num(o.matched) === null ? null : String(o.matched));
      return ref === null ? w.unmatched : w.matched(ref);
    }
    case "save_readings":
      return readLine({ needs: o.needs, bugs: 0 }, w);
    case "load_unread_feedback":
      return null; // out of the queue: its reading begins
    case "group_new_themes": {
      const requests = num(o.requests);
      return requests === null ? null : w.requests(requests);
    }
    case "assign_to_themes": {
      const requests = num(o.requests);
      return requests === null ? null : w.joined(requests);
    }
    case "name_themes": {
      const title = str(o.title);
      return title === null ? null : quoted(title);
    }
    case "save_themes": {
      const requests = num(o.requests);
      return attached !== null ? w.joined(attached) : requests !== null ? w.requests(requests) : w.saved;
    }
    case "place_needs": {
      const requestId = num(o.request_id);
      if (requestId !== null) return w.placedIn(`REQ-${requestId}`);
      return str(o.draft) === null ? null : w.placedNew;
    }
    case "assess_impact": {
      const level = word(w.impactLevels, o.impact);
      const size = str(o.effort);
      return level === null || size === null ? null : w.impact(level, size);
    }
    case "propose_moscow":
      return word(w.moscow, o.category);
    case "explain_ranks": {
      const cited = num(o.cited);
      return cited === null ? null : w.cited(cited);
    }
    case "draft": {
      const title = str(o.title);
      return title === null ? w.drafted : quoted(title);
    }
    case "invest_critic":
      return o.passed === true ? w.passed : o.passed === false ? w.notPassed : null;
    case "revise": {
      const revisions = num(o.revisions);
      return revisions === null ? null : w.revisions(revisions);
    }
    case "estimate": {
      const points = num(o.points);
      return points === null ? null : w.points(points);
    }
    default:
      return null;
  }
}

/** What a finished step found, written by code from its outcome (« 1 bug trouvé », « Défaut, documenté »); null
 * for a step still going, or an outcome that says nothing to show. */
export function outcomeLine(work: Pick<ObjectWork, "step" | "phase" | "outcome">, words: LiveWords): string | null {
  if (work.phase === "start") return null;
  if (work.phase === "fail") return word(words.reasons, work.outcome.reason) ?? words.failed;
  return endLine(work.step, work.outcome, words);
}

/** The one line a mark shows: what the step does while it runs, what it found once done. */
export function workLine(work: Pick<ObjectWork, "step" | "phase" | "outcome">, words: LiveWords): string {
  return outcomeLine(work, words) ?? workingLabel(work, words);
}
