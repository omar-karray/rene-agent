/**
 * The run work log's lines in English (R7, ADR-126), the twin of `live-fr.ts`: what a step does to the object on
 * screen, then what it found, written by code from the row's codes and numbers (`lib/live-work.ts`). Its imports
 * name their files whole (`.ts`): `node --test` reads it as it is.
 */

import type { LiveWords } from "../live-work.ts";

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;
const ordinal = (n: number) => {
  const tens = n % 100;
  const suffix = tens >= 11 && tens <= 13 ? "th" : (["th", "st", "nd", "rd"][n % 10] ?? "th");
  return `${n}${suffix}`;
};

export const LIVE_EN: LiveWords = {
  steps: {
    fetch_mailpit: "collects the mail",
    fetch_storage_drops: "collects the app's messages",
    save_feedback: "saves the feedback",
    load_unread_feedback: "queued",
    read_feedback: "reads the feedback",
    check_readings: "checks the quotes",
    save_readings: "saves the reading",
    judge_needs: "judges the needs",
    attach_to_requests: "attaches the needs",
    write_requests: "writes the request",
    save_requests: "saves the request",
    match_to_backlog: "matches against the backlog",
    assign_to_themes: "files requests here",
    group_new_themes: "groups the requests",
    name_themes: "names the theme",
    save_themes: "saves the theme",
    place_needs: "files the need",
    explain_routes: "explains where the need goes",
    assess_impact: "assesses the impact",
    propose_moscow: "proposes a MoSCoW category",
    explain_ranks: "explains the rank",
    draft: "drafts the story",
    invest_critic: "reviews the story (INVEST)",
    revise: "fixes the story",
    estimate: "estimates the story",
  } as Record<string, string>,
  working: "at work",
  queue: (position, of) => `queued, ${ordinal(position)} of ${of}`,
  since: (elapsed) => `for ${elapsed}`,
  attaching: (n) => `attaches ${plural(n, "need", "needs")}`,
  assigning: (n) => `files ${plural(n, "request", "requests")} here`,
  grew: (n) => `grew · +${plural(n, "need", "needs")}`,
  joined: (n) => `+${plural(n, "request", "requests")}`,
  gathered: (n) => `${n} gathered`,
  fromNeeds: (needs, accounts) =>
    accounts > 0 ? `From ${plural(needs, "need", "needs")}, ${plural(accounts, "account", "accounts")}` : `From ${plural(needs, "need", "needs")}`,
  matchNext: "Backlog match next",
  chain: { draft: "drafts", invest_critic: "reviews (INVEST)", revise: "fixes", estimate: "estimates" } as Record<string, string>,
  unchanged: "nothing changed",
  runOn: "is at work on this page",
  strip: {
    working: {
      feedback: "is working on this feedback",
      request: "is working on this request",
      theme: "is working on this theme",
      story: "is working on this story",
    } as Record<string, string>,
    done: "is done",
    failed: "could not finish",
    justNow: "just now",
  },
  reasons: {
    invalid_twice: "unreadable answer twice",
    unfinished: "interrupted",
    decided: "decided meanwhile",
    step_failed: "step failed",
    unloadable: "unreadable, not loaded",
  } as Record<string, string>,
  failed: "did not finish",
  needs: (n) => (n === 0 ? "no need" : plural(n, "need", "needs")),
  bugs: (n) => plural(n, "bug found", "bugs found"),
  natures: { question: "a question", praise: "praise", other: "no need" } as Record<string, string>,
  flagged: "suspicious instruction set aside",
  quotesDropped: (n) => plural(n, "quote dropped", "quotes dropped"),
  quotesKept: "quotes checked",
  resolutions: {
    exists: "already possible",
    known_limit: "known limit",
    shipped: "already shipped",
    defect: "defect",
    new: "new",
  } as Record<string, string>,
  documented: "documented",
  fallback: "decided by default",
  skipped: "below the floor",
  split: (n) => `into ${plural(n, "request", "requests")}`,
  requestKinds: { bug: "bug" } as Record<string, string>,
  recovered: "completed by code",
  saved: "saved",
  matched: (ref) => `in the backlog: ${ref}`,
  unmatched: "nothing close",
  requests: (n) => plural(n, "request", "requests"),
  placedIn: (key) => `filed into ${key}`,
  placedNew: "new request proposed",
  arrived: "new feedback",
  known: "already known",
  impactLevels: {
    minimal: "minimal",
    low: "low",
    medium: "medium",
    high: "high",
    massive: "massive",
  } as Record<string, string>,
  impact: (level, size) => `${level} impact, size ${size}`,
  moscow: { must: "Must", should: "Should", could: "Could", wont: "Won't" } as Record<string, string>,
  cited: (n) => (n === 0 ? "no citation" : plural(n, "citation", "citations")),
  passed: "INVEST criteria met",
  notPassed: "to revise",
  revisions: (n) => plural(n, "revision", "revisions"),
  points: (n) => plural(n, "point", "points"),
  drafted: "story drafted",
};
