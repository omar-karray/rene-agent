/**
 * The PO's edits in the side panel, in French (R5, owner 2026-12-12): `t.changes.po`. Each dialog says what it does and
 * what it takes with it; each line is written from the change's keys and texts (`lib/po-edits.ts`, `editLine`). The
 * English twin is `po-edits-en.ts`; `lib/po-edits.test.ts` walks both. Imports are types: `node --test` reads it as is.
 */

import type { NeedAside } from "../changes";
import type { PoEditWords } from "../po-edits";

const plural = (n: number, one: string, many: string) => `${n} ${n > 1 ? many : one}`;
const ASIDE: Record<NeedAside, string> = { later: "il reviendra plus tard", excluded: "sans suite" };

export const PO_EDITS_FR: PoEditWords = {
  lines: {
    named: (key, title) => `${key} « ${title} »`,
    kinds: { feature: "fonctionnalité", bug: "bug" },
    statuses: { to_triage: "à trier", to_fix: "à corriger", wont_fix: "ne sera pas corrigé" },
    codeSeverity: "celle du calcul",
    reworded: (feedback, statement) => `Besoin de ${feedback} reformulé : « ${statement} »`,
    rekinded: (feedback, before, after) => `Besoin de ${feedback} : ${before} devient ${after}`,
    added: (feedback, statement) => `Nouveau besoin dans ${feedback} : « ${statement} »`,
    deleted: (feedback, statement) => `Besoin de ${feedback} supprimé : « ${statement} »`,
    split: (feedback, first, second) => `Besoin de ${feedback} scindé en deux : « ${first} » et « ${second} »`,
    merged: (feedback, absorbed, statement) =>
      `Deux besoins de ${feedback} n'en font plus qu'un : « ${absorbed} » rejoint « ${statement} »`,
    released: (feedback, from, choice) =>
      `Besoin de ${feedback} sorti ${from ? `de ${from}` : "de sa demande"}${choice ? ` : ${ASIDE[choice]}` : ""}`,
    returned: (feedback, to) => (to ? `Besoin de ${feedback} remis dans ${to}` : `Besoin de ${feedback} de nouveau ouvert`),
    out: (feedback) => `${feedback} sorti de l'analyse : ses besoins restent où ils sont`,
    in: (feedback) => `${feedback} remis dans l'analyse`,
    reclassified: (request, before, after) => `${request} : ${before} devient ${after}`,
    themesMerged: (absorbed, into, requests, total) =>
      `${absorbed} fusionné dans ${into} : ${plural(requests, "demande déplacée", "demandes déplacées")}${
        total === null ? "" : `, ${plural(total, "demande", "demandes")} en tout`
      }`,
    themeDeleted: (theme) => `Thème ${theme} supprimé`,
    themeCreated: (theme, members) => `Thème ${theme} créé${members ? ` avec ${members}` : ""}`,
    severity: (request, after, before) => `${request} : gravité ${after} (avant : ${before})`,
    status: (request, after) => `${request} : ${after}`,
    note: (note) => ` · « ${note} »`,
    and: "et",
  },
  titles: {
    edit_need: (key) => `Reformuler le ${key}`,
    add_need: (key) => `Ajouter un besoin à ${key}`,
    delete_need: (key) => `Supprimer le ${key}`,
    split_need: (key) => `Scinder le ${key} en deux`,
    merge_needs: (key) => `Fusionner le ${key} avec un autre besoin`,
    release: (key) => `Sortir le ${key} de sa demande`,
    exclude: (key) => `Sortir ${key} de l'analyse`,
    include: (key) => `Remettre ${key} dans l'analyse`,
    reclassify: (key) => `Changer le type de ${key}`,
    merge_theme: (key) => `Fusionner ${key} avec un autre thème`,
    delete_theme: (key) => `Supprimer le thème ${key}`,
    create_theme: () => "Nouveau thème",
    bug_severity: (key) => `Gravité du bug ${key}`,
    bug_status: (key) => `Statut du bug ${key}`,
  },
  hints: {
    edit_need: "Votre phrase s'affiche à la place de celle de l'analyse, qui reste gardée ; une nouvelle lecture ne la remplace pas.",
    add_need:
      "Un besoin que l'analyse n'a pas lu. Il s'appuie sur les mots du client, copiés tels quels ; il attend ensuite d'être rangé, comme tout besoin ouvert.",
    delete_need:
      "Le besoin n'existe pas dans ce retour : il est supprimé, et sa demande le perd. « Annuler » dans l'historique le remet, avec sa clé et sa place.",
    split_need:
      "La première partie reste ce besoin (sa clé, sa place) ; la seconde devient un nouveau besoin, au même endroit. Chaque partie garde ses citations.",
    merge_needs:
      "Deux besoins du même retour n'en font plus qu'un : celui-ci garde sa clé et sa place, l'autre disparaît et ses citations le rejoignent.",
    release:
      "Le besoin quitte sa demande. « Plus tard » : il reviendra avec les besoins en attente. « Sans suite » : il en reste dehors, sauf si vous le remettez.",
    exclude:
      "Le retour ne sera plus proposé à l'analyse. Ce qui y a été lu reste où c'est : pour défaire un besoin, utilisez son menu.",
    include: "Le retour revient dans la file d'analyse ; la prochaine analyse le reprend.",
    reclassify:
      "Une fonctionnalité se classe par RICE, un bug se trie par gravité. Ses besoins changent de type avec elle ; ce que vous aviez fixé reste dans l'historique.",
    merge_theme:
      "Les demandes du thème retiré rejoignent celui que vous gardez ; le thème retiré est supprimé. Une nouvelle analyse garde ce regroupement.",
    delete_theme: "Seul un thème vide se supprime : s'il contient encore des demandes, fusionnez-le plutôt.",
    create_theme:
      "Un thème que vous nommez, à partir des demandes que vous choisissez. Une nouvelle analyse le garde, avec ses demandes.",
    bug_severity:
      "Votre gravité s'affiche à côté de celle du calcul, qui reste visible. « Celle du calcul » retire la vôtre.",
    bug_status: "« À corriger » le place dans la réserve de bugs du sprint ; « Ne sera pas corrigé » demande votre raison.",
  },
  confirm: {
    edit_need: "Enregistrer",
    add_need: "Ajouter le besoin",
    delete_need: "Supprimer le besoin",
    split_need: "Scinder",
    merge_needs: "Fusionner",
    release: "Sortir le besoin",
    exclude: "Sortir de l'analyse",
    include: "Remettre dans l'analyse",
    reclassify: "Changer le type",
    merge_theme: "Fusionner",
    delete_theme: "Supprimer le thème",
    create_theme: "Créer le thème",
    bug_severity: "Enregistrer",
    bug_status: "Enregistrer",
  },
  problems: {
    short: (min) => `${min} caractères au moins.`,
    too_long: (max) => `${max} caractères au plus.`,
    unchanged: "C'est déjà la phrase affichée.",
    no_quote: "Il faut au moins une citation du client.",
    too_many_quotes: (max) => `${max} citations au plus.`,
    empty: "Le libellé est vide.",
    no_request: "Choisissez au moins une demande.",
    no_reason: "Dites pourquoi il ne sera pas corrigé.",
  },
  need: {
    name: (n, feedback) => `besoin n° ${n} de ${feedback}`,
    reword: "Reformuler",
    rewordLabel: (need) => `Reformuler le ${need}`,
    more: (need) => `Plus d'actions sur le ${need}`,
    keys: "Entrée enregistre · Échap annule",
    save: "Enregistrer",
    saving: "Enregistrement…",
    cancel: "Annuler",
  },
  marked: {
    added: "ajouté par vous",
    end: "fin",
    removed: "retiré",
    describe: ({ agent, person, deleted }, name) => {
      if (agent === 0 && deleted === 0) return "Écrit par vous.";
      const changes = [
        person > 0 && `${plural(person, "mot ajouté", "mots ajoutés")} par vous`,
        deleted > 0 && plural(deleted, "mot retiré", "mots retirés"),
      ].filter(Boolean);
      return `Écrit par ${name}${changes.length ? ` ; ${changes.join(", ")}` : ""}.`;
    },
    yourWords: (n) => `${plural(n, "mot", "mots")} de vous`,
  },
  title: { keys: "Entrée enregistre · Échap annule" },
  menu: {
    split: "Scinder en deux…",
    merge: "Fusionner avec un autre besoin…",
    release: (request) => `Sortir de ${request}…`,
    delete: "Supprimer le besoin…",
    exclude: "Sortir de l'analyse…",
    include: "Remettre dans l'analyse…",
    mergeTheme: "Fusionner avec un autre thème…",
    deleteTheme: "Supprimer le thème…",
  },
  add: {
    button: "Ajouter un besoin",
    kind: "Type",
    statement: "Le besoin, dans vos mots",
    quotes: "Les mots du client",
    quotesHint: "Copiés du message, tels quels : une citation par ligne, trois au plus.",
    fromSelection: "Repris des mots que vous aviez sélectionnés dans le message.",
  },
  split: {
    first: (n) => `Partie 1 : reste le besoin n° ${n}`,
    second: "Partie 2 : un nouveau besoin",
    statement: "La phrase",
    quotes: "Ses citations (une par ligne)",
  },
  merge: { other: "L'autre besoin de ce retour", statement: "La phrase du besoin fusionné" },
  release: {
    later: "Plus tard",
    laterHint: "Il revient avec les besoins en attente, à la prochaine analyse.",
    excluded: "Sans suite",
    excludedHint: "Il reste dehors, sauf si vous le remettez.",
  },
  kind: { change: "Changer le type", changeLabel: (request) => `Changer le type de ${request}` },
  theme: {
    more: (theme) => `Plus d'actions sur ${theme}`,
    other: "Autre thème",
    keep: "Thème gardé",
    keepThis: (key) => `Garder ${key}`,
  },
  create: {
    button: "Nouveau thème",
    label: "Libellé",
    requests: "Ses demandes",
    search: "Filtrer les demandes",
    none: "Aucune demande ne correspond.",
    chosen: (n) => (n === 0 ? "Aucune demande choisie" : plural(n, "demande choisie", "demandes choisies")),
    outside: "hors thème",
    summary: "Résumé, en une phrase (facultatif)",
  },
  bug: {
    change: "Modifier",
    severityLabel: (request) => `Modifier la gravité de ${request}`,
    statusLabel: (request) => `Modifier le statut de ${request}`,
    severity: "Gravité",
    code: (severity) => `Celle du calcul (${severity})`,
    note: "Votre note (facultatif)",
    reason: "Votre raison",
    status: "Statut",
  },
  done: {
    line: (text) => `C'est fait : ${text}.`,
    undo: "Annuler",
    undoing: "Annulation…",
    undone: "C'est annulé : tout est revenu comme avant.",
    dismiss: "Masquer",
  },
};
