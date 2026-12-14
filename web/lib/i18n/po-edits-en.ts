/**
 * The PO's edits in the side panel, in English (R5): the twin of `po-edits-fr.ts`, walked by `lib/po-edits.test.ts`.
 * Generated content (the need's sentence, a title) stays French; these are the product's own words.
 */

import type { NeedAside } from "../changes";
import type { PoEditWords } from "../po-edits";

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;
const ASIDE: Record<NeedAside, string> = { later: "it comes back later", excluded: "no follow-up" };

export const PO_EDITS_EN: PoEditWords = {
  lines: {
    named: (key, title) => `${key} “${title}”`,
    kinds: { feature: "feature", bug: "bug" },
    statuses: { to_triage: "to triage", to_fix: "to fix", wont_fix: "won't fix" },
    codeSeverity: "the computed one",
    reworded: (feedback, statement) => `Need of ${feedback} reworded: “${statement}”`,
    rekinded: (feedback, before, after) => `Need of ${feedback}: ${before} becomes ${after}`,
    added: (feedback, statement) => `New need in ${feedback}: “${statement}”`,
    deleted: (feedback, statement) => `Need of ${feedback} deleted: “${statement}”`,
    split: (feedback, first, second) => `Need of ${feedback} split in two: “${first}” and “${second}”`,
    merged: (feedback, absorbed, statement) => `Two needs of ${feedback} are now one: “${absorbed}” joins “${statement}”`,
    released: (feedback, from, choice) =>
      `Need of ${feedback} taken out of ${from ?? "its request"}${choice ? `: ${ASIDE[choice]}` : ""}`,
    returned: (feedback, to) => (to ? `Need of ${feedback} back in ${to}` : `Need of ${feedback} open again`),
    out: (feedback) => `${feedback} taken out of the analysis: its needs stay where they are`,
    in: (feedback) => `${feedback} back in the analysis`,
    reclassified: (request, before, after) => `${request}: ${before} becomes ${after}`,
    themesMerged: (absorbed, into, requests, total) =>
      `${absorbed} merged into ${into}: ${plural(requests, "request moved", "requests moved")}${
        total === null ? "" : `, ${plural(total, "request", "requests")} in all`
      }`,
    themeDeleted: (theme) => `Theme ${theme} deleted`,
    themeCreated: (theme, members) => `Theme ${theme} created${members ? ` with ${members}` : ""}`,
    severity: (request, after, before) => `${request}: severity ${after} (was ${before})`,
    status: (request, after) => `${request}: ${after}`,
    note: (note) => ` · “${note}”`,
    and: "and",
  },
  titles: {
    edit_need: (key) => `Reword ${key}`,
    add_need: (key) => `Add a need to ${key}`,
    delete_need: (key) => `Delete ${key}`,
    split_need: (key) => `Split ${key} in two`,
    merge_needs: (key) => `Merge ${key} with another need`,
    release: (key) => `Take ${key} out of its request`,
    exclude: (key) => `Take ${key} out of the analysis`,
    include: (key) => `Put ${key} back in the analysis`,
    reclassify: (key) => `Change the type of ${key}`,
    merge_theme: (key) => `Merge ${key} with another theme`,
    delete_theme: (key) => `Delete theme ${key}`,
    create_theme: () => "New theme",
    bug_severity: (key) => `Severity of bug ${key}`,
    bug_status: (key) => `Status of bug ${key}`,
  },
  hints: {
    edit_need: "Your sentence shows instead of the analysis's, which is kept; a new reading does not replace it.",
    add_need:
      "A need the analysis did not read. It rests on the customer's words, copied as they are; it then waits to be placed, like any open need.",
    delete_need:
      "The need is not in this feedback: it is deleted, and its request loses it. “Undo” in the history brings it back, with its key and its place.",
    split_need:
      "The first part stays this need (its key, its place); the second becomes a new need, in the same place. Each part keeps its quotes.",
    merge_needs:
      "Two needs of the same feedback become one: this one keeps its key and place, the other disappears and its quotes join it.",
    release:
      "The need leaves its request. “Later”: it comes back with the waiting needs. “No follow-up”: it stays out, unless you bring it back.",
    exclude:
      "The feedback is no longer offered to the analysis. What was read in it stays where it is: to undo a need, use its menu.",
    include: "The feedback goes back into the analysis queue; the next analysis takes it.",
    reclassify:
      "A feature is ranked by RICE, a bug is triaged by severity. Its needs change type with it; what you had set stays in the history.",
    merge_theme:
      "The removed theme's requests join the one you keep; the removed theme is deleted. A new analysis keeps this grouping.",
    delete_theme: "Only an empty theme can be deleted: if it still holds requests, merge it instead.",
    create_theme: "A theme you name, from the requests you pick. A new analysis keeps it, with its requests.",
    bug_severity: "Your severity shows beside the computed one, which stays visible. “The computed one” removes yours.",
    bug_status: "“To fix” puts it in the sprint's bug reserve; “Won't fix” asks for your reason.",
  },
  confirm: {
    edit_need: "Save",
    add_need: "Add the need",
    delete_need: "Delete the need",
    split_need: "Split",
    merge_needs: "Merge",
    release: "Take the need out",
    exclude: "Take out of the analysis",
    include: "Put back in the analysis",
    reclassify: "Change the type",
    merge_theme: "Merge",
    delete_theme: "Delete the theme",
    create_theme: "Create the theme",
    bug_severity: "Save",
    bug_status: "Save",
  },
  problems: {
    short: (min) => `At least ${min} characters.`,
    too_long: (max) => `At most ${max} characters.`,
    unchanged: "That is already the sentence shown.",
    no_quote: "At least one quote of the customer is needed.",
    too_many_quotes: (max) => `At most ${max} quotes.`,
    empty: "The label is empty.",
    no_request: "Pick at least one request.",
    no_reason: "Say why it won't be fixed.",
  },
  need: {
    name: (n, feedback) => `need #${n} of ${feedback}`,
    reword: "Reword",
    rewordLabel: (need) => `Reword ${need}`,
    more: (need) => `More actions on ${need}`,
    keys: "Enter saves · Esc cancels",
    save: "Save",
    saving: "Saving…",
    cancel: "Cancel",
  },
  marked: {
    added: "added by you",
    end: "end",
    removed: "removed",
    describe: ({ agent, person, deleted }, name) => {
      if (agent === 0 && deleted === 0) return "Written by you.";
      const changes = [
        person > 0 && `${plural(person, "word", "words")} added by you`,
        deleted > 0 && `${plural(deleted, "word", "words")} removed`,
      ].filter(Boolean);
      return `Written by ${name}${changes.length ? `; ${changes.join(", ")}` : ""}.`;
    },
    yourWords: (n) => `${plural(n, "word", "words")} of yours`,
  },
  title: { keys: "Enter saves · Esc cancels" },
  menu: {
    split: "Split in two…",
    merge: "Merge with another need…",
    release: (request) => `Take out of ${request}…`,
    delete: "Delete the need…",
    exclude: "Take out of the analysis…",
    include: "Put back in the analysis…",
    mergeTheme: "Merge with another theme…",
    deleteTheme: "Delete the theme…",
  },
  add: {
    button: "Add a need",
    kind: "Type",
    statement: "The need, in your words",
    quotes: "The customer's words",
    quotesHint: "Copied from the message, as they are: one quote per line, three at most.",
    fromSelection: "Taken from the words you had selected in the message.",
  },
  split: {
    first: (n) => `Part 1: stays need #${n}`,
    second: "Part 2: a new need",
    statement: "The sentence",
    quotes: "Its quotes (one per line)",
  },
  merge: { other: "The other need of this feedback", statement: "The merged need's sentence" },
  release: {
    later: "Later",
    laterHint: "It comes back with the waiting needs, at the next analysis.",
    excluded: "No follow-up",
    excludedHint: "It stays out, unless you bring it back.",
  },
  kind: { change: "Change the type", changeLabel: (request) => `Change the type of ${request}` },
  theme: {
    more: (theme) => `More actions on ${theme}`,
    other: "Other theme",
    keep: "Theme kept",
    keepThis: (key) => `Keep ${key}`,
  },
  create: {
    button: "New theme",
    label: "Label",
    requests: "Its requests",
    search: "Filter the requests",
    none: "No request matches.",
    chosen: (n) => (n === 0 ? "No request picked" : plural(n, "request picked", "requests picked")),
    outside: "no theme",
    summary: "Summary, in one sentence (optional)",
  },
  bug: {
    change: "Change",
    severityLabel: (request) => `Change the severity of ${request}`,
    statusLabel: (request) => `Change the status of ${request}`,
    severity: "Severity",
    code: (severity) => `The computed one (${severity})`,
    note: "Your note (optional)",
    reason: "Your reason",
    status: "Status",
  },
  done: {
    line: (text) => `Done: ${text}.`,
    undo: "Undo",
    undoing: "Undoing…",
    undone: "Undone: everything is back as it was.",
    dismiss: "Hide",
  },
};
