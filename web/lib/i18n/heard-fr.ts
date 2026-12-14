/**
 * The assistant's « after » lines in French (rev 2 layer 2, L7.2; conversation map §7): what it says, by code, when
 * the PO acts on a card or elsewhere than in the open conversation. Warm and short, « vous », keys only (rule 11). The
 * English twin is `heard-en.ts`; both are walked per kind and outcome by `lib/heard.test.ts`. Its imports name their
 * files whole (`.ts`): `node --test` reads it as it is.
 */

import type { ChangeOperation } from "../changes";
import { alarmLine, bugHeardLine, isBugEvent } from "../bug-lines.ts";
import { keyList, type EditedPart, type Heard, type HeardWords } from "../heard.ts"; // with its extension: `node --test` loads it
import { BUG_FR } from "./bug-fr.ts";
import { factsOfHeard, organiseLine, undoneLine } from "../organise-lines.ts";
import { ORGANISE_FR } from "./organise-fr.ts";

/** A change's own « C'est fait » / « C'est annulé » line (§4.1 C, §2.2 D), when the feed kept its detail (rev 2 layer 4b). */
function told(h: Heard, undone: boolean): string | null {
  if (h.operation === null || h.detail === null) return null;
  const facts = factsOfHeard(h.operation, h.detail);
  return undone ? undoneLine(facts, ORGANISE_FR) : organiseLine(facts, ORGANISE_FR);
}

const OPERATIONS: Record<ChangeOperation, string> = {
  rename: "renommage",
  merge: "fusion",
  move: "déplacement",
  delete: "suppression",
  place: "rangement du besoin",
  reanalyse: "relecture",
  reprioritize: "changement de priorité",
  create: "création de la demande",
  release: "mise de côté du besoin",
  exclude: "retrait de l'analyse",
  include: "retour dans l'analyse",
  create_theme: "création du thème",
  merge_theme: "fusion de thèmes",
  delete_theme: "suppression du thème",
  edit_need: "reformulation du besoin",
  split_need: "découpage du besoin",
  merge_needs: "fusion de besoins",
  add_need: "ajout d'un besoin",
  delete_need: "suppression du besoin",
  judge_need: "verdict sur le besoin",
  bug_status: "statut du bug",
  bug_severity: "sévérité du bug",
  reclassify: "changement de type",
};

const keys = (h: Heard) => keyList(h.refs, "et");

/** A story edit's parts, as the PO's line names them. */
const PARTS: Record<EditedPart, string> = {
  title: "le titre",
  description: "la description",
  criteria: "les critères",
  points: "les points",
};
const change = (h: Heard) => (h.operation ? OPERATIONS[h.operation] : "modification");

function line(h: Heard): string {
  if (isBugEvent(h)) return bugHeardLine(h, BUG_FR); // a bug's sheet: its own lines (§5.2)
  const story = h.refs[0] ?? "";
  switch (h.type) {
    case "run.finished": // an analysis made bugs S1 (§5.2 LB.5): one alarm each
      return (h.alarms ?? []).map((a) => alarmLine(BUG_FR, a.feedback, a.request)).join(" ");
    case "change.applied":
      return told(h, false) ?? `C'est fait : ${change(h)} (${keys(h)})${h.proposed ? ", comme je l'avais proposé" : ""}.`;
    case "change.undone":
      return told(h, true) ?? `C'est annulé : ${change(h)} (${keys(h)}).`;
    case "proposal.decided":
      return h.status === "stale"
        ? `La proposition sur ${keys(h)} était périmée (l'analyse a changé entre-temps) : rien n'a été appliqué.`
        : `Entendu, je laisse tout en l'état : rien n'a changé (${keys(h)}).`;
    case "story.drafted":
      return h.again
        ? `J'ai réécrit ${story} : elle attend votre validation.`
        : `La story ${story} est prête : elle attend votre validation.`;
    case "story.rejected": // an event from before migration 0038
      return `Story ${story} rejetée : rien n'a été envoyé dans Plane.`;
    case "story.set_aside":
      return `${story} est mise de côté : elle reste dans Stories, « De côté », et se reprend quand vous voulez.`;
    case "story.taken_back":
      return `${story} est reprise : elle attend votre validation.`;
    case "story.pushed":
      return `C'est envoyé : la story ${story} est dans Plane${h.planeRef ? `, ${h.planeRef}` : ""}.`;
    case "story.push_failed":
      return `L'envoi de ${story} dans Plane n'a pas abouti, mais rien n'est perdu : vous pouvez le relancer avec « Réessayer l'envoi ».`;
    case "story.edited":
      return h.fields?.length
        ? `Noté : vous avez changé ${keyList(h.fields.map((f) => PARTS[f]), "et")} de ${story}.`
        : `C'est noté : la story ${story} est modifiée, elle attend votre validation.`;
    case "story.deleted":
      return `C'est fait : la story ${story} est supprimée. Vous pouvez la remettre avec « Annuler ».`;
    case "story.restored":
      return `C'est fait : la story ${story} est de retour.`;
  }
}

export const HEARD_FR: HeardWords = {
  during: "Pendant ce temps",
  region: "Ce que vous avez fait ailleurs",
  dismiss: "Masquer cette ligne",
  line,
};
