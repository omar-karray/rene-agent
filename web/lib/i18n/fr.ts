/**
 * French product copy: the default locale and the reference dictionary. `Dictionary` is derived from it, so the English
 * one (en.ts) fails `tsc` on a missing or extra key. Generated content (themes, stories, rationales) is not here: it
 * stays French because the customer data is French.
 */
export const fr = {
  shell: {
    nav: "Écrans",
    soon: "bientôt",
    console: "Console développeur",
    language: "Langue",
  },
  screens: {
    insights: {
      label: "Insights",
      summary:
        "Les thèmes qui ressortent des retours clients : volume, tendance, pic, sentiment et citations, avec un accès direct aux retours d'origine.",
    },
    priorisation: {
      label: "Priorisation",
      summary:
        "Un classement RICE, MoSCoW ou valeur/effort, chaque facteur modifiable, avec la justification et les preuves de chaque score.",
    },
    stories: {
      label: "User stories",
      summary:
        "Relire la user story proposée, la corriger, puis la valider et l'envoyer dans Plane, la régénérer ou la rejeter.",
    },
    reglages: {
      label: "Réglages",
      summary: "Choisir le modèle (local, cloud ou rejeu) sans redémarrer, et voir l'état de chaque service.",
    },
    etat: {
      label: "État du système",
      summary: "Les services dont PO Copilot dépend, vérifiés en continu.",
    },
  },
  home: {
    title: "L'assistant IA du Product Owner",
    intro:
      "PO Copilot lit les retours clients de tous les canaux, propose des priorités et rédige les user stories. Chaque proposition garde ses preuves, et rien n'est écrit dans Plane sans votre validation.",
    step: (n: number) => `Étape ${n}`,
    steps: {
      comprendre: {
        title: "Comprendre",
        text: "Lire les e-mails, tickets et commentaires, et en tirer des thèmes chiffrés.",
      },
      arbitrer: { title: "Arbitrer", text: "Classer les besoins avec un score explicable, preuves à l'appui." },
      formaliser: {
        title: "Formaliser",
        text: "Rédiger les user stories et les envoyer dans Plane, après votre validation.",
      },
    },
    screens: "Les écrans",
  },
  comingSoon: {
    eyebrow: "À venir",
    notBuilt: "Cet écran n'est pas encore construit.",
    seeStatus: "Voir l'état du système",
  },
  badge: {
    text: (value: string) => `Modèle : ${value}`,
    providers: { local: "Local", mistral: "Mistral", replay: "Rejeu" },
    apiDown: "API injoignable",
    apiDownTitle: "L'API de PO Copilot ne répond pas.",
    pendingTitle: "Vérification en cours.",
    recordings: (n: number) => `${n} enregistrement${n > 1 ? "s" : ""}`,
    replayTitle: "Les réponses sont rejouées depuis des enregistrements : aucun modèle n'est appelé.",
    unknownTitle: "État du modèle inconnu.",
    responds: (model: string) => `${model} répond.`,
    problems: { unreachable: "injoignable", misconfigured: "mal configuré", model_missing: "modèle absent" },
  },
  health: {
    title: "État du système",
    subtitle: (seconds: number) =>
      `Les services dont PO Copilot dépend, vérifiés automatiquement toutes les ${seconds} secondes.`,
    overall: {
      ok: { label: "Tout fonctionne", description: "Tous les services répondent normalement." },
      degraded: {
        label: "Fonctionnement dégradé",
        description: "Un service répond mal ou un service optionnel est arrêté ; l'essentiel reste utilisable.",
      },
      down: {
        label: "Service indisponible",
        description: "Un service indispensable ne répond pas : PO Copilot ne peut pas fonctionner normalement.",
      },
      unknown: { label: "État inconnu", description: "L'API répond, mais sans le détail des vérifications." },
    },
    status: {
      ok: "Opérationnel",
      degraded: "Dégradé",
      down: "En panne",
      disabled: "Désactivé",
      unknown: "Inconnu",
    },
    checks: {
      database: "Base de données",
      storage: "Stockage",
      mailpit: "Messagerie (Mailpit)",
      plane: "Backlog (Plane)",
      llm_local: "Modèle local (LM Studio)",
      llm_mistral: "Modèle cloud (Mistral)",
      llm_replay: "Rejeu des réponses",
    },
    required: "Indispensable",
    optional: "Optionnel",
    columns: { service: "Service", status: "État", latency: "Temps de réponse", detail: "Détail" },
    activeModel: "Modèle actif :",
    version: "Version :",
    lastCheck: "Dernière vérification :",
    refresh: "Vérifier maintenant",
    unreachable: "Impossible de joindre l'API de PO Copilot",
    unreachableHint: "Les vérifications s'afficheront dès qu'elle répondra.",
    technicalDetail: "Détail technique :",
    stale: "La dernière vérification a échoué ; les résultats ci-dessous sont ceux de la vérification précédente.",
    noDetails: "Détails indisponibles : l'API ne fournit pas encore le détail des vérifications service par service.",
  },
};

export type Dictionary = typeof fr;
