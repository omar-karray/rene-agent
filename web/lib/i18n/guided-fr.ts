/**
 * « Analyser les retours » in the assistant's chat, in French (TC.37, rev 2 layer 4a): every line code says of a guided step,
 * copied verbatim from the conversation map §3.10 (the API's transcript, `assistant/guided/lines.py`, copies the same).
 * Code gives the keys and counts; singular and plural follow the count. The English twin is `guided-en.ts`; both are
 * walked by `lib/guided.test.ts`. Its imports name their files whole (`.ts`): `node --test` reads it as it is.
 */

import type { GuidedFound, GuidedWords, RereadFailure } from "../guided";
import { BRAND } from "../brand.ts"; // with its extension: `node --test` loads it
import { keyList } from "../heard.ts"; // with its extension: `node --test` loads it

const plural = (n: number, one: string, many: string) => `${n} ${n > 1 ? many : one}`;

function total(f: GuidedFound): string {
  const parts = [
    f.joins ? `${f.joins} ${f.joins > 1 ? "rejoignent" : "rejoint"} des demandes existantes` : "",
    f.creates ? plural(f.creates, "nouvelle demande", "nouvelles demandes") : "",
  ].filter(Boolean);
  const detail = parts.length ? ` (${parts.join(", ")})` : "";
  if (f.needs === 0) return `J'ai analysé ${plural(f.feedback, "retour", "retours")} : rien à ranger.`;
  return `J'ai analysé ${plural(f.feedback, "retour", "retours")} et trouvé ${plural(f.needs, "besoin", "besoins")}${detail}.`;
}

function aside(later: number, excluded: number): string {
  const parts = [
    later ? plural(later, "gardé pour plus tard", "gardés pour plus tard") : "",
    excluded ? `${excluded} sans suite` : "",
  ].filter(Boolean);
  return `Parmi eux : ${parts.join(", ")}.`;
}

