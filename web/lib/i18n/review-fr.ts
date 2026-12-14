/**
 * Stories as the PO's review desk, in French (design-2/stories/spec.md § 2, owner's picks 2026-12-12): the header's
 * actions and the run strip, the list (views, groups, search, « Filtres », rows, layout switch, board), the reading
 * pane (its header, René's line, sections, check strip, « Pourquoi », the decision bar and « Autres choix »), the bug
 * sheet in the same pane, the states. Spread into `fr.stories`; René's name through `BRAND`. The English twin is
 * `review-en.ts` (typed against this one).
 */
import { BRAND } from "../brand";
import type { Severity } from "../product";
import type { BoardColumn, CheckFilter, ForYouGroup, ItemKind, ListView, ReviewState, StoryLayout } from "../stories";

const plural = (n: number, one: string, many: string) => `${n} ${n > 1 ? many : one}`;

export const REVIEW_FR = {
  header: {
    draftWithRene: `Rédiger avec ${BRAND.name}`,
    draftWithReneHint: `${BRAND.name} s'ouvre en mode Story : il demande quelle demande et propose les premières du plan.`,
    batchMenu: "Options du lot",
  },
  run: {
    running: (run: string, done: number, total: number) => `Lot ${run} · rédaction en cours : ${done} sur ${total}`,
    ended: (run: string, status: string, summary: string) => `Lot ${run} ${status} · ${summary}`,
    detail: "Détail",
    dismiss: "Masquer le lot",
    label: "Le lot de stories",
  },
  layout: {
    label: "Affichage",
    names: { list: "Liste et lecture", board: "Tableau par état" } satisfies Record<StoryLayout, string>,
  },
  list: {
    title: "Stories",
    total: (n: number) => plural(n, "élément", "éléments"),
  },
  views: {
    label: "Vues",
    names: { forYou: "Pour vous", sent: "Envoyées", set_aside: "De côté", all: "Toutes" } satisfies Record<ListView, string>,
    count: (view: string, n: number) => `${view} : ${n}`,
  },
  groups: {
    drafting: "En rédaction",
    waiting: "À valider",
    resend: "À renvoyer",
  } satisfies Record<ForYouGroup, string>,
  columns: {
    waiting: "À valider",
    resend: "À renvoyer",
    sent: "Envoyées dans Plane",
    set_aside: "De côté",
  } satisfies Record<BoardColumn, string>,
  search: {
    label: "Rechercher",
    placeholder: "Rechercher une story, une demande…",
    short: "Rechercher…",
  },
  filters: {
    button: "Filtres",
    active: (n: number) => `Filtres : ${n} posés`,
    clearAll: "Tout effacer",
    clear: "Effacer les filtres",
    sections: { kind: "Type", request: "Demande", checks: "Contrôles", batch: "Lot" },
    kinds: { story: "Stories", bug: "Fiches de bug" } satisfies Record<ItemKind, string>,
    checks: { invest_review: "INVEST à revoir", split: "Découpage suggéré" } satisfies Record<CheckFilter, string>,
    alone: "Rédigées une à une",
    fields: { kind: "Type :", request: "Demande :", check: "Contrôle :", batch: "Lot :" },
    remove: (label: string) => `Retirer « ${label} »`,
  },
  itemState: {
    drafting: `${BRAND.name} rédige…`,
    waiting: "À valider",
    push_failed: "Validée, envoi à reprendre",
    approved: "Validée, envoi en cours",
    sent: "Envoyée",
    fixed: "Corrigé dans Plane",
    reopened: "Réouvert",
    set_aside: "De côté",
  } satisfies Record<ReviewState, string>,
  row: {
    bug: "Bug",
    draftingFacts: "rédaction, critique INVEST, estimation",
    facts: {
      points: (n: number) => `${n} pts`,
      invest: { passed: "INVEST validée", review: "INVEST à revoir" },
      investTitle: {
        passed: "INVEST validée : aucun critère bloquant",
        review: "INVEST à revoir : au moins un critère bloquant",
      },
      batch: (run: string) => `lot ${run}`,
      priority: (priority: string) => `priorité ${priority}`,
      accounts: (n: number) => plural(n, "compte", "comptes"),
      toTell: (n: number) => `${plural(n, "compte", "comptes")} à prévenir`,
      newReports: (n: number) => plural(n, "nouveau signalement", "nouveaux signalements"),
      pushFailed: "l'envoi a échoué",
    },
    severity: (severity: Severity) => `Gravité ${severity}`,
  },
  empty: {
    all: `Aucune story pour l'instant : ${BRAND.name} les rédige à partir d'une demande, dans la conversation.`,
    forYou: "Aucune story n'attend votre validation.",
    seeAll: "Voir toutes les stories",
    sent: "Aucune story envoyée dans Plane pour l'instant.",
    set_aside: "Aucune story laissée de côté.",
    filtered: "Aucune story ne répond à ces filtres.",
  },
  error: {
    list: "Les stories ne se chargent pas. L'API ne répond pas : réessayez dans un moment.",
    retry: "Réessayer",
  },
  tabs: { label: "Stories et lecture", list: "Stories", reading: "Lecture" },
  pane: {
    none: "Choisissez une story pour la relire.",
    keys: "naviguer",
    storyTitle: (key: string) => `Story ${key}`,
    bugTitle: (request: string) => `Fiche du bug ${request}`,
    reviewWithRene: `Revoir avec ${BRAND.name}`,
    openPage: "Ouvrir sa page",
    copyKey: (key: string) => `Copier ${key}`,
    copied: "Copié",
    more: "Plus d'actions",
    close: "Fermer",
    planPlace: (n: number) => `n° ${n} du plan`,
    draftedBy: `Rédigée par ${BRAND.name}`,
    bugDraftedBy: `Fiche rédigée par ${BRAND.name}`,
    persona: (persona: string) => `persona ${persona}`,
    module: (module: string) => `module ${module}`,
    drafting: (request: string) => `${BRAND.name} rédige la story de ${request}…`,
    draftingSteps: "Rédaction · critique INVEST · révision si besoin · estimation",
    draftingNote: `Environ une minute sur le modèle local. Vous pouvez relire une autre story : celle-ci arrive dans « Pour vous ».`,
  },
  sections: {
    criteria: "Critères d'acceptation",
    criteriaCount: (n: number) => plural(n, "critère", "critères"),
    checks: "Contrôles",
    why: "Pourquoi",
    whyCounts: (feedback: number, accounts: number) =>
      `${plural(feedback, "retour", "retours")} · ${plural(accounts, "compte", "comptes")}`,
    plane: "Aperçu Plane",
    planeMeta: "ce que Plane recevra à la validation",
    description: "Description",
    descriptionMeta: (lines: number) => `${plural(lines, "ligne", "lignes")} · aucune citation client`,
    details: "Détails",
    detailsMeta: "Historique",
  },
  strip: {
    okFolded: (n: number) => plural(n, "critère OK", "critères OK"),
    comparisonsCount: (n: number) => plural(n, "story", "stories"),
  },
  why: {
    problem: (index: number, of: number) => `Problème traité · problème ${index} sur ${of} du thème`,
    newSince: (n: number) => `${plural(n, "nouveau retour", "nouveaux retours")} depuis la rédaction`,
    none: "Story rédigée avant que les besoins soient cités : ses preuves sont les retours ci-dessous.",
    noAccount: "sans compte",
  },
  decision: {
    note: "Rien ne part sans votre validation.",
    more: "Autres choix",
    edit: "Modifier",
    save: "Enregistrer",
    saving: "Enregistrement…",
    approveEdited: "Valider avec mes corrections",
    cancel: "Annuler",
    editedNote: (n: number) => `${plural(n, "champ modifié", "champs modifiés")} : ${n > 1 ? "ils partiront" : "il partira"} avec la validation.`,
    hints: {
      regenerate: `${BRAND.name} la rédige à nouveau à partir des mêmes retours ; rien ne part d'ici là.`,
      setAside: "Elle reste dans Stories, « De côté » : reprenez-la quand vous voulez.",
      delete: "Annulable depuis le fil ou Stories.",
    },
    delete: "Supprimer",
    deleting: "Suppression…",
    setAsideLine: "De côté : reprenez-la quand vous voulez, ou supprimez-la.",
    bugRejectedLine: "Une fiche rejetée peut être supprimée de la liste.",
    pushFailedLine: "Validée, mais l'envoi dans Plane a échoué. Rien n'a été créé en double.",
    editedCritique: "Critiquée avant vos modifications : le verdict porte sur le texte rédigé par l'agent.",
    personaNote: "La persona et les preuves ne se modifient pas : vous corrigez les mots, pas les preuves.",
    errors: {
      notDeletable: "Une story validée ou envoyée dans Plane ne se supprime pas.",
      restore: "La story ne peut pas revenir : sa demande a été supprimée entre-temps.",
    },
  },
  deleted: {
    toast: (key: string) => `La story ${key} est supprimée.`,
    bugToast: (request: string) => `La fiche du bug ${request} est supprimée.`,
    undo: "Annuler",
  },
  sent: {
    line: (ref: string) => `Envoyée dans Plane : ${ref}`,
    lineNoRef: "Envoyée dans Plane",
    openPlane: "Ouvrir dans Plane",
    unreadable:
      "Plane ne répond pas : la référence et le lien s'afficheront à son retour. La story est bien envoyée.",
  },
  bugPane: {
    impact: "Impact",
    steps: "Étapes pour reproduire",
    stepsMeta: "les mots des clients, tels quels",
    expected: "Attendu",
    actual: "Constaté",
    triage: "Triage",
    computed: "calculé",
    severity: "Gravité",
    status: "Statut",
    accounts: "Comptes",
    yours: "la vôtre",
    code: "celle du calcul",
    codeGives: (severity: Severity) => `le calcul donne ${severity}`,
    accountsN: (n: number) => plural(n, "compte", "comptes"),
    inPlane: "Dans Plane",
    inPlaneMeta: "lu dans le miroir du backlog",
    life: { sent: "Envoyé", fixed: "Corrigé", reopened: "Réouvert" },
    descriptionMeta: "impact, étapes, attendu, constaté",
    noFacts: "Les faits du triage ne se lisent pas pour l'instant.",
  },
};
