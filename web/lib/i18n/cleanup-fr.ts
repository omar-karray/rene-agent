/**
 * The guided cleanup in the assistant's chat, in French (LT 5c, rev 2 layer 4b): every line code says of a cleanup step, the
 * same words as the API's transcript (`api/app/assistant/cleanup/lines.py`). Code gives the keys and counts; singular
 * and plural follow the count. The English twin is `cleanup-en.ts`; both are walked by `lib/cleanup.test.ts`. Its
 * imports name their files whole (`.ts`): `node --test` reads it as it is.
 */

import {
  CLEANUP_KINDS,
  CLEANUP_OUTCOMES,
  KEYS,
  type CleanupCandidate,
  type CleanupKind,
  type CleanupOutcome,
  type CleanupWords,
} from "../cleanup.ts"; // with its extension: `node --test` loads it

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;
const { req, theme, need } = KEYS;

const FOUND: Record<CleanupKind, [string, string]> = {
  duplicate: ["doublon", "doublons"],
  thin_request: ["demande à un seul besoin", "demandes à un seul besoin"],
  thin_theme: ["thème presque vide", "thèmes presque vides"],
  homeless_need: ["besoin sans demande", "besoins sans demande"],
  waiting_need: ["besoin en attente depuis longtemps", "besoins en attente depuis longtemps"],
};
const TALLY: Record<CleanupOutcome, [string, string]> = {
  applied: ["appliqué", "appliqués"],
  edited: ["appliqué avec votre titre", "appliqués avec votre titre"],
  rejected: ["ignoré", "ignorés"],
  skipped: ["passé", "passés"],
  later: ["gardé pour plus tard", "gardés pour plus tard"],
  excluded: ["classé sans suite", "classés sans suite"],
  stale: ["périmé", "périmés"],
  done: ["déjà fait par vous", "déjà faits par vous"],
};

function why(c: CleanupCandidate): string {
  switch (c.kind) {
    case "duplicate": {
      const close = c.similarity === null ? "" : ` (proches à ${Math.round(c.similarity * 100)} %)`;
      return `${req(c.subject)} et ${req(c.into)} disent la même chose${close} : je propose de fusionner ${req(c.subject)} dans ${req(c.into)}.`;
    }
    case "thin_request":
      return `${req(c.subject)} ne porte qu'un seul besoin : je propose de la retirer des demandes. Son besoin : « Sans suite » ou « Plus tard » ?`;
    case "thin_theme":
      return c.into === null
        ? `${theme(c.subject)} ne contient plus aucune demande : je propose de le supprimer.`
        : `${theme(c.subject)} ne contient qu'une demande : je propose de le fusionner dans ${theme(c.into)}, le thème le plus proche.`;
    case "homeless_need":
      return `Le besoin ${need(c.subject)} n'est rangé dans aucune demande, et aucune ne lui ressemble : je propose d'en faire une nouvelle demande.`;
    case "waiting_need": {
      const aside = c.aside === "excluded" ? "classé sans suite" : "gardé pour plus tard";
      return `Le besoin ${need(c.subject)} est ${aside} depuis ${plural(c.waited_days ?? 0, "jour", "jours")} : je propose d'en faire une nouvelle demande, ou vous le laissez de côté.`;
    }
  }
}

function decided(c: CleanupCandidate | null, outcome: CleanupOutcome): string {
  switch (outcome) {
    case "rejected":
      return "Entendu, je laisse tout en l'état : rien n'a changé. Je ne vous le reproposerai pas.";
    case "skipped":
      return "Point passé : il reviendra au prochain ménage.";
    case "stale":
      return "Cette carte était périmée (le backlog a changé entre-temps) : rien n'a été appliqué.";
    case "done":
      return "Déjà fait par vous : rien de plus à appliquer.";
  }
  if (c === null) return "C'est fait.";
  const fate = outcome === "later" ? "gardé pour plus tard" : outcome === "excluded" ? "classé sans suite" : null;
  switch (c.kind) {
    case "duplicate":
      return `C'est fait : ${req(c.subject)} a rejoint ${req(c.into)}.`;
    case "thin_request":
      return `C'est fait : ${req(c.subject)} est retirée, son besoin ${fate ?? "gardé pour plus tard"}.`;
    case "thin_theme":
      return c.into === null
        ? `C'est fait : ${theme(c.subject)} est supprimé.`
        : `C'est fait : ${theme(c.subject)} a rejoint ${theme(c.into)}.`;
  }
  if (fate !== null) return `C'est noté : le besoin ${need(c.subject)} est ${fate}.`;
  return `C'est fait : le besoin ${need(c.subject)} a sa nouvelle demande${outcome === "edited" ? ", avec votre titre" : ""}.`;
}