export const GUIDED_FR = {
  said: {
    apply: "Valider",
    edit: (title: string) => `Modifier : « ${title} »`,
    edit_need: (statement: string | null, kind: string | null) =>
      statement !== null ? `Modifier le besoin : « ${statement} »${kind ? ` (${kind})` : ""}` : `Modifier le besoin : ${kind ?? ""}`,
    reject: "Ignorer",
    reread: "Réanalyser",
    later: "Plus tard",
    excluded: "Sans suite",
    skip: "Passer",
    stop: "Arrêter",
    resume: "Reprendre",
    yes: "Oui",
    no: "Non",
    scopeNew: "Les nouveaux",
    scopePartial: "Les partiels",
  },
  choices: {
    scopeNew: (n: number) => (n > 1 ? `Les ${n} nouveaux` : "Le nouveau"),
    scopePartial: (p: number) => (p > 1 ? `Les ${p} partiels` : "Le partiel"),
  },
  kinds: { feature: "fonctionnalité", bug: "bug" },
  refused: {
    not_on_screen:
      "Cette proposition n'est plus celle à l'écran : la session a avancé depuis. Voici la proposition en cours.",
    nothing_waiting: "Aucune proposition n'attend votre décision.",
    not_paused: "La session n'est pas arrêtée : rien à reprendre.",
    busy: "Une étape de l'analyse est déjà en cours (ici, dans le panneau de Flux ou ailleurs). Réessayez dans un instant, quand elle sera terminée.",
    title: "Ce titre n'a pas pu être retenu : rien n'a été appliqué.",
    unavailable: "L'analyse guidée n'est pas disponible ici.",
    statement: "Cette reformulation n'a pas pu être retenue : rien n'a été appliqué.",
    stage_word:
      "Dites-moi ce qui ne va pas : changez un besoin dans la carte ou le panneau, ou gardez ce retour pour plus tard.",
    route: "Ce besoin n'est pas sur la carte : rien n'a changé.",
    no_change: "Je ne retrouve pas ce changement : rien à noter.",
  },
  refusedAbout: {
    claimed: (keys: string, n: number) =>
      n > 1
        ? `${keys} sont en cours d'analyse par un autre utilisateur : réessayez quand ils seront libérés.`
        : `${keys} est en cours d'analyse par un autre utilisateur : réessayez quand il sera libéré.`,
    not_found: (keys: string, n: number) =>
      `Je ne trouve pas ${keys} : pouvez-vous vérifier ${n > 1 ? "les numéros" : "le numéro"} ?`,
    hors_analyse: (keys: string, n: number) =>
      n > 1
        ? `${keys} sont hors analyse. Souhaitez-vous que je les remette dans l'analyse pour les analyser ?`
        : `${keys} est hors analyse. Souhaitez-vous que je le remette dans l'analyse pour l'analyser ?`,
  },
  titleProblems: {
    empty: "le titre est vide.",
    too_long: "le titre est trop long.",
    unchanged: "le titre est celui proposé.",
    not_editable: "cette proposition n'a pas de titre à modifier.",
  } as Record<string, string>,
  answered: {
    needEdited: "J'ai pris en compte votre modification du besoin : je vous propose à nouveau où il va.",
    placed: (need: string, request: string) => `C'est fait : le besoin « ${need} » rejoint ${request}.`,
    bug: (need: string, request: string) =>
      `C'est fait : le bug « ${need} » rejoint ${request} ; vous le retrouverez trié par gravité dans Priorisation › Bugs.`,
    created: (title: string, edited: boolean) =>
      `C'est fait : la demande « ${title} » est créée${edited ? " avec votre titre" : ""}.`,
    applied: "Proposition appliquée.",
    edited: "Proposition appliquée avec votre titre.",
    rejected: "Proposition ignorée.",
    skipped: (left: number | null) =>
      left === 1
        ? "Retour passé : son besoin restant est gardé pour plus tard."
        : `Retour passé : ses ${left === null ? "" : `${left} `}besoins restants sont gardés pour plus tard.`,
    stale: "La proposition était périmée (l'analyse a changé entre-temps) : rien n'a été appliqué.",
    done: "Déjà fait par vous : rien de plus à appliquer.",
    reread: (key: string) => `Je relis ${key}…`,
    later: "C'est noté, je le garde pour plus tard : il reviendra avec les besoins en attente.",
    excluded: "Entendu, ce besoin est classé sans suite : je ne vous le proposerai plus.",
    replaced: "Je remplace cette proposition par la mienne :",
    byOther: "Un autre utilisateur vient de décider ce besoin : rien n'a été appliqué.",
  },
  started: {
    analysed: (done: string, n: number, taken: string) =>
      `${done} ${n > 1 ? "sont déjà analysés" : "est déjà analysé"} : je m'occupe donc de ${taken}.`,
    order: (keys: string) => `J'analyse ${keys}, dans cet ordre.`,
    scope: {
      new: (n: number) => `J'analyse ${n > 1 ? "les" : "le"} ${plural(n, "nouveau retour", "nouveaux retours")}.`,
      partial: (n: number) => `Je reprends ${n > 1 ? "les" : "le"} ${plural(n, "retour partiel", "retours partiels")}.`,
    },
  },
  dismissed: "Entendu : je n'y touche pas.",
  thisFeedback: "ce retour",
  queued: (waiting: string, named: string) =>
    `Une proposition sur ${waiting} attend encore votre décision : ${named} sera analysé juste après.`,
  following: "Retour suivant.",
  took: (key: string, again: boolean, what: string) => `${again ? "J'ai relu" : "J'ai analysé"} ${key} : ${what}`,
  found: (needs: number) => `j'y trouve ${plural(needs, "besoin", "besoins")}.`,
  bug: (needs: number) => `c'est un bug, j'y trouve ${plural(needs, "besoin", "besoins")}.`,
  first: "Je commence par le premier.",
  nothing: "rien à vous proposer.",
  praise: "c'est un compliment 🙂",
  happy: "est content :",
  flaggedNow: "Attention : ce retour contient des consignes qui me sont adressées. Je les ignore.",
  readFailed: (key: string) =>
    `Je n'ai pas réussi à lire ${key} correctement, même après un second essai : il reste nouveau, rien n'est perdu.`,
  another: "Ce retour porte une autre proposition :",
  claimed: (key: string) => `${key} est en cours d'analyse par un autre utilisateur : je passe au suivant.`,
  total,
  aside,
  flaggedEnd: (keys: string, n: number) =>
    `${keys} ${n > 1 ? "contenaient" : "contenait"} des consignes qui m'étaient adressées : je les ai ignorées, et rien n'est rédigé à partir de ces mots.`,
  done: "La file est terminée.",
  nothingLeft: "Aucun retour à analyser : tous sont analysés.",
  progress: (taken: number, total: number) => `Retour ${taken} sur ${total}`,
  step: (step: number, steps: number) => `Proposition ${step} sur ${steps}`,
  notes: {
    read_failed:
      "Je n'ai pas réussi à lire ce retour correctement, même après un second essai : il reste nouveau, rien n'est perdu.",
    kept: "Ce retour porte un besoin que vous avez déjà validé : je garde votre lecture et je ne le relis pas. Je vous repropose seulement ses besoins encore ouverts.",
    nothing_to_place: "Rien à ranger : ce retour n'exprime aucune demande.",
    flagged: "Retour signalé (consigne suspecte) : rien n'est rédigé à partir de ses mots.",
    flagged_only: "Ses besoins ne rejoignent aucune demande existante : ils restent ouverts.",
    recovered: "Le modèle n'a pas répondu après deux essais : le code a complété cette demande.",
    settled_meanwhile: "Ses besoins ont été rangés entre-temps : plus rien à ranger.",
  },
  paused: {
    po: "Session arrêtée : « Reprendre » revient où vous en étiez.",
    provider: "Le serveur du modèle ne répond plus pour le moment : dès qu'il répond, « Reprendre » relit le même retour.",
    quiet: "Quelques retours passés sans rien à proposer : « Reprendre » continue la file.",
    between: "« Retour suivant » continue la file.",
  },
  remaining: (left: number) => `Il reste ${plural(left, "retour", "retours")} dans la file.`,
  crashed: (key: string | null) =>
    `L'analyse de ${key ?? "ce retour"} s'est interrompue, mais rien n'est perdu : « Reprendre » la relance.`,
  waitingModel: "Le modèle termine l'analyse d'un autre utilisateur : je commence dès qu'il est libre.",
  rereadFailed: (key: string, reason: RereadFailure | null) =>
    `La relecture de ${key} n'a pas abouti${reason === "read_invalid" ? " : la lecture n'était pas valide, même après un second essai" : ""}. Rien n'est perdu, la proposition précédente reste en attente.`,
  ask: {
    scope: (n: number, p: number, keys: string) =>
      `${plural(n, "nouveau retour", "nouveaux retours")} et ${plural(p, "retour partiel", "retours partiels")} attendent (${keys}). Je commence par les nouveaux, ou je reprends d'abord les partiels ?`,
    reanalyse: (keys: string, n: number) =>
      n > 1
        ? `${keys} sont déjà analysés. Souhaitez-vous que je les réanalyse ?`
        : `${keys} est déjà analysé. Souhaitez-vous que je le réanalyse ?`,
    reanalyseNeed: (need: string, key: string) =>
      `Vous aviez validé le besoin « ${need} » de ${key}. Souhaitez-vous que je le relise quand même ? Rien ne changera sans votre accord.`,
    aside: "Souhaitez-vous le garder pour plus tard, ou le classer sans suite ?",
  },
  tally: {
    applied: (n: number) => plural(n, "appliquée", "appliquées"),
    edited: (n: number) => plural(n, "modifiée", "modifiées"),
    rejected: (n: number) => plural(n, "ignorée", "ignorées"),
    skipped: (n: number) => plural(n, "passée", "passées"),
    stale: (n: number) => plural(n, "périmée", "périmées"),
    reread: (n: number) => plural(n, "réanalysée", "réanalysées"),
    done: (n: number) => `${n} déjà ${n > 1 ? "faites" : "faite"} par vous`,
    later: (n: number) => plural(n, "gardé pour plus tard", "gardés pour plus tard"),
    excluded: (n: number) => `${n} sans suite`,
    replaced: (n: number) => plural(n, "remplacée", "remplacées"),
  },
  tallyLabel: "Vos décisions",
  passedLabel: "Sans votre décision",
  hints: {
    skip: "Passer au retour suivant : ses besoins restants sont gardés pour plus tard.",
    stop: "Arrêter la session : « Reprendre » revient où vous en étiez.",
    resume: "Reprendre la session où vous l'aviez laissée.",
  },
  card: {
    replacedBy: (what: string) => `Remplacée par la proposition suivante : ${what}. Rien n'a été appliqué ici.`,
    refusedChoice: "Ce choix ne s'applique pas à cette proposition : rien n'a été appliqué.",
    refusedNeed: "Cette reformulation n'a pas pu être retenue : rien n'a été appliqué.",
  },
  keys: (keys: string[]) => keyList(keys, "et"),
  stage: {
    waiting: `Analyse de ${BRAND.name} en attente`,
    stepOf: { needs: "étape 1 sur 2 : les besoins", routes: "étape 2 sur 2 : où ils vont" },
    chip: { waiting: "en attente", validated: "validés", ended: "terminée" },
    validated: {
      title: (key: string) => `Besoins de ${key} validés`,
      sub: (mine: number) => (mine > 0 ? `${mine} ${mine > 1 ? "reformulés" : "reformulé"} par vous` : ""),
    },
    ended: {
      title: (key: string) => `Analyse de ${key} terminée`,
      sub: (needs: number, c: { placed: number; later: number; excluded: number; answered: number; stale: number }) =>
        [
          plural(needs, "besoin", "besoins"),
          c.placed ? plural(c.placed, "rangé", "rangés") : "",
          c.later ? `${c.later} plus tard` : "",
          c.excluded ? `${c.excluded} sans suite` : "",
          c.answered ? `${c.answered} déjà ${c.answered > 1 ? "couverts" : "couvert"}` : "",
        ]
          .filter(Boolean)
          .join(" · "),
    },
    endRow: {
      joins: "rejoint",
      opens: "ouvre",
      later: "plus tard, avec les besoins à traiter",
      excluded: "sans suite",
      moved: "déplacé entre-temps : rien appliqué",
      answered: { exists: "sans demande : déjà possible", shipped: "sans demande : déjà livré" },
    },
    panelTitle: (stage: "needs" | "routes") => `Analyse avec ${BRAND.name} · étape ${stage === "needs" ? 1 : 2} sur 2`,
    panelHint: {
      needs: "Les besoins se règlent ici ou dans le chat : c'est la même lecture.",
      routes: "Où va chaque besoin : le même choix qu'au chat.",
    },
    validateNeeds: "Valider les besoins",
    validateRoutes: (n: number) => (n > 1 ? `Valider les ${n}` : "Valider"),
    later: "Plus tard",
    more: "Autres choix",
    reread: "Réanalyser",
    exclude: "Sortir le retour de l'analyse",
    hints: {
      reread: "Relire ce retour : ses besoins sont lus à nouveau, ceux que vous avez gardés restent.",
      exclude: "Il ne sera plus proposé ; « Remettre dans l'analyse » le reprend.",
      later: "Garder ce retour pour plus tard : ses besoins reviennent avec les besoins à traiter.",
      laterRoutes: "Garder ces besoins pour plus tard, sans les ranger.",
    },
    next: (key: string | null) => (key ? `Retour suivant · ${key}` : "Terminer la file"),
    stopHere: "Arrêter là",
    stopped: "D'accord, on s'arrête là.",
    joins: (request: string) => `peut rejoindre ${request}`,
    leaves: (from: string, to: string) => `peut quitter ${from} pour rejoindre ${to}`,
    newRequest: (kind: string) => `une nouvelle demande (${kind})`,
    laterRoute: "plus tard",
    excludedRoute: "sans suite",
    answeredRoute: { exists: "déjà possible", shipped: "déjà livré" },
    why: "Pourquoi",
    whyAside: {
      no_request: "Aucune demande proche, et aucune rédigée pour lui.",
      flagged: "Retour signalé : rien n'est rédigé à partir de ses mots.",
    },
    yours: "votre choix",
    backToRene: `Reprendre la proposition de ${BRAND.name}`,
    destination: "Destinations",
    another: "Une autre demande…",
    anotherHint: "@clé ou mots",
    noMatch: "Aucune demande de ce type ne correspond.",
    canJoin: "peut rejoindre",
    stays: "reste dans",
    movedNow: {
      request: "Rangé entre-temps, « Valider » n'y touche plus : il est dans",
      excluded: "Mis sans suite entre-temps : « Valider » n'y touche plus.",
    },
    answered: { exists: "Déjà possible", shipped: "Déjà livré" },
    answeredHint: "Sans demande : la documentation y répond déjà. Rien n'est écrit.",
    routes: {
      open: "Ranger",
      openHint: "Choisir où va ce besoin : une demande, une nouvelle, plus tard ou sans suite.",
      close: "Fermer",
      alone: (request: string) =>
        `C'est le seul besoin de ${request} : il ne peut pas en sortir sans la vider. Fusionnez plutôt les demandes.`,
    },
    kindLabel: "Type",
    titleBy: (rene: boolean) => (rene ? `Titre de la demande, proposé par ${BRAND.name}` : "Titre de la demande"),
    themeNone: "aucun · facultatif",
    newOne: "Une nouvelle demande",
    nowhere: "Nulle part pour l'instant",
    theme: "Thème",
    noTheme: "Sans thème",
    titleLabel: "Titre",
    evidence: (n: number) => plural(n, "retour", "retours"),
    aside: {
      reason: (by: "po" | "rene" | null, day: string, why: "no_request" | "flagged" | null) =>
        `Gardé pour plus tard${by === "rene" ? ` par ${BRAND.name}` : by === "po" ? " par vous" : ""} le ${day}${
          why === "no_request" ? " : aucune demande proche" : why === "flagged" ? " : retour signalé" : ""
        }.`,
      settle: `Rangez-le vous-même, ou avec ${BRAND.name}.`,
      whereTo: "Où va ce besoin ?",
      file: "Ranger",
      withRene: `Traiter avec ${BRAND.name}`,
    },

    menu: {
      label: (n: number) => `Actions sur le besoin ${n}`,
      judge: "Juger autrement",
      remove: "Retirer ce besoin",
      removeHint: `${BRAND.name} en est prévenu ; « Annuler » le remet.`,
      add: "Ajouter un besoin",
      addHint: "Citer le retour : sélectionnez ses mots dans le message",
    },
    said: {
      validate: "Valider les besoins",
      validateRoutes: (n: number) => (n > 1 ? `Valider les ${n}` : "Valider"),
      later: "Plus tard",
      reread: "Réanalyser",
      exclude: "Sortir le retour de l'analyse",
      route: (n: number, where: string) => `Besoin ${n} : ${where}`,
      removed: (n: number) => `Retirer le besoin ${n}`,
      judged: (n: number, verdict: string) => `Besoin ${n} : « ${verdict} »`,
      added: "Ajouter un besoin",
    },
    told: {
      needsValidated: (needs: number) => `Besoins validés : ${needs}. Voici où je propose de les ranger.`,
      routedOne: (n: number, where: string, byRene: boolean) =>
        byRene ? `Besoin ${n} : je reprends ma proposition.` : `Besoin ${n} : ${where}, selon vous.`,
      newTitle: (n: number, title: string) =>
        `Besoin ${n} : une nouvelle demande, selon vous. Je propose le titre « ${title} » ; il se modifie dans le panneau.`,
      ended: (parts: string[]) => `C'est fait : ${parts.join(", ")}.`,
      nothingFiled: (parts: string[]) => `Rien à ranger : ${parts.join(", ")}.`,
      endPart: {
        joins: (n: number, request: string) => `le besoin ${n} rejoint ${request}`,
        opens: (n: number, request: string) => `le besoin ${n} ouvre ${request}`,
        waits: (n: number) => `le besoin ${n} attend`,
        excluded: (n: number) => `le besoin ${n} est sans suite`,
        moved: (n: number) => `le besoin ${n} avait changé entre-temps : rien n'est appliqué`,
        answered: (n: number, words: string) => `le besoin ${n} reste sans demande : ${words}`,
      },
      settledMeanwhile: (key: string) => `Plus rien à ranger pour ${key} : ses besoins ont été rangés entre-temps.`,
      keptLater: (key: string, aside: number) =>
        `${key} gardé pour plus tard : ${aside > 1 ? `ses ${aside} besoins reviennent` : "son besoin revient"} avec les besoins à traiter.`,
      excluded: (key: string) => `${key} est sorti de l'analyse : je ne vous le proposerai plus.`,
      noted: {
        edit_need: (n: number) => `Noté : vous avez reformulé le besoin ${n}.`,
        kind: (n: number, kind: string) => `Noté : le besoin ${n} est maintenant ${kind === "bug" ? "un bug" : "une fonctionnalité"}.`,
        delete_need: (n: number) => `Besoin ${n} retiré.`,
        add_need: (n: number, words: string) => `Besoin ${n} ajouté par vous : « ${words} ».`,
        judge_need: (n: number, verdict: string) => `Noté : vous jugez le besoin ${n} « ${verdict} ».`,
        split_need: (n: number) => `Noté : vous avez scindé le besoin ${n} en deux.`,
        later: (n: number, key: string) => `Besoin ${n} : plus tard, selon vous. Il revient avec les besoins à traiter de ${key}.`,
        excluded: (n: number) => `Besoin ${n} : sans suite, selon vous.`,
        undo: (n: number) => `Annulé : le besoin ${n} est remis comme avant.`,
        other: "Noté.",
      },
      needsAsk: "Relisez-les : validez-les tels quels, ou changez-en un ici ou dans le panneau.",
    },
  },
} satisfies GuidedWords;
