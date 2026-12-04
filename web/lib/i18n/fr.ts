/**
 * French product copy: the default locale and the reference dictionary. `Dictionary` is derived from it, so the English
 * one (en.ts) fails `tsc` on a missing or extra key. Generated content (themes, stories, rationales) is not here: it
 * stays French because the customer data is French.
 */
import type {
  Channel,
  ImpactLevel,
  Lens,
  Moscow,
  MoscowReason,
  PrioritizeStep,
  Quadrant,
  Segment,
  Severity,
  StoryAction,
  StoryStatus,
} from "../product";
import type { StepState } from "../run-trace";

const plural = (n: number, one: string, many: string) => `${n} ${n > 1 ? many : one}`;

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
  common: {
    loading: "Chargement…",
    retry: "Réessayer",
    technicalDetail: "Détail technique :",
    feedback: (id: number | string) => `retour #${id}`,
    channels: {
      email: "E-mail",
      intake: "Ticket Plane",
      comment: "Commentaire Plane",
      inapp: "In-app",
    } satisfies Record<Channel, string>,
    segments: { smb: "TPE / PME", mid: "ETI", enterprise: "Grand compte" } satisfies Record<Segment, string>,
    errors: {
      unreachable: "L'API de PO Copilot ne répond pas. Vérifiez l'état du système, puis réessayez.",
      notFound: "Élément introuvable.",
      conflict: "Action impossible pour l'instant : une autre action est en cours ou déjà faite.",
      invalid: "La demande a été refusée : une valeur n'est pas valide.",
      model: "Le modèle n'a pas répondu correctement. Réessayez dans un instant, ou changez de modèle dans les réglages.",
      unexpected: (status: number) => `Erreur inattendue de l'API (HTTP ${status}).`,
    },
  },
  themes: {
    subtitle: "Les thèmes tirés des retours clients, du plus large au plus petit, avec la demande qui en découle.",
    count: (n: number) => plural(n, "thème", "thèmes"),
    empty: "Aucun thème pour l'instant : les retours n'ont pas encore été analysés.",
    size: (n: number) => plural(n, "retour", "retours"),
    accounts: (n: number) => plural(n, "compte", "comptes"),
    rising: "En hausse",
    flagged: "Retour signalé",
    flaggedWhy:
      "Contient des instructions adressées à l'IA. Lu une fois comme donnée à l'extraction, qui l'a signalé ; jamais remontré à un modèle ensuite, jamais compté dans le score. Il reste compté dans le volume du thème.",
    flaggedShow: "Voir le message",
    risingDetail: (recent: number, previous: number) =>
      `${plural(recent, "retour", "retours")} ces 14 derniers jours, contre ${previous} les 14 jours d'avant`,
    userProblem: "Problème utilisateur",
    request: "Demande",
    noRequest: "Aucune demande liée pour l'instant.",
    matched: (ref: string) => `Déjà au backlog : ${ref}`,
    newNeed: "Besoin nouveau",
    bug: "Bug : part en triage",
    quotes: "Ce que disent les clients",
    noQuotes: "Aucune citation à montrer.",
  },
  triage: {
    badge: (severity: Severity) => `Bug · ${severity}`,
    levels: {
      S1: "Bloquant et large",
      S2: "Bloquant ou large",
      S3: "Ni bloquant ni large",
    } satisfies Record<Severity, string>,
    blocking: (n: number) => (n === 0 ? "aucun compte bloqué" : plural(n, "compte bloqué", "comptes bloqués")),
    accounts: (n: number, enterprise: number) =>
      `${plural(n, "compte touché", "comptes touchés")}${enterprise > 0 ? ` dont ${plural(enterprise, "grand compte", "grands comptes")}` : ""}`,
    reported: (first: string, last: string) =>
      first === last ? `signalé le ${first}` : `signalé du ${first} au ${last}`,
    recent: (n: number) => `${plural(n, "signalement", "signalements")} ces 14 derniers jours`,
    rule: (blocking: number, large: number) =>
      `Bloquant : au moins ${blocking} comptes en urgence 3 (quelque chose est cassé). Large : au moins ${large} comptes, ou un grand compte. L'ancienneté s'affiche, elle ne change pas la gravité.`,
    evidence: (n: number) => `Voir les ${plural(n, "signalement lu", "signalements lus")}`,
    suspicious: (ids: number[]) =>
      `${ids.map((id) => `Retour #${id}`).join(", ")} écarté : il contient des instructions adressées à l'IA.`,
  },
  ranking: {
    subtitle:
      "Le classement RICE des demandes : le modèle juge l'Impact, le code compte et calcule tout le reste. Vos corrections reclassent aussitôt.",
    lens: "Lentille stratégique",
    lensNone: "Aucune (un compte = 1)",
    lenses: {
      croissance_enterprise: "Croissance enterprise",
      retention_smb: "Rétention SMB",
    } satisfies Record<Lens, string>,
    run: "Relancer l'analyse des priorités",
    runHint: "Le modèle relit chaque demande : quelques minutes.",
    runConflict: "Une analyse est déjà en cours (des priorités ou des retours) : attendez qu'elle se termine.",
    runConflictPrioritize: "Une analyse des priorités était déjà en cours : voici où elle en est.",
    runConflictAnalysis:
      "L'analyse des retours clients est en cours : relancez l'analyse des priorités quand elle sera terminée.",
    progress: {
      title: (id: number) => `Analyse des priorités · run #${id}`,
      steps: {
        collect: "Collecte des demandes",
        impact: "Évaluation de l'impact",
        moscow: "Proposition MoSCoW",
        ranking: "Calcul du classement",
        explain: "Explications",
        save: "Enregistrement",
      } satisfies Record<PrioritizeStep, string>,
      states: {
        waiting: "en attente",
        running: "en cours",
        done: "terminé",
        failed: "en échec",
        skipped: "non exécuté",
      } satisfies Record<StepState, string>,
      calls: (n: number, failed: number) =>
        `${plural(n, "appel au modèle", "appels au modèle")}${failed ? ` (dont ${failed} en échec)` : ""}`,
      elapsed: (duration: string) => `Temps écoulé : ${duration}`,
      error: "Erreur :",
      running:
        "Le modèle relit chaque demande, une à la fois. Vous pouvez quitter la page : l'analyse continue, et la page la retrouve à votre retour.",
      done: "Terminé : le classement ci-dessous est celui de ce run.",
      failed: "L'analyse des priorités a échoué : le classement ci-dessous est toujours celui d'avant.",
      stopped:
        "Le modèle ne répond plus : l'analyse s'est arrêtée avant la fin et n'a rien enregistré. Le classement ci-dessous est celui d'avant.",
      lost: "Le suivi en direct de ce run n'est plus disponible. Rechargez le classement dans quelques minutes.",
    },
    reload: "Recharger le classement",
    scoredAt: (run: number, date: string) => `Jugements du modèle : run #${run}, ${date}.`,
    capacity: (points: string) => `Capacité du sprint : ${points} points.`,
    empty: "Rien n'est encore classé. Lancez l'analyse des priorités pour obtenir un premier classement.",
    columns: {
      rank: "Rang",
      title: "Demande",
      reach: "Reach",
      impact: "Impact",
      confidence: "Confiance",
      effort: "Effort",
      rice: "RICE",
      quadrant: "Quadrant",
      moscow: "MoSCoW",
      flags: "Signaux",
    },
    impactLevels: {
      minimal: "Minimal",
      low: "Faible",
      medium: "Moyen",
      high: "Fort",
      massive: "Massif",
    } satisfies Record<ImpactLevel, string>,
    confidenceLevels: { low: "faible", medium: "moyenne", high: "forte" } as Record<string, string>,
    moscow: { must: "Must", should: "Should", could: "Could", wont: "Won't" } satisfies Record<Moscow, string>,
    moscowReasons: {
      within_budget: "dans la capacité du sprint",
      demoted_over_budget: "rétrogradée : la capacité est dépassée",
      over_capacity: "au-delà de la capacité",
      proposed_wont: "proposée en Won't",
    } satisfies Record<MoscowReason, string>,
    moscowFrom: (proposed: string) => `proposé : ${proposed}`,
    quadrants: {
      quick_win: "Gain rapide",
      big_bet: "Gros pari",
      fill_in: "Bouche-trou",
      time_sink: "Gouffre",
    } satisfies Record<Quadrant, string>,
    flags: {
      single_account_pressure: "Pression d'un seul compte",
      suspicious_evidence_excluded: "Retour suspect écarté",
      weak_signal: "Signal faible",
      no_evidence: "Sans preuve",
    } as Record<string, string>,
    relayed: "Relayé par l'équipe commerciale",
    matched: (ref: string) => `au backlog : ${ref}`,
    details: "Détails",
    hideDetails: "Masquer",
    rationale: "Pourquoi ce rang",
    rationaleMissing: "Pas d'explication du modèle pour cette demande.",
    rationaleStale:
      "Explication écrite pour un classement précédent : le rang ou les facteurs ont changé depuis (correction ou lentille).",
    factors: {
      reach: (accounts: number) => `${plural(accounts, "compte distinct", "comptes distincts")}`,
      weighted: "pondéré par la lentille",
      impact: "Justification de l'Impact",
      cited: "Retours cités :",
      confidence: (items: number, channels: number) =>
        `${plural(items, "retour", "retours")} sur ${plural(channels, "canal", "canaux")}`,
      checks: {
        volume_ok: "Volume suffisant",
        channels_ok: "Plusieurs canaux",
        agreement_ok: "Retours concordants",
      },
      pressureCap: "Plafonnée : la pression vient d'un seul compte",
      suspicious: (ids: string[]) =>
        `${ids.map((id) => `Retour #${id}`).join(", ")} écarté : il contient des instructions adressées à l'IA ; le score est le même sans lui.`,
      relayed: (ids: string[]) =>
        `${plural(ids.length, "retour écrit", "retours écrits")} par l'équipe commerciale pour le compte : ${ids.map((id) => `#${id}`).join(", ")}`,
      effortPoints: (points: string) => `${points} points`,
      effortTshirt: (size: string) => `estimé par le modèle : taille ${size}`,
      effortGiven: "estimé en points",
      value: "Valeur (R × I × C)",
    },
    override: {
      title: "Votre correction",
      hint: "Vous corrigez les jugements, pas les comptages : Reach et Confiance viennent des retours.",
      impact: "Impact",
      effort: "Effort (points)",
      moscow: "Plafond MoSCoW",
      model: "Valeur du modèle",
      apply: "Appliquer",
      applying: "Reclassement…",
      clearAll: "Tout effacer",
      po: "PO",
      poTitle: "Valeur fixée par le PO",
      invalid: "Valeur refusée : l'effort doit être un nombre de points entre 0 et 100.",
      notFound: "Cette demande n'existe plus : rechargez le classement.",
    },
    excluded: "Bugs : en triage par gravité, jamais classés",
    unscored: "Demandes non classées",
    reasons: {
      bug_triage: "Bug : triage par gravité",
      no_scorable_evidence: "Aucun retour d'un compte client identifié : Reach ne peut rien compter",
      not_assessed: "Pas encore évaluée par le modèle (ou son évaluation a échoué au dernier run)",
    } as Record<string, string>,
  },
  stories: {
    subtitle:
      "Choisissez une demande, faites rédiger la story, corrigez-la, puis validez-la : c'est seulement là qu'elle part dans Plane.",
    pick: "Demande",
    pickPlaceholder: "Choisir une demande…",
    bugOption: "bug, en triage : pas de story",
    evidence: (n: number) => plural(n, "preuve", "preuves"),
    draft: "Rédiger la story",
    drafting: "Rédaction en cours…",
    draftHint: "Un appel au modèle, environ 10 secondes. Rien n'est écrit dans Plane à cette étape.",
    open: "Ouvrir la story n°",
    openButton: "Ouvrir",
    heading: (id: number) => `Story #${id}`,
    statuses: {
      draft: "Brouillon : attend votre décision",
      approved: "Validée",
      pushed: "Envoyée dans Plane",
      rejected: "Rejetée",
    } satisfies Record<StoryStatus, string>,
    fields: {
      title: "Titre",
      as_a: "En tant que",
      i_want: "je veux",
      so_that: "afin que",
      criteria: "Critères d'acceptation",
      given: "Étant donné",
      when: "quand",
      then: "alors",
      out_of_scope: "Hors périmètre",
      dependencies: "Dépendances",
      open_questions: "Questions ouvertes",
      persona: "Persona",
      evidence: "Preuves (retours clients)",
    },
    readOnly: "La persona et les preuves ne se modifient pas : vous corrigez les mots, pas les preuves.",
    criterion: (n: number) => `Critère ${n}`,
    addCriterion: "Ajouter un critère",
    criteriaBounds: (min: number, max: number) => `Entre ${min} et ${max} critères.`,
    add: "Ajouter",
    remove: "Retirer",
    none: "Aucun.",
    edited: "Modifiée : vos corrections partiront avec la validation.",
    actions: {
      approve: "Valider et envoyer dans Plane",
      regenerate: "Régénérer",
      reject: "Rejeter",
    } satisfies Record<StoryAction, string>,
    working: {
      approve: "Envoi dans Plane…",
      regenerate: "Nouvelle rédaction…",
      reject: "Rejet…",
    } satisfies Record<StoryAction, string>,
    pushed: (ref: string) => `Envoyée dans Plane : ${ref}`,
    pushedId: (id: string) => `Envoyée dans Plane (identifiant interne de Plane : ${id})`,
    exportKey: "Copie exportée :",
    rejected: "Story rejetée : rien n'a été envoyé dans Plane.",
    notWaiting: "Cette story n'attend plus de décision.",
    errors: {
      draftBug: "Cette demande est un bug : elle part en triage par gravité, pas en user story.",
      draftNotFound: "Cette demande n'existe plus, ou n'a aucune preuve.",
      notFound: "Aucune story avec ce numéro.",
      conflict: "Cette story n'attend plus de décision : elle a déjà été validée, rejetée ou envoyée.",
      invalid: "La story modifiée a été refusée : vérifiez qu'aucun champ n'est vide ou trop court.",
      tooShort: "Un champ est vide ou trop court.",
    },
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