function entry(found: Partial<Record<CleanupKind, number>>): string {
  const n = CLEANUP_KINDS.reduce((sum, k) => sum + (found[k] ?? 0), 0);
  const detail = CLEANUP_KINDS.filter((k) => (found[k] ?? 0) > 0)
    .map((k) => plural(found[k] ?? 0, ...FOUND[k]))
    .join(", ");
  return `Je fais le ménage dans le backlog : ${plural(n, "point à revoir", "points à revoir")} (${detail}). Je vous les propose un par un : vous décidez de chacun.`;
}

function done(tally: Partial<Record<CleanupOutcome, number>>, moot: number): string {
  const said = CLEANUP_OUTCOMES.filter((o) => (tally[o] ?? 0) > 0)
    .map((o) => plural(tally[o] ?? 0, ...TALLY[o]))
    .join(", ");
  let line = "Le ménage est fait." + (said ? ` Vos décisions : ${said}.` : "");
  if (moot === 1) line += " 1 point n'était plus d'actualité : je l'ai passé.";
  else if (moot > 1) line += ` ${moot} points n'étaient plus d'actualité : je les ai passés.`;
  return line;
}

export const CLEANUP_FR: CleanupWords = {
  said: {
    apply: "Appliquer",
    edit: (title: string) => `Modifier : « ${title} »`,
    reject: "Ignorer",
    skip: "Passer",
    stop: "Arrêter",
    resume: "Reprendre",
    later: "Plus tard",
    excluded: "Sans suite",
  },
  why,
  decided,
  entry,
  nothing: "Je ne vois rien à ranger : le backlog est en ordre.",
  current: "Le ménage est en cours : voici le point où vous en étiez.",
  resumed: (at: number, of: number) => `Je reprends le ménage : point ${at} sur ${of}.`,
  card: (at: number, of: number, line: string) => `Point ${at} sur ${of} · ${line}`,
  stopped: (left: number) => `Je m'arrête là : il reste ${plural(left, "point", "points")}. « Reprendre » revient où vous en étiez.`,
  done,
  hints: {
    skip: "Passer ce point : il reviendra au prochain ménage.",
    stop: "Arrêter le ménage : « Reprendre » revient où vous en étiez.",
    resume: "Reprendre le ménage au point où vous l'aviez laissé.",
  },
  crashed: "Le ménage s'est interrompu sur une erreur de mon côté : rien n'est perdu. « Reprendre » repart du même point.",
  refused: {
    not_on_screen: "Cette carte n'est plus celle à l'écran : le ménage a avancé depuis. Voici le point en cours.",
    nothing_waiting: "Aucun point du ménage n'attend de décision.",
    not_paused: "Le ménage n'est pas arrêté : rien à reprendre.",
    busy: "Une étape du ménage est déjà en cours, ou une autre analyse modifie le backlog. Réessayez dans un instant.",
    title: "Ce titre n'a pas pu être retenu : rien n'a été appliqué.",
    choice: "« Plus tard » et « Sans suite » décident du sort d'un besoin : cette carte se décide avec Appliquer ou Ignorer.",
    choose: (request: string) => `Pour ${request}, choisissez le sort de son besoin : « Sans suite » ou « Plus tard » ?`,
    unavailable: "Le ménage guidé n'est pas disponible ici.",
  },
};
