/**
 * « Analyser les retours » in the assistant's chat, in English: the twin of `guided-fr.ts` (TC.37, rev 2 layer 4a). Imports as
 * there.
 */

import type { GuidedFound, GuidedWords, RereadFailure } from "../guided";
import { BRAND } from "../brand.ts"; // with its extension: `node --test` loads it
import { keyList } from "../heard.ts"; // with its extension: `node --test` loads it

const count = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

function total(f: GuidedFound): string {
  const parts = [
    f.joins ? `${f.joins} ${f.joins > 1 ? "join" : "joins"} existing requests` : "",
    f.creates ? `${f.creates} new ${f.creates > 1 ? "requests" : "request"}` : "",
  ].filter(Boolean);
  const detail = parts.length ? ` (${parts.join(", ")})` : "";
  if (f.needs === 0) return `I analysed ${f.feedback} feedback: nothing to place.`;
  return `I analysed ${f.feedback} feedback and found ${count(f.needs, "need", "needs")}${detail}.`;
}

function aside(later: number, excluded: number): string {
  const parts = [later ? `${later} kept for later` : "", excluded ? `${excluded} with no follow-up` : ""].filter(Boolean);
  return `Among them: ${parts.join(", ")}.`;
}

export const GUIDED_EN = {
  said: {
    apply: "Validate",
    edit: (title: string) => `Edit: « ${title} »`,
    edit_need: (statement: string | null, kind: string | null) =>
      statement !== null ? `Edit the need: « ${statement} »${kind ? ` (${kind})` : ""}` : `Edit the need: ${kind ?? ""}`,
    reject: "Ignore",
    reread: "Reanalyse",
    later: "Later",
    excluded: "No follow-up",
    skip: "Skip",
    stop: "Stop",
    resume: "Resume",
    yes: "Yes",
    no: "No",
    scopeNew: "The new ones",
    scopePartial: "The partial ones",
  },
  choices: {
    scopeNew: (n: number) => (n > 1 ? `The ${n} new ones` : "The new one"),
    scopePartial: (p: number) => (p > 1 ? `The ${p} partial ones` : "The partial one"),
  },
  kinds: { feature: "feature", bug: "bug" },
  refused: {
    not_on_screen: "This proposal is no longer the one on screen: the session moved on since. Here is the current proposal.",
    nothing_waiting: "No proposal is waiting for your decision.",
    not_paused: "The session is not stopped: nothing to resume.",
    busy: "A step of the analysis is already running (here, in the Flux panel or elsewhere). Try again in a moment, once it is done.",
    title: "This title could not be kept: nothing was applied.",
    unavailable: "The guided analysis is not available here.",
    statement: "This rewording could not be kept: nothing was applied.",
    stage_word: "Tell me what is wrong: change a need in the card or the panel, or keep this feedback for later.",
    route: "This need is not on the card: nothing changed.",
    no_change: "I cannot find this change: nothing to note.",
  },
  refusedAbout: {
    claimed: (keys: string, n: number) =>
      `${keys} ${n > 1 ? "are" : "is"} being analysed by another user: try again once ${n > 1 ? "they are" : "it is"} free.`,
    not_found: (keys: string, n: number) => `I cannot find ${keys}: could you check the ${n > 1 ? "numbers" : "number"}?`,
    hors_analyse: (keys: string, n: number) =>
      `${keys} ${n > 1 ? "are" : "is"} out of the analysis. Do you want me to bring ${n > 1 ? "them" : "it"} back in to analyse ${n > 1 ? "them" : "it"}?`,
  },
  titleProblems: {
    empty: "the title is empty.",
    too_long: "the title is too long.",
    unchanged: "the title is the proposed one.",
    not_editable: "this proposal has no title to edit.",
  } as Record<string, string>,
  answered: {
    needEdited: "I have taken your edit of the need into account: here is where I propose it goes now.",
    placed: (need: string, request: string) => `Done: the need « ${need} » joins ${request}.`,
    bug: (need: string, request: string) =>
      `Done: the bug « ${need} » joins ${request}; you will find it sorted by severity in Prioritization › Bugs.`,
    created: (title: string, edited: boolean) => `Done: the request « ${title} » is created${edited ? " with your title" : ""}.`,
    applied: "Proposal applied.",
    edited: "Proposal applied with your title.",
    rejected: "Proposal ignored.",
    skipped: (left: number | null) =>
      left === 1
        ? "Feedback skipped: its remaining need is kept for later."
        : `Feedback skipped: its ${left === null ? "" : `${left} `}remaining needs are kept for later.`,
    stale: "The proposal was stale (the analysis changed meanwhile): nothing was applied.",
    done: "Already done by you: nothing more to apply.",
    reread: (key: string) => `I am reading ${key} again…`,
    later: "Noted, I keep it for later: it will come back with the waiting needs.",
    excluded: "Understood, this need has no follow-up: I will not propose it again.",
    replaced: "I replace this proposal with mine:",
    byOther: "Another user just decided this need: nothing was applied.",
  },
  started: {
    analysed: (done: string, n: number, taken: string) =>
      `${done} ${n > 1 ? "are" : "is"} already analysed: so I take care of ${taken}.`,
    order: (keys: string) => `I analyse ${keys}, in that order.`,
    scope: {
      new: (n: number) => `I analyse the ${n} new feedback.`,
      partial: (n: number) => `I take up the ${n} partial feedback.`,
    },
  },
  dismissed: "Understood: I leave it as it is.",
  thisFeedback: "this feedback",
  queued: (waiting: string, named: string) =>
    `A proposal on ${waiting} still waits for your decision: ${named} will be analysed right after.`,
  following: "Next feedback.",
  took: (key: string, again: boolean, what: string) => `${again ? `I read ${key} again` : `I analysed ${key}`}: ${what}`,
  found: (needs: number) => `I find ${count(needs, "need", "needs")} in it.`,
  bug: (needs: number) => `it's a bug, I find ${count(needs, "need", "needs")} in it.`,
  first: "Let's start with the first.",
  nothing: "nothing to propose.",
  praise: "it's a compliment 🙂",
  happy: "is happy:",
  flaggedNow: "Careful: this feedback holds instructions aimed at me. I ignore them.",
  readFailed: (key: string) => `I could not read ${key} properly, even after a second try: it stays new, nothing is lost.`,
  another: "This feedback has another proposal:",
  claimed: (key: string) => `${key} is being analysed by another user: I move on to the next one.`,
  total,
  aside,
  flaggedEnd: (keys: string) =>
    `${keys} held instructions aimed at me: I ignored them, and nothing is written from those words.`,
  done: "The queue is done.",
  nothingLeft: "No feedback to analyse: all of it is analysed.",
  progress: (taken: number, total: number) => `Feedback ${taken} of ${total}`,
  step: (step: number, steps: number) => `Proposal ${step} of ${steps}`,
  notes: {
    read_failed: "I could not read this feedback properly, even after a second try: it stays new, nothing is lost.",
    kept: "This feedback holds a need you already validated: I keep your reading and do not read it again. I only propose its needs still open.",
    nothing_to_place: "Nothing to place: this feedback asks for nothing.",
    flagged: "Flagged feedback (suspicious instruction): nothing is written from its words.",
    flagged_only: "Its needs join no existing request: they stay open.",
    recovered: "The model did not answer after two tries: code completed this request.",
    settled_meanwhile: "Its needs were placed meanwhile: nothing left to place.",
  },
  paused: {
    po: "Session stopped: « Resume » comes back where you were.",
    provider: "The model server is not answering for now: as soon as it answers, « Resume » reads the same feedback again.",
    quiet: "A few feedback passed with nothing to propose: « Resume » goes on with the queue.",
    between: "« Next feedback » goes on with the queue.",
  },
  remaining: (left: number) => `${count(left, "feedback is", "feedback are")} left in the queue.`,
  crashed: (key: string | null) =>
    `The analysis of ${key ?? "this feedback"} stopped midway, but nothing is lost: « Resume » runs it again.`,
  waitingModel: "The model is finishing another user's analysis: I start as soon as it is free.",
  rereadFailed: (key: string, reason: RereadFailure | null) =>
    `Reading ${key} again did not work${reason === "read_invalid" ? ": the reading was not valid, even after a second try" : ""}. Nothing is lost, the previous proposal still waits.`,
  ask: {
    scope: (n: number, p: number, keys: string) =>
      `${n} new and ${p} partial feedback are waiting (${keys}). Shall I start with the new ones, or take up the partial ones first?`,
    reanalyse: (keys: string, n: number) =>
      `${keys} ${n > 1 ? "are" : "is"} already analysed. Do you want me to analyse ${n > 1 ? "them" : "it"} again?`,
    reanalyseNeed: (need: string, key: string) =>
      `You had validated the need « ${need} » of ${key}. Do you want me to read it again anyway? Nothing will change without your agreement.`,
    aside: "Do you want to keep it for later, or give it no follow-up?",
  },
  tally: {
    applied: (n: number) => `${n} applied`,
    edited: (n: number) => `${n} edited`,
    rejected: (n: number) => `${n} ignored`,
    skipped: (n: number) => `${n} skipped`,
    stale: (n: number) => `${n} stale`,
    reread: (n: number) => `${n} reanalysed`,
    done: (n: number) => `${n} done by you`,
    later: (n: number) => `${n} kept for later`,
    excluded: (n: number) => `${n} with no follow-up`,
    replaced: (n: number) => `${n} replaced`,
  },
  tallyLabel: "Your decisions",
  passedLabel: "Without your decision",
  hints: {
    skip: "Skip to the next feedback: its remaining needs are kept for later.",
    stop: "Stop the session: « Resume » comes back where you were.",
    resume: "Resume the session where you left it.",
  },
  card: {
    replacedBy: (what: string) => `Replaced by the next proposal: ${what}. Nothing was applied here.`,
    refusedChoice: "This choice does not apply to this proposal: nothing was applied.",
    refusedNeed: "This rewording could not be kept: nothing was applied.",
  },
  keys: (keys: string[]) => keyList(keys, "and"),
  stage: {
    waiting: `${BRAND.name}'s analysis waiting`,
    stepOf: { needs: "step 1 of 2: the needs", routes: "step 2 of 2: where they go" },
    chip: { waiting: "waiting", validated: "validated", ended: "done" },
    validated: {
      title: (key: string) => `Needs of ${key} validated`,
      sub: (mine: number) => (mine > 0 ? `${mine} reworded by you` : ""),
    },
    ended: {
      title: (key: string) => `Analysis of ${key} done`,
      sub: (needs: number, c: { placed: number; later: number; excluded: number; answered: number; stale: number }) =>
        [
          count(needs, "need", "needs"),
          c.placed ? `${c.placed} placed` : "",
          c.later ? `${c.later} later` : "",
          c.excluded ? `${c.excluded} no follow-up` : "",
          c.answered ? `${c.answered} already covered` : "",
        ]
          .filter(Boolean)
          .join(" · "),
    },
    endRow: {
      joins: "joins",
      opens: "opens",
      later: "later, with the needs to settle",
      excluded: "no follow-up",
      moved: "moved meanwhile: nothing applied",
      answered: { exists: "no request: already possible", shipped: "no request: already shipped" },
    },
    panelTitle: (stage: "needs" | "routes") => `Analysis with ${BRAND.name} · step ${stage === "needs" ? 1 : 2} of 2`,
    panelHint: {
      needs: "The needs are settled here or in the chat: it is the same reading.",
      routes: "Where each need goes: the same choice as in the chat.",
    },
    validateNeeds: "Validate the needs",
    validateRoutes: (n: number) => (n > 1 ? `Validate the ${n}` : "Validate"),
    later: "Later",
    more: "Other choices",
    reread: "Reanalyse",
    exclude: "Take the feedback out of the analysis",
    hints: {
      reread: "Read this feedback again: its needs are read anew, those you kept stay.",
      exclude: "It will not be proposed again; « Back into the analysis » takes it back.",
      later: "Keep this feedback for later: its needs come back with the needs to settle.",
      laterRoutes: "Keep these needs for later, without placing them.",
    },
    next: (key: string | null) => (key ? `Next feedback · ${key}` : "Finish the queue"),
    stopHere: "Stop here",
    stopped: "All right, we stop here.",
    joins: (request: string) => `can join ${request}`,
    leaves: (from: string, to: string) => `can leave ${from} to join ${to}`,
    newRequest: (kind: string) => `a new request (${kind})`,
    laterRoute: "later",
    excludedRoute: "no follow-up",
    answeredRoute: { exists: "already possible", shipped: "already shipped" },
    why: "Why",
    whyAside: {
      no_request: "No request close, and none written for it.",
      flagged: "Flagged feedback: nothing is written from its words.",
    },
    yours: "your choice",
    backToRene: `Back to ${BRAND.name}'s proposal`,
    destination: "Destinations",
    another: "Another request…",
    anotherHint: "@key or words",
    noMatch: "No request of this kind matches.",
    canJoin: "can join",
    stays: "stays in",
    movedNow: {
      request: "Placed meanwhile, « Validate » leaves it be: it is in",
      excluded: "Set to no follow-up meanwhile: « Validate » leaves it be.",
    },
    answered: { exists: "Already possible", shipped: "Already shipped" },
    answeredHint: "No request: the documentation already answers it. Nothing is written.",
    routes: {
      open: "Place",
      openHint: "Choose where this need goes: a request, a new one, later or no follow-up.",
      close: "Close",
      alone: (request: string) =>
        `This is the only need of ${request}: it cannot leave without emptying it. Merge the requests instead.`,
    },
    kindLabel: "Type",
    titleBy: (rene: boolean) => (rene ? `Request title, proposed by ${BRAND.name}` : "Request title"),
    themeNone: "none · optional",
    newOne: "A new request",
    nowhere: "Nowhere for now",
    theme: "Theme",
    noTheme: "No theme",
    titleLabel: "Title",
    evidence: (n: number) => count(n, "feedback", "feedback"),
    aside: {
      reason: (by: "po" | "rene" | null, day: string, why: "no_request" | "flagged" | null) =>
        `Kept for later${by === "rene" ? ` by ${BRAND.name}` : by === "po" ? " by you" : ""} on ${day}${
          why === "no_request" ? ": no request close" : why === "flagged" ? ": flagged feedback" : ""
        }.`,
      settle: `Place it yourself, or with ${BRAND.name}.`,
      whereTo: "Where does this need go?",
      file: "Place",
      withRene: `Settle with ${BRAND.name}`,
    },

    menu: {
      label: (n: number) => `Actions on need ${n}`,
      judge: "Judge otherwise",
      remove: "Remove this need",
      removeHint: `${BRAND.name} is told; « Undo » puts it back.`,
      add: "Add a need",
      addHint: "Quote the feedback: select its words in the message",
    },
    said: {
      validate: "Validate the needs",
      validateRoutes: (n: number) => (n > 1 ? `Validate the ${n}` : "Validate"),
      later: "Later",
      reread: "Reanalyse",
      exclude: "Take the feedback out of the analysis",
      route: (n: number, where: string) => `Need ${n}: ${where}`,
      removed: (n: number) => `Remove need ${n}`,
      judged: (n: number, verdict: string) => `Need ${n}: « ${verdict} »`,
      added: "Add a need",
    },
    told: {
      needsValidated: (needs: number) => `Needs validated: ${needs}. Here is where I propose to place them.`,
      routedOne: (n: number, where: string, byRene: boolean) =>
        byRene ? `Need ${n}: I take my proposal back.` : `Need ${n}: ${where}, as you say.`,
      newTitle: (n: number, title: string) =>
        `Need ${n}: a new request, as you say. I propose the title « ${title} »; it is edited in the panel.`,
      ended: (parts: string[]) => `Done: ${parts.join(", ")}.`,
      nothingFiled: (parts: string[]) => `Nothing to place: ${parts.join(", ")}.`,
      endPart: {
        joins: (n: number, request: string) => `need ${n} joins ${request}`,
        opens: (n: number, request: string) => `need ${n} opens ${request}`,
        waits: (n: number) => `need ${n} waits`,
        excluded: (n: number) => `need ${n} has no follow-up`,
        moved: (n: number) => `need ${n} had changed meanwhile: nothing applied`,
        answered: (n: number, words: string) => `need ${n} stays without a request: ${words}`,
      },
      settledMeanwhile: (key: string) => `Nothing left to place for ${key}: its needs were placed meanwhile.`,
      keptLater: (key: string, aside: number) =>
        `${key} kept for later: ${aside > 1 ? `its ${aside} needs come back` : "its need comes back"} with the needs to settle.`,
      excluded: (key: string) => `${key} is out of the analysis: I will not propose it again.`,
      noted: {
        edit_need: (n: number) => `Noted: you reworded need ${n}.`,
        kind: (n: number, kind: string) => `Noted: need ${n} is now ${kind === "bug" ? "a bug" : "a feature"}.`,
        delete_need: (n: number) => `Need ${n} removed.`,
        add_need: (n: number, words: string) => `Need ${n} added by you: « ${words} ».`,
        judge_need: (n: number, verdict: string) => `Noted: you judge need ${n} « ${verdict} ».`,
        split_need: (n: number) => `Noted: you split need ${n} in two.`,
        later: (n: number, key: string) => `Need ${n}: later, as you say. It comes back with the needs to settle of ${key}.`,
        excluded: (n: number) => `Need ${n}: no follow-up, as you say.`,
        undo: (n: number) => `Undone: need ${n} is as it was.`,
        other: "Noted.",
      },
      needsAsk: "Read them: validate them as they are, or change one here or in the panel.",
    },
  },
} satisfies GuidedWords;
