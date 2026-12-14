/**
 * The assistant's bug lines and the bug sheet card in French (rev 2 layer 4b, lane B; conversation map §5.2): the product
 * dictionary's `chat.bug`. Warm and short, « vous », keys only (rule 11). `lib/bug-lines.ts` picks the variant; the
 * English twin is `bug-en.ts`; `lib/bug-lines.test.ts` walks both, line by line.
 */

import { BRAND } from "../brand.ts";
import type { BugWords } from "../bug-lines.ts"; // with its extension: `node --test` loads it

export const BUG_FR: BugWords = {
  alarm: (feedback, request) => `Attention : ${feedback} signale un bug bloquant ; ${request} passe en S1.`,
  statuses: { to_triage: "à trier", to_fix: "à corriger", wont_fix: "ne sera pas corrigé" },
  statusCard: (request, status) => `En attente de votre décision : passer le bug ${request} en « ${status} ».`,
  statusApplied: {
    to_triage: (request) => `C'est fait : ${request} est de nouveau à trier.`,
    to_fix: (request) => `C'est fait : ${request} est à corriger ; il prend sa place dans la réserve de bugs du sprint.`,
    wont_fix: (request) => `C'est fait : ${request} ne sera pas corrigé. Votre raison est gardée dans l'historique.`,
  },
  severityCard: (request, severity, code) =>
    `En attente de votre décision : passer ${request} en ${severity} (le calcul donne ${code}).`,
  severityApplied: (request, severity) => `C'est fait : ${request} est en ${severity}, à votre demande.`,
  reclassifyCard: (request) => `En attente de votre décision : traiter ${request} comme une fonctionnalité.`,
  reclassifyApplied: (request) =>
    `C'est fait : ${request} est maintenant une fonctionnalité ; elle entre dans le classement.`,
  drafting: (request) => `Je rédige la fiche du bug ${request}…`,
  ready: (request) => `La fiche du bug ${request} est prête : elle attend votre validation.`,
  priorities: { urgent: "urgente", high: "haute", medium: "moyenne", low: "basse", none: "aucune" },
  sent: (request, planeRef, priority) =>
    `C'est envoyé : le bug ${request} est dans Plane${planeRef ? `, ${planeRef}` : ""}${priority ? ` (priorité ${priority})` : ""}.`,
  askedToSend: (request, steps, priority) =>
    `L'envoi dans Plane se fait par votre validation : cliquez sur « Valider et envoyer dans Plane ». La fiche du bug ${request} partira avec ${steps} et la priorité ${priority}.`,
  steps: { one: "son étape", many: (k) => `ses ${k} étapes` },
  fixed: (request, planeRef) => `Le bug ${request} est corrigé dans Plane${planeRef ? ` (${planeRef})` : ""}.`,
  tell: {
    one: (account) => `Un compte l'avait signalé : ${account} ; vous pouvez le prévenir.`,
    many: (k, accounts) => `${k} comptes l'avaient signalé : ${accounts} ; vous pouvez les prévenir.`,
  },
  reopened: {
    one: (request) => `${request} semble revenu : un nouveau signalement depuis la correction. Je le repasse à trier.`,
    many: (request, k) =>
      `${request} semble revenu : ${k} nouveaux signalements depuis la correction. Je le repasse à trier.`,
  },
  setAside: (request) =>
    `La fiche du bug ${request} est mise de côté : elle reste dans Stories, « De côté », et se reprend quand vous voulez.`,
  takenBack: (request) => `La fiche du bug ${request} est reprise : elle attend votre validation.`,
  rejected: (request) => `Fiche du bug ${request} rejetée : rien n'a été envoyé dans Plane.`,
  edited: (request) => `C'est noté : la fiche du bug ${request} est modifiée.`,
  regenerated: (request) =>
    `Voici une nouvelle rédaction de la fiche du bug ${request} : elle attend votre validation.`,
  deleted: (request) =>
    `C'est fait : la fiche du bug ${request} est supprimée. Vous pouvez la remettre avec « Annuler ».`,
  restored: (request) => `C'est annulé : la fiche du bug ${request} est de retour.`,
  sendFailed: (request) =>
    `L'envoi du bug ${request} dans Plane n'a pas abouti, mais rien n'est perdu : vous pouvez le relancer avec « Réessayer l'envoi ».`,
  notWaiting: "Cette fiche n'attend plus de décision.",
  backlogVia: `fiche du bug envoyée par ${BRAND.name}`,
  sheetState: {
    none: "pas encore de fiche",
    waiting: "fiche en attente de votre validation",
    sent: (planeRef) => (planeRef ? `dans Plane · ${planeRef}` : "dans Plane"),
    fixed: "corrigé",
    back: (reports) => `semble revenu · ${reports} ${reports > 1 ? "signalements" : "signalement"}`,
  },
  draftSheet: "Rédiger la fiche",
  draftAsk: (request) => `Rédige la fiche du bug ${request}.`,
  card: {
    label: (request) => `Fiche du bug ${request}`,
    loading: "Chargement de la fiche du bug…",
    fields: {
      title: "Titre",
      impact: "Impact",
      steps: "Étapes pour reproduire",
      expected: "Attendu",
      actual: "Constaté",
      module: "Module",
      accounts: "Comptes",
      evidence: "Preuves",
      step: (n) => `Étape ${n}`,
    },
    severityCode: (severity) => `Gravité du code : ${severity}`,
    severityPo: (severity) => `La vôtre : ${severity}`,
    priority: (priority) => `Priorité ${priority}`,
    quoteLocked: "Les mots des clients restent tels quels.",
    approve: "Valider et envoyer dans Plane",
    approving: "Envoi dans Plane…",
    edit: "Modifier",
    more: "···",
    moreLabel: (request) => `Autres choix pour la fiche du bug ${request}`,
    save: "Enregistrer",
    saving: "Enregistrement…",
    cancelEdit: "Annuler",
    regenerate: "Régénérer",
    regenerating: "Nouvelle rédaction…",
    setAside: "Laisser de côté",
    settingAside: "Mise de côté…",
    takeBack: "Reprendre",
    takingBack: "Reprise…",
    delete: "Supprimer",
    deleting: "Suppression…",
    restore: "Annuler",
    restoring: "Annulation…",
    deleted: "Supprimée",
    retry: "Réessayer l'envoi",
    retrying: "Nouvel envoi…",
    removeStep: "Retirer l'étape",
    removeStepLabel: (n) => `Retirer l'étape ${n}`,
    openPlane: (ref) => `Ouvrir ${ref} dans Plane`,
    hints: {
      regenerate: `${BRAND.name} rédige la fiche à nouveau à partir des mêmes retours ; rien ne part d'ici là.`,
      setAside: "Elle reste dans Stories, « De côté » : reprenez-la quand vous voulez.",
      delete: "Annulable depuis le fil ou Stories.",
    },
    errors: {
      notFound: "Cette fiche est introuvable : elle a peut-être été supprimée.",
      editRefused: "Modification refusée : les mots des clients ne se modifient pas, et chaque texte doit rester lisible.",
      notDeletable: "Une fiche validée ou envoyée dans Plane ne se supprime pas.",
      notRetryable: "Aucun envoi à reprendre pour cette fiche.",
      notRestorable: "La fiche ne peut pas revenir : son bug a été supprimé entre-temps.",
      takeBack: "Une autre fiche de ce bug est en cours : laissez-la de côté ou supprimez-la avant de reprendre celle-ci.",
    },
  },
};
