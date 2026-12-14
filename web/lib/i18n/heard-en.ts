/**
 * The assistant's « after » lines in English: the twin of `heard-fr.ts` (rev 2 layer 2, L7.2). Imports as there.
 */

import type { ChangeOperation } from "../changes";
import { alarmLine, bugHeardLine, isBugEvent } from "../bug-lines.ts";
import { keyList, type EditedPart, type Heard, type HeardWords } from "../heard.ts"; // with its extension: `node --test` loads it
import { BUG_EN } from "./bug-en.ts";
import { factsOfHeard, organiseLine, undoneLine } from "../organise-lines.ts";
import { ORGANISE_EN } from "./organise-en.ts";

/** A change's own « C'est fait » / « C'est annulé » line (§4.1 C, §2.2 D), when the feed kept its detail (rev 2 layer 4b). */
function told(h: Heard, undone: boolean): string | null {
  if (h.operation === null || h.detail === null) return null;
  const facts = factsOfHeard(h.operation, h.detail);
  return undone ? undoneLine(facts, ORGANISE_EN) : organiseLine(facts, ORGANISE_EN);
}

const OPERATIONS: Record<ChangeOperation, string> = {
  rename: "rename",
  merge: "merge",
  move: "move",
  delete: "delete",
  place: "need placed",
  reanalyse: "reread",
  reprioritize: "priority change",
  create: "request created",
  release: "need set aside",
  exclude: "taken out of the analysis",
  include: "back in the analysis",
  create_theme: "theme created",
  merge_theme: "themes merged",
  delete_theme: "theme deleted",
  edit_need: "need reworded",
  split_need: "need split",
  merge_needs: "needs merged",
  add_need: "need added",
  delete_need: "need deleted",
  judge_need: "need judged",
  bug_status: "bug status",
  bug_severity: "bug severity",
  reclassify: "kind changed",
};

const keys = (h: Heard) => keyList(h.refs, "and");

/** A story edit's parts, as the PO's line names them. */
const PARTS: Record<EditedPart, string> = {
  title: "the title",
  description: "the description",
  criteria: "the criteria",
  points: "the points",
};
const change = (h: Heard) => (h.operation ? OPERATIONS[h.operation] : "change");

function line(h: Heard): string {
  if (isBugEvent(h)) return bugHeardLine(h, BUG_EN); // a bug's sheet: its own lines (§5.2)
  const story = h.refs[0] ?? "";
  switch (h.type) {
    case "run.finished": // an analysis made bugs S1 (§5.2 LB.5): one alarm each
      return (h.alarms ?? []).map((a) => alarmLine(BUG_EN, a.feedback, a.request)).join(" ");
    case "change.applied":
      return told(h, false) ?? `Done: ${change(h)} (${keys(h)})${h.proposed ? ", as I proposed" : ""}.`;
    case "change.undone":
      return told(h, true) ?? `Undone: ${change(h)} (${keys(h)}).`;
    case "proposal.decided":
      return h.status === "stale"
        ? `The proposal on ${keys(h)} was stale (the analysis changed meanwhile): nothing was applied.`
        : `Understood, I leave everything as it is: nothing changed (${keys(h)}).`;
    case "story.drafted":
      return h.again ? `I rewrote ${story}: it awaits your approval.` : `Story ${story} is ready: it awaits your approval.`;
    case "story.rejected": // an event from before migration 0038
      return `Story ${story} rejected: nothing was sent to Plane.`;
    case "story.set_aside":
      return `${story} is set aside: it stays in Stories, “Set aside”, and you can take it back whenever you like.`;
    case "story.taken_back":
      return `${story} is taken back: it awaits your approval.`;
    case "story.pushed":
      return `Sent: story ${story} is in Plane${h.planeRef ? `, ${h.planeRef}` : ""}.`;
    case "story.push_failed":
      return `Sending ${story} to Plane did not go through, but nothing is lost: you can try again with « Retry sending ».`;
    case "story.edited":
      return h.fields?.length
        ? `Noted: you changed ${keyList(h.fields.map((f) => PARTS[f]), "and")} of ${story}.`
        : `Noted: story ${story} is edited, it awaits your approval.`;
    case "story.deleted":
      return `Done: story ${story} is deleted. You can bring it back with « Undo ».`;
    case "story.restored":
      return `Done: story ${story} is back.`;
  }
}

export const HEARD_EN: HeardWords = {
  during: "Meanwhile",
  region: "What you did elsewhere",
  dismiss: "Hide this line",
  line,
};
