/**
 * Flux as the PO's inbox, in French (design-2/flux/spec.md § 8): the views, the « Filtres » menu and its chips, the
 * row's marks and relative time, the selection bar, the keyboard's hints and its sheet, the layout control. The assistant's
 * name through `BRAND`. The English twin is `inbox-en.ts` (typed against this one through `Dictionary`).
 */
import { BRAND } from "../brand";
import type { AnalysisState, Density, FeedView, InboxLayout, NeedChipState } from "../flux-inbox";

const plural = (n: number, one: string, many: string) => `${n} ${n > 1 ? many : one}`;

export const INBOX_FR = {
  views: {
    label: "Vues",
    names: {
      to_read: "À lire",
      unanalysed: "Non analysés",
      analysed: "Analysés",
      flagged: "Signalés",
      all: "Tous",
    } as Record<FeedView, string>,
    count: (view: string, n: number) => `${view} : ${plural(n, "retour", "retours")}`,
    /** The rail folded into a menu (a narrow pane). */
    pick: (view: string, n: number) => `Vue : ${view} · ${n}`,
  },
  filters: "Filtres",
  filtersActive: (n: number) => `Filtres, ${plural(n, "filtre actif", "filtres actifs")}`,
  clearAll: "Tout effacer",
  /** A chip's field, before its value (« Canal : E-mail »). */
  appliedField: (field: string) => `${field} :`,
  remove: (chip: string) => `Retirer le filtre ${chip}`,
  sections: {
    analysis: "État de l'analyse",
    channel: "Canal",
    kind: "Type",
    period: "Période",
    account: "Compte ou segment",
    link: "Lien",
  },
  /** The chips' field names (« Canal : E-mail »). */
  fields: { analysis: "État", channel: "Canal", kind: "Type", period: "Période", segment: "Segment", link: "Lien" },
  states: {
    unread: `Pas encore lu par ${BRAND.name}`,
    pending: "Besoin à décider",
    partial: "Besoins à traiter",
    analysed: "Analysé",
    excluded: "Hors analyse",
  } as Record<AnalysisState, string>,
  mixed: "Mixte",
  linked: "Lié à une demande",
  unlinked: "Sans demande",
  inPlane: "Dans Plane",
  notInPlane: "Pas dans Plane",
  s1: "Derrière un bug S1",
  /** The assistant's line on the row: one chip per need, where it stands (owner, 2026-12-12). */
  needs: {
    /** Said from 2 needs on (« 2 besoins »). */
    count: (n: number) => `${n} besoins`,
    /** A chip's words; a placed need shows its request's key, an answered one grounding's verdict. */
    states: { to_decide: "à décider", later: "plus tard", excluded: "sans suite" } as Record<Exclude<NeedChipState, "placed" | "answered">, string>,
    /** The hover card's head: which need of how many. */
    nth: (n: number, of: number) => `Besoin ${n} sur ${of}`,
    /** A chip's name for screen readers (« Besoin 2 : à décider »). */
    label: (n: number, state: string) => `Besoin ${n} : ${state}`,
    /** What a click on a chip does, under its card. */
    open: "Cliquer pour l'ouvrir dans le panneau",
    /** « +1 »: the needs past the third. */
    more: (n: number) => `+${n}`,
    moreLabel: (n: number) => plural(n, "autre besoin", "autres besoins"),
  },
  unopened: "Non ouvert",
  opened: "Ouvert",
  markRead: "Marquer comme lu",
  markUnread: "Marquer comme non lu",
  markFailed: "Le marquage n'a pas été enregistré : réessayez.",
  sendToAnalysis: "Envoyer à l'analyse",
  sendHint: (n: number) =>
    n === 0
      ? `Aucun retour coché n'attend l'analyse de ${BRAND.name}.`
      : `Envoie à ${BRAND.name}, dans le chat, ${plural(n, "retour coché non analysé", "retours cochés non analysés")}.`,
  selected: (n: number) => plural(n, "sélectionné", "sélectionnés"),
  selectAll: "Tout cocher",
  clearSelection: "Décocher tout",
  check: (key: string) => `Cocher ${key}`,
  allRead: "Vous avez tout lu. Les nouveaux retours arriveront ici.",
  seeAll: "Voir tous les retours",
  ago: {
    minutes: (n: number) => `${n} min`,
    hours: (n: number) => `${n} h`,
    yesterday: "hier",
  },
  layout: {
    label: "Affichage du volet",
    arrangement: "Disposition",
    arrangements: { bar: "Barre de vues", rail: "Rail de vues" } as Record<InboxLayout, string>,
    density: "Densité",
    densities: { comfortable: "Confortable", compact: "Compacte" } as Record<Density, string>,
  },
  rail: {
    channels: "Canaux",
    kinds: "Types",
    kindNames: { feature_request: "Fonctionnalités", bug: "Bugs", mixed: "Mixtes" },
  },
  keys: {
    hints: "Raccourcis",
    navigate: "naviguer",
    open: "ouvrir",
    read: "lu / non lu",
    select: "sélectionner",
    all: "tous les raccourcis",
    sheet: "Raccourcis clavier",
    close: "Fermer",
    sheetHint: "Ils agissent sur la liste des retours, jamais pendant une saisie.",
    groups: { navigate: "Naviguer", read: "Lire", select: "Sélectionner", panes: "Volets" },
    names: { enter: "Entrée", escape: "Échap", shift: "Maj" },
    lines: {
      next: "retour suivant",
      previous: "retour précédent",
      open: "ouvrir dans le panneau",
      enter: "ouvrir",
      escape: "fermer le panneau, puis la sélection",
      toggleRead: "marquer comme lu / non lu",
      markViewRead: "tout marquer comme lu",
      check: "cocher le retour",
      extend: "étendre vers le bas",
      analyse: "envoyer à l'analyse",
      feed: "replier « Retours »",
      backlog: "replier « Backlog Plane »",
      search: "rechercher",
      help: "cette aide",
    },
  },
};
