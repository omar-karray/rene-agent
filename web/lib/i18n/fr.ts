/**
 * French product copy: the default locale and the reference dictionary. `Dictionary` is derived from it, so the English
 * one (en.ts) fails `tsc` on a missing or extra key. Generated content (themes, stories, rationales) is not here: it
 * stays French because the customer data is French. The product's name and its lines come from lib/brand.ts (ADR-048).
 */
import { BRAND } from "../brand";
import type { Role } from "../account";
import type {
  BatchItemOutcome,
  BatchStatus,
  Channel,
  CostArea,
  FeedbackKind,
  ImpactLevel,
  InvestKey,
  InvestLevel,
  Moscow,
  MoscowReason,
  Relation,
  Resolution,
  RequestKind,
  Segment,
  Severity,
  SkipReason,
  StoryAction,
  StoryStatus,
  UnrankedReason,
} from "../product";
import type { SampleError } from "../sample";
import type { StoryState } from "../stories";
import type { FocusType, Page, Phase, RecordType, RefType, SectionType } from "../assistant";
import type {
  ChangeActor,
  ChangeOperation,
  ChangeTargetType,
  ChangeVia,
  NeedAside,
  PageOperation,
  ProposalStatus,
  Refusal,
  TargetType,
  UndoRefusal,
} from "../changes";
import type { AnalyzeStep, StepState } from "../run-trace";
import type { ProposalLineWords } from "../proposal-line";
import type {
  BarSegment,
  ConfidenceLevel,
  CutLineCrossing,
  EffortSource,
  MoveKind,
  MoveWords,
  NotRankedReason,
  PlanFlag,
  PlanStep,
  SprintChange,
  StaleFact,
} from "../plan";
import type { MatchRelation, StateGroup, Via } from "../flux";
import type { ThemeChoice } from "../theme";
import type { Locale } from "./locale";
import type { NoticeGraph, NoticeOutcome } from "../activity";
import { formatKey } from "../keys";
import { GUIDED_FR } from "./guided-fr";
import { INBOX_FR } from "./inbox-fr";
import { CLEANUP_FR } from "./cleanup-fr";
import { HEARD_FR } from "./heard-fr";
import { LIVE_FR } from "./live-fr";
import { ORGANISE_FR } from "./organise-fr";
import type { SignInWords } from "../../components/kit/auth/words";
import { MODEL_MENU_FR } from "./model-menu-fr";
import { SKILL_CHIP_FR } from "./skill-chip-fr";
import { BUG_FR } from "./bug-fr";
import { PO_EDITS_FR } from "./po-edits-fr";
import { STORY_LINES_FR } from "./story-lines-fr";
import { REVIEW_FR } from "./review-fr";

const plural = (n: number, one: string, many: string) => `${n} ${n > 1 ? many : one}`;

/** The objects the side panel shows, by their names in its header (« Thème TH-1 »). */
type PanelKind = "feedback" | "theme" | "request" | "story";
const PANEL_KINDS: Record<PanelKind, string> = { feedback: "Retour", theme: "Thème", request: "Demande", story: "Story" };

export const fr = {
  shell: {
    nav: "Écrans",
    settings: "Réglages",
    docs: "Documentation",
    docsTitle: `La documentation de ${BRAND.name}, dans un nouvel onglet`,
    /* The footer of every screen: the product's line and its author. */
    credit: `${BRAND.name}, le copilote des PO · conçu et réalisé par Omar Karray`,
    language: "Langue",
    languageCurrent: (name: string) => `Langue : ${name}`,
    /* Each language named in itself, as a language menu does. */
    languages: { fr: "Français", en: "English" } satisfies Record<Locale, string>,
    theme: "Thème",
    themeCurrent: (name: string) => `Thème : ${name}`,
    themes: { light: "Clair", dark: "Sombre", system: "Système" } satisfies Record<ThemeChoice, string>,
    menu: "Ouvrir le menu des écrans",
    /* The account menu (components/account-menu.tsx): the person the sign-in names, their role, the sign-out. */
    account: {
      open: "Ouvrir le menu du compte",
      openAs: (name: string) => `Ouvrir le menu du compte (${name})`,
      local: "Session locale",
      localHint: "Pas de connexion sur cette machine",
      unavailable: "Compte indisponible",
      /* From the sign-in's groups (`admins`, `reviewers`); any other group: a plain member. */
      roles: { admin: "Administrateur", reviewer: "Relecteur", member: "Membre" } satisfies Record<Role, string>,
      settings: "Réglages",
      signOut: "Se déconnecter",
    },
    tagline: BRAND.short.fr,
  },
  /*
   * Every page: its name in the nav (`label`), its title naming the object, and one practical line for the PO, what
   * the page holds and what to do there (`subtitle`). Accueil's title is the product's full line.
   */
  screens: {
    accueil: {
      label: "Tableau de bord",
      title: "Tableau de bord",
      subtitle:
        "Ce qui a changé depuis votre dernière visite et ce qui attend votre décision : les bugs à traiter, " +
        "les thèmes en hausse, les stories à relire. Ouvrez une ligne pour l'aperçu.",
    },
    flux: {
      label: "Flux",
      title: "Flux",
      subtitle: `Les retours clients à gauche, à mesure qu'ils arrivent, avec la lecture de ${BRAND.name} ; le backlog Plane à droite. Cliquez un retour pour l'ouvrir dans le panneau et voir où il a mené, ou un élément du backlog pour ne garder que les retours derrière lui.`,
    },
    analyse: {
      label: "Analyse",
      title: "Analyse",
      subtitle: `${BRAND.name} a lu chaque retour de vos clients, en a tiré les besoins exprimés et les a transformés en demandes, rapprochées de votre backlog et rassemblées par thème. Les demandes qui ne rejoignent aucun thème sont dans « Hors thème ». Ouvrez un thème pour l'aperçu, ↗ pour sa page.`,
    },
    demandes: {
      label: "Demandes",
      title: "Demandes",
      subtitle: `Toutes les demandes que ${BRAND.name} a tirées des retours de vos clients : les fonctionnalités qu'ils attendent et les bugs que plusieurs comptes signalent. Leur ordre se décide dans Priorisation. Ouvrez une demande pour l'aperçu, ↗ pour sa page.`,
    },
    priorisation: {
      label: "Priorisation",
      title: "Priorisation",
      subtitle: `Le plan des prochains sprints : les fonctionnalités par MoSCoW puis RICE, les bugs par gravité. Chaque chiffre est calculé par le code ; ${BRAND.name} évalue l'Impact et la taille, vous décidez.`,
    },
    stories: {
      label: "Stories",
      title: "User stories",
      subtitle: `Rédigées par ${BRAND.name} à partir d'une demande, vérifiées INVEST et estimées. Relisez, corrigez les mots, validez : rien ne part dans Plane sans votre validation.`,
    },
    reglages: {
      label: "Réglages",
      title: "Réglages",
      subtitle:
        `Le modèle qui vous répond dans la conversation avec ${BRAND.name}, et l'état des services dont il dépend.`,
    },
    etat: {
      label: "État du système",
      title: "État du système",
      subtitle: (seconds: number) =>
        `Les services dont ${BRAND.name} dépend, vérifiés toutes les ${seconds} secondes. Si un écran ne répond plus, voyez ici quel service est en cause.`,
    },
  },
  /* The Tableau de bord: what changed since the last visit and what waits for the PO. Every number is the API's. */
  dashboard: {
    tagline: BRAND.tagline.fr, // the product's full line, above the title (the home's, ADR-048)
    window: "Depuis votre dernière visite",
    windowDates: (since: string, until: string) => `du ${since} au ${until}`,
    windowHint: "Votre dernière visite est fixée à 7 jours avant la date du jour de la démo.",
    accounts: (n: number) => `de ${plural(n, "compte", "comptes")}`,
    seeAll: "Voir tout",
    figures: {
      label: "En chiffres",
      feedback: "Nouveaux retours",
      themes: "Thèmes",
      requests: "Demandes",
      stories: "Stories",
      newThemes: (n: number) => (n === 0 ? "aucun nouveau" : plural(n, "nouveau", "nouveaux")),
      ranked: (n: number) => (n === 0 ? "aucune classée" : plural(n, "classée", "classées")),
      pushed: (n: number) => (n === 0 ? "aucune dans Plane" : `${n} dans Plane`),
    },
    bugs: {
      label: "Bugs à traiter",
      hint: (s1: number, s2: number) =>
        `${s1} en S1, ${s2} en S2. À gravité égale, le plus de comptes touchés en tête.`,
      empty: "Aucun bug S1 ou S2 : rien ne bloque vos clients aujourd'hui.",
      isNew: "Nouveau",
      isNewHint: "Premier signalement depuis votre dernière visite",
      newReports: (n: number) => `+${plural(n, "signalement", "signalements")} depuis votre visite`,
      accountsHint: "Comptes qui ont signalé ce bug",
      hidden: (n: number) => `${plural(n, "autre bug", "autres bugs")} dans la priorisation`,
    },
    rising: {
      label: "Thèmes en hausse",
      hint: "Retours des 14 derniers jours contre les 14 d'avant, la plus forte hausse en tête.",
      empty: "Aucun thème en hausse sur les 14 derniers jours.",
      versus: "contre",
      riseHint: "Retours des 14 derniers jours, contre les 14 jours d'avant",
      hidden: (n: number) => `${plural(n, "autre thème", "autres thèmes")} en hausse dans l'analyse`,
    },
    stories: {
      label: "Stories à relire",
      hint: `Rédigées par ${BRAND.name}, elles attendent votre validation avant d'aller dans Plane.`,
      empty: "Aucune story n'attend votre relecture.",
      review: "À relire",
      points: (n: number): string => (n > 1 ? "points" : "point"), // after the number, shown apart
      hidden: (n: number) => `${plural(n, "autre story", "autres stories")} à relire`,
    },
    speaking: {
      label: "Qui parle",
      hint: "Les nouveaux retours par canal et les comptes les plus actifs, depuis votre dernière visite.",
      channelsLabel: (shares: string) => `Nouveaux retours par canal : ${shares}`,
      channels: "Par canal",
      accounts: "Les plus actifs",
      unattributed: (n: number) => `${n} sans compte identifié`,
      flagged: (n: number) => `${plural(n, "retour signalé", "retours signalés")} : instructions adressées à l'IA`,
      seeFeedback: (n: number) => (n === 1 ? "Voir le retour" : `Voir les ${n} retours`),
      seeLatest: (n: number) => `Voir les ${n} plus récents`,
      feedbackTitle: "Nouveaux retours depuis votre dernière visite",
    },
  },
  strategy: {
    title: (name: string) => `Ce que change la lentille « ${name} »`,
    rule: "Une lentille ne change qu'une chose : dans Reach, chaque compte qui exprime le besoin compte pour le poids de son segment. Impact, Confidence et Effort ne bougent pas : une demande monte ou descend seulement par les comptes qui la portent.",
    weights: "Poids dans Reach",
    weight: (w: string) => `× ${w}`,
    serves: "Objectifs servis",
    wikiPage: "Les lentilles dans le wiki Cadenza",
    unavailable: "Les lentilles ne sont pas disponibles pour l'instant.",
  },
  common: {
    loading: "Chargement…",
    /* A two-pane workspace's controls (Flux, Priorisation). */
    panes: {
      collapse: (pane: string) => `Replier « ${pane} »`,
      expand: (pane: string) => `Déplier « ${pane} »`,
      resize: "Largeur des colonnes",
      resizeHint:
        "Glisser pour régler la largeur, double-clic pour revenir à la répartition par défaut (flèches au clavier).",
    },
    technicalDetail: "Détail technique :",
    channels: {
      email: "E-mail",
      intake: "Ticket Intake",
      comment: "Commentaire Plane",
      inapp: "In-app",
    } satisfies Record<Channel, string>,
    segments: { smb: "TPE / PME", mid: "ETI", enterprise: "Grand compte" } satisfies Record<Segment, string>,
    errors: {
      unreachable: `L'API de ${BRAND.name} ne répond pas. Vérifiez l'état du système, puis réessayez.`,
      notFound: "Élément introuvable.",
      conflict: "Action impossible pour l'instant : une autre action est en cours ou déjà faite.",
      invalid: "La demande a été refusée : une valeur n'est pas valide.",
      model: "Le modèle n'a pas répondu correctement. Réessayez dans un instant, ou changez de modèle dans les réglages.",
      limit:
        "Limite du fournisseur atteinte : le fournisseur du modèle refuse de nouvelles demandes pour l'instant. Réessayez dans un moment, ou changez de modèle dans les réglages.",
      busy: "Le fournisseur du modèle est très sollicité, réessayez dans un instant.",
      unexpected: (status: number) => `Erreur inattendue de l'API (HTTP ${status}).`,
    },
    /** The provider's rate limit or quota (rev 3): a run's line on a page, and the chat's notice; `when` in the PO's time. */
    limit: {
      minute: (label: string, time: string) =>
        `Limite du fournisseur atteinte : ${label} limite les demandes par minute, de nouveau disponible à ${time}.`,
      day: (label: string, when: string) =>
        `Limite du fournisseur atteinte : quota du jour épuisé chez ${label}, de nouveau disponible ${when}.`,
      unknown: (label: string) => `Limite du fournisseur atteinte chez ${label} : réessayez dans un moment.`,
      /** The provider out of capacity (a 503 « high demand »), not the PO's quota. */
      busy: (label: string) => `Le fournisseur (${label}) est très sollicité, réessayez dans un instant.`,
      todayAt: (time: string) => `aujourd'hui à ${time}`,
      tomorrowAt: (time: string) => `demain à ${time}`,
    },
  },
  themes: {
    count: (n: number) => plural(n, "thème", "thèmes"),
    empty: "Aucun thème pour l'instant : les retours n'ont pas encore été analysés.",
    accounts: (n: number) => plural(n, "compte", "comptes"),
    accountsNoun: (n: number): string => (n > 1 ? "comptes" : "compte"),
    rising: "En hausse",
    flagged: "Retour signalé",
    flaggedWhy:
      "Contient des instructions adressées à l'IA. Lu une fois comme donnée à l'extraction, qui l'a signalé ; jamais remontré à un modèle ensuite, jamais compté dans le score. Il reste compté dans le volume du thème.",
    risingDetail: (recent: number, previous: number) =>
      `${plural(recent, "retour", "retours")} ces 14 derniers jours, contre ${previous} les 14 jours d'avant`,
    noRequest: "Aucune demande liée pour l'instant.",
    builtFrom: (n: number, accounts: number) =>
      `Créé à partir ${n === 1 ? "d'un retour" : `de ${n} retours`}, de ${plural(accounts, "compte", "comptes")}`,
    outside: (n: number) => `${plural(n, "demande hors thème", "demandes hors thème")} →`,
    outsideHint: "Des demandes nées de retours trop isolés pour former un thème : l'onglet « Hors thème » les liste.",
    matched: (ref: string) => `Déjà au backlog : ${ref}`,
    created: (ref: string) => `Au backlog : ${ref}`,
    createdNoRef: (story: number) => `Au backlog via la story ${formatKey("story", story)}`,
    newNeed: "Pas encore au backlog",
    bug: "Bug : part en triage",
    quotes: "Les plus représentatifs",
    quotesHint: (n: number) =>
      n === 1
        ? "Le retour le plus proche du centre du thème, hors retours signalés, avec sa citation clé : celui qui le résume le mieux."
        : `Les ${n} retours les plus proches du centre du thème, hors retours signalés, chacun avec sa citation clé : ceux qui le résument le mieux.`,
    weeks: (counts: number[]) =>
      `Retours par semaine sur les 8 dernières semaines, de la plus ancienne à la plus récente : ${counts.join(", ")}`,
    sentiment: {
      sides: { negative: "négatif", neutral: "neutre", positive: "positif", unknown: "non analysé" },
      sidesMany: { negative: "négatifs", neutral: "neutres", positive: "positifs", unknown: "non analysés" },
    },
    // The numbers block (card, panel, page): one labelled row each, values computed by code.
    countsRows: { volume: "Retours", channels: "Canaux", sentiment: "Ton des retours" },
    toneHint:
      `${BRAND.name} lit le ton de chaque retour, de -1 (exaspéré) à +1 (enthousiaste) : sa température, pas la gravité du sujet. Le code les classe en négatifs, neutres et positifs autour d'une bande neutre fixée dans la stratégie, et les compte.`,
    volume: (n: number, accounts: number) => `${n} ${n > 1 ? "retours" : "retour"} de ${plural(accounts, "compte", "comptes")}`,
    flaggedCount: (n: number) => plural(n, "retour signalé", "retours signalés"),
    seeAll: (n: number) => (n === 1 ? "Voir le retour" : `Voir les ${n} retours`),
    moreProblems: (n: number) => (n === 1 ? "+ 1 autre problème" : `+ ${n} autres problèmes`),
    allFeedback: (n: number) => `Tous les retours (${n}), du plus récent au plus ancien`,
  },
  /* Analyse (TU.7): « what did the assistant understand? ». */
  analyse: {
    tabs: { label: "Vue de l'analyse", themes: "Thèmes", outside: "Hors thème" },
    outside: {
      headline: (n: number) => (n > 1 ? `${n} demandes hors thème` : n === 1 ? "1 demande hors thème" : "Demandes hors thème"),
      why: (n: number, total: number) =>
        `${n} ${n > 1 ? "retours" : "retour"} sur ${total} ne rejoignent aucun thème : des besoins exprimés par peu de clients, ou trop différents des autres. ${BRAND.name} en a tout de même tiré ces demandes, classées avec les autres dans Priorisation ; les retours restent consultables dans le Flux.`,
      views: { label: "Affichage", cards: "Cartes", list: "Liste" },
      requestsEmpty: "Aucune demande hors thème.",
    },
  },
  /* Demandes (TU.7): the catalogue of every request, « what needs exist? ». */
  catalogue: {
    kinds: { label: "Type de demande", all: "Toutes", feature: "Fonctionnalités", bug: "Bugs" },
    search: "Rechercher dans les titres des demandes et les noms des thèmes",
    searchPlaceholder: "Rechercher une demande…",
    clearSearch: "Effacer la recherche",
    count: (shown: number, total: number) =>
      shown === total ? plural(total, "demande", "demandes") : `${shown} sur ${plural(total, "demande", "demandes")}`,
    sortedBy: {
      title: "par titre",
      accounts: "les plus de comptes d'abord, puis les plus de retours",
      evidence: "par nombre de retours",
      rank: "par rang",
    },
    sortLabel: (column: string) => `Trier par ${column.toLowerCase()}`,
    sortMenu: {
      label: "Trier les demandes",
      accounts: "Les plus de comptes",
      evidence: "Les plus de retours",
      rank: "Par rang",
      title: "Par titre (A → Z)",
    },
    filters: {
      label: "Filtres",
      allThemes: "Tous les thèmes",
      noTheme: "Hors thème",
      theme: "Thème",
      backlog: { label: "Backlog", all: "Backlog : tout", in: "Au backlog", out: "Pas encore au backlog" },
      stories: { label: "Stories", all: "Stories : toutes", with: "Avec stories", without: "Sans story", review: "Stories à relire" },
      severity: { label: "Gravité", all: "Toutes gravités", S1: "S1", S2: "S2", S3: "S3", untriaged: "Non trié" },
      reset: "Réinitialiser",
    },
    columns: {
      kind: "Type",
      request: "Demande",
      accounts: "Comptes",
      evidence: "Retours",
      backlog: "Backlog",
      stories: "Stories",
      rank: "Rang",
    },
    feature: "Fonctionnalité",
    bug: "Bug",
    theme: "Thème :",
    inBacklog: (ref: string) => `Au backlog : ${ref}`,
    stories: (n: number) => plural(n, "story", "stories"),
    rankPrefix: "n°",
    rankTitle: "Son rang dans le classement, sans lentille : voir pourquoi, dans le panneau",
    rankLabel: (rank: number, title: string) => `Rang n° ${rank} : pourquoi « ${title} » est à ce rang`,
    notRanked: "Pas encore classée",
    bugNotRanked: "Un bug n'est jamais classé : il est trié par gravité, dans Priorisation › Bugs",
    empty: "Aucune demande pour l'instant : les retours n'ont pas encore été analysés.",
    emptyFiltered: "Aucune demande ne correspond.",
  },
  feedback: {
    open: (id: number) => `Ouvrir le retour ${formatKey("feedback", id)}`,
    notFound: "Ce retour est introuvable : il a peut-être été supprimé lors d'une réinitialisation.",
    empty: "Aucun retour à montrer.",
    language: "Langue",
    kinds: {
      bug: "Bug",
      feature_request: "Demande de fonctionnalité",
      ux: "Ergonomie",
      question: "Question",
      praise: "Compliment",
      churn_risk: "Risque de départ",
    } satisfies Record<FeedbackKind, string>,
    text: "Message complet",
    truncated: "Message coupé à 4 000 caractères.",
    readAll: "Lire tout",
    readLess: "Réduire",
    moreLines: (n: number) => (n === 1 ? "1 ligne de plus" : `${n} lignes de plus`),
    details: "Détails",
    moreActions: "Plus d'actions",
    analyse: "Analyser",
    reanalyse: "Réanalyser",
    decide: `Décider avec ${BRAND.name}`,
    account: "Compte",
    noAccount: "Expéditeur sans compte client identifié : ce retour ne compte dans aucun Reach.",
    segment: "Segment",
    plan: "Offre",
    arr: "ARR",
    relayed: "Écrit par l'équipe Cadenza pour le compte du client : un retour relayé.",
    source: "Source",
    openSource: "Ouvrir dans l'outil d'origine",
    sourceUnchecked: "Lien vers l'outil d'origine pas encore disponible : voici la référence du message.",
    reading: `Lecture de ${BRAND.name}`,
    readingBlock: {
      urgency: (n: number) => `urgence ${n}/3`,
      tone: (side: string) => `ton ${side}`,
      quoteFlagged: "Pas de citation : ce retour est signalé, son message complet est plus haut.",
    },
    readingState: {
      toDecide: "Besoin à décider",
      live: `${BRAND.name} lit ce retour…`,
      liveHint: "Sa lecture s'affiche ici à mesure qu'il l'écrit.",
      failed: `${BRAND.name} n'a pas pu lire ce retour`,
      failedHint: "Rien n'a changé : réessayez dans un instant.",
      retry: "Réessayer",
      empty: "Sa lecture s'affichera ici, besoin par besoin : ce qui est demandé, la phrase qui le dit, et où il mène.",
    },
    moreQuotes: (n: number) => (n === 1 ? "+1 citation" : `+${n} citations`),
    showQuote: "Voir ces mots dans le message",
    resolutions: {
      exists: "Déjà possible",
      known_limit: "Limite connue",
      shipped: "Déjà livré",
      defect: "Défaut",
      new: "Nouveau",
    } satisfies Record<Resolution, string>,
    route: {
      notInBacklog: "Pas encore dans le backlog",
      unplaced: `Pas encore rattaché à une demande : ${BRAND.name} le propose quand vous décidez.`,
      documented: "Déjà couvert par la documentation",
    },
    flag: {
      body: `Ce message contient des instructions adressées à l'IA. ${BRAND.name} l'a lu comme une donnée, sans les suivre.`,
      why: "Pourquoi ?",
    },
    alsoInBacklog: "Aussi dans le backlog",
    rankValue: (n: number) => `n° ${n}`,
    rice: "RICE",
    bugApart: "classé à part, au triage",
    bugLane: (n: number) => `n° ${n} de la voie « Bugs », par gravité`,
    via: {
      request: "demande rapprochée de cet élément",
      story: `story poussée par ${BRAND.name}`,
      bug: BUG_FR.backlogVia,
      comment: "commentaire sous cet élément",
      intake: "arrivé comme ticket Intake",
    } satisfies Record<Via, string>,
    showInBacklog: (ref: string) => `Voir ${ref} dans le backlog`,
    unknownRef: "élément non lu",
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
      `${ids.map((id) => `Retour ${formatKey("feedback", id)}`).join(", ")} écarté : il contient des instructions adressées à l'IA.`,
  },
  analysisRun: {
    newTheme: "Nouveau thème",
    joined: (n: number) => `+${n} au dernier run`,
    title: (id: number) => `Analyse des retours · ${formatKey("run", id)}`,
    steps: {
      read: "Lecture des retours",
      ground: "Vérification dans la documentation",
      themes: "Regroupement en thèmes",
      match: "Rapprochement avec le backlog",
      write: "Rédaction des demandes",
    } satisfies Record<AnalyzeStep, string>,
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
      "Le modèle lit les nouveaux retours un par un. Vous pouvez quitter la page : l'analyse continue, et la page la retrouve à votre retour.",
    done: (read: number, created: number) =>
      read === 0
        ? "Terminé : aucun nouveau retour à analyser."
        : `Terminé : ${plural(read, "retour lu", "retours lus")}, ${created === 0 ? "aucun nouveau thème (ils rejoignent des thèmes existants ou attendent d'être assez nombreux)" : plural(created, "nouveau thème", "nouveaux thèmes")}.`,
    failed: "L'analyse a échoué : les thèmes ci-dessous sont ceux d'avant.",
    stopped:
      "Le modèle ne répond plus : l'analyse s'est arrêtée avant la fin. Ce qui est lu est gardé ; relancez pour finir.",
    /** The provider's limit stopped it (rev 3): `line` is `common.limit`'s. */
    stoppedLimit: (line: string) => `${line} L'analyse s'est arrêtée avant la fin : ce qui est lu est gardé, relancez pour finir.`,
    lost: "Le suivi en direct de ce run n'est plus disponible. Rechargez la page dans quelques minutes.",
  },
  ranking: {
    impactLevels: {
      minimal: "Minimal",
      low: "Faible",
      medium: "Moyen",
      high: "Fort",
      massive: "Massif",
    } satisfies Record<ImpactLevel, string>,
    relayed: "Relayé par l'équipe commerciale",
    isolated: "signal isolé",
    isolatedHint:
      "Cette demande ne vient d'aucun thème : elle repose sur quelques retours, trop peu nombreux ou trop différents pour former un thème.",
  },
  /*
   * Priorisation v2 (TV.1, review §7.5): the plan over a horizon, features then bugs in foldable blocks, the what-if
   * by code, the PO's corrections through the change log. Every number is the API's, formatted by lib/i18n/locale.
   */
  plan: {
    run: "Relancer la priorisation",
    runHint: `${BRAND.name} réévalue les demandes nouvelles ou modifiées ; les autres gardent leur évaluation. Quelques minutes.`,
    runConflict: "Une priorisation ou une analyse est déjà en cours : attendez qu'elle se termine.",
    runConflictPrioritize: "Une priorisation était déjà en cours : voici où elle en est.",
    runConflictAnalysis: "L'analyse des retours est en cours : relancez la priorisation quand elle sera terminée.",
    judged: (run: string, date: string) => `Évaluations : ${run}, ${date}`,
    noRun: "Aucune priorisation encore : lancez-en une pour obtenir un plan.",
    staleJudgments: (n: number) =>
      `${plural(n, "évaluation antérieure", "évaluations antérieures")} aux derniers retours`,
    lens: "Lentille stratégique",
    lensNone: "Aucune (un compte = 1)",
    horizon: "Horizon",
    horizonOption: (n: number) => plural(n, "sprint", "sprints"),
    horizonDefault: "(réglage)",
    horizonSentence: (sprints: number, total: string, reserve: string, features: string) =>
      `Horizon : ${plural(sprints, "sprint", "sprints")} · ${total} points · ${reserve} réservés aux bugs · ${features} pour les fonctionnalités`,
    nextSprint: (points: string) => `Prochain sprint : ${points} points`,
    /* Rev 2 « Tableau » (design-2/priorisation): the toolbar, the plan's frame, its views, rows and groups. */
    horizonTrialSentence: (sprints: number, total: string, reserve: string, features: string) =>
      `Horizon d'essai : ${plural(sprints, "sprint", "sprints")} · ${total} points · ${reserve} réservés aux bugs · ${features} pour les fonctionnalités`,
    lensShort: "Lentille",
    help: "Comment le plan se lit",
    staleShort: (n: number) => `${n} à revoir`,
    staleFilter: "N'afficher que les demandes à revoir",
    staleClear: "Afficher tout le plan",
    committedShort: (committed: string, features: string) => `${committed} / ${features} engagés`,
    sortedBy: "Triées par le plan : MoSCoW, puis RICE",
    views: {
      label: "Vue du plan",
      features: "Fonctionnalités",
      bugs: "Bugs",
      unscored: "Non classées",
    },
    groupPoints: (points: string) => `${points} points`,
    budgetOf: (limit: string) => `sur ${limit}`,
    groupCount: (n: number) => plural(n, "demande", "demandes"),
    show: "Afficher",
    hide: "Replier",
    whyRank: "Pourquoi ce rang ?",
    askRene: `Demander à ${BRAND.name}`,
    askWhy: (key: string, position: number) => `Pourquoi ${key} est ${position === 1 ? "1re" : `${position}e`} ?`,
    rowActions: (key: string) => `Actions sur ${key}`,
    proposalLine: (change: string) => `${BRAND.name} propose : ${change}`,
    proposalHint: "La carte attend dans la conversation.",
    proposalOpen: "Ouvrir la carte",
    bugsOut: "Sortis de la voie",
    bugsOutHint: "corrigés dans Plane, ou « ne sera pas corrigé »",
    bugColumns: { severity: "Gravité", accounts: "Comptes", last: "Dernier", status: "Statut", sheet: "Fiche" },
    runStatus: {
      none: "Aucune priorisation encore",
      progress: (done: number, total: number) => `${done} / ${total}`,
      done: "Classement mis à jour",
      failed: "Échec : le plan d'avant reste en place",
      details: "Détails",
    },
    loadFailed: "Le plan n'a pas pu être chargé.",
    loadFailedHint: "Rien n'est perdu : le dernier plan reste enregistré.",
    retry: "Réessayer",
    /* The plan's three settings, each in one line (TU.12): every number is the API's, formatted. */
    explain: {
      lensNone: "Aucune : chaque compte qui exprime le besoin compte pour 1 dans Reach.",
      lens: "Pondère Reach par segment de client. Impact, Confiance et Effort ne bougent pas.",
      horizon: (sprints: number, sprint: string, total: string) =>
        `Combien de sprints le plan couvre : ${plural(sprints, "sprint", "sprints")} de ${sprint} points, ${total} en tout. Ce qui n'y tient pas passe en « Pas cet horizon ».`,
      lineLabel: "Ligne du prochain sprint",
      line: (sprint: string, reserve: string, points: string) =>
        `Ce qui tient dans un sprint en partant du haut du plan : ${sprint} points par sprint, ${reserve} réservés aux bugs, il en reste ${points}.`,
    },
    capacity: {
      label: "Capacité de l'horizon",
      segments: {
        must: "Must",
        should: "Should",
        could: "Could",
        free: "Libre",
        reserve: "Réserve bugs",
      } satisfies Record<BarSegment["kind"], string>,
      segment: (name: string, points: string) => `${name} : ${points} points`,
      cut: "Ligne du prochain sprint",
      committed: (committed: string, features: string) =>
        `${committed} points engagés sur ${features} pour les fonctionnalités`,
    },
    featuresHint:
      "Dans l'ordre du plan : MoSCoW d'abord, RICE à l'intérieur de chaque catégorie. Le rang RICE reste en colonne. Les demandes épinglées au prochain sprint passent en tête.",
    bugsHint: "Triés par gravité, dans la réserve. Un bug n'est jamais classé avec les fonctionnalités.",
    bugsNowShort: (n: number) => `${n} S1`,
    bugsEmpty: "Aucun bug en triage.",
    category: {
      must: "Must",
      should: "Should",
      could: "Could",
      wont: "Pas cet horizon",
    } satisfies Record<Moscow, string>,
    wontHint: "Au-delà de la capacité de l'horizon, ou proposées en Won't : à revoir au prochain horizon.",
    cutLine: (points: string) => `Ligne du prochain sprint · ${points} points au-dessus`,
    nextSprintBadge: "Prochain sprint",
    /* The plan's second body, « Cartes » (design-2/priorisation-cards, C1 « Horizon »): columns along time. */
    view: { label: "Affichage du plan", table: "Tableau", cards: "Cartes" },
    cards: {
      label: "Le plan en cartes",
      next: "Prochain sprint",
      then: "Ensuite",
      thenSprints: (from: number, to: number) =>
        to === from ? `sprint ${from}` : to === from + 1 ? `sprints ${from} et ${to}` : `sprints ${from} à ${to}`,
      nextNote: "La ligne du plan : ce qui tient dans un sprint.",
      thenNote: "Le reste de l'horizon, dans l'ordre du plan : Must, puis Should, puis Could.",
      wontNote: "Au-delà de la capacité, ou proposées en Won't.",
      budget: (points: string) => `capacité ${points} points`,
      reserve: (share: string) => `Réserve bugs · ${share} par sprint`,
      s1Now: (n: number) => `${n} S1 à traiter maintenant`,
      seeBugs: "Voir les bugs",
      ghost: (key: string, position: number) => `${key} était ici · n° ${position}`,
      dropNote: (change: string) => `Déposer : proposer « ${change} »`,
      dropWont: "Pas cet horizon (plafond Won't)",
      dropCeiling: (category: string) => `Plafond du modèle : ${category}`,
      rankIsCode: "Le rang est calculé par le code : déposez la carte dans une autre colonne pour proposer un changement.",
      unchanged: "Ce dépôt ne changerait rien au plan : la carte revient à sa place.",
      fold: (column: string) => `Replier « ${column} »`,
      unfold: (column: string) => `Afficher « ${column} »`,
      nextColumn: "Colonne suivante",
      openCard: (key: string, title: string) => `${key} · ${title}`,
      bugNotes: {
        S1: "À traiter maintenant, quoi que tienne la réserve.",
        S2: "Dans la réserve, par comptes touchés.",
        S3: "Dans la réserve, après les S2.",
      } satisfies Record<Severity, string>,
      board: {
        roleDescription: "carte déplaçable",
        instructions:
          "Pour déplacer la carte, appuyez sur Espace. Les flèches gauche et droite la portent d'une colonne à l'autre ; Espace ou Entrée la dépose, Échap la remet à sa place. Sans la soulever, Entrée ouvre la demande.",
        pickedUp: (item: string, position: number, total: number, column: string) =>
          `${item} soulevée : n° ${position} sur ${total} dans ${column}.`,
        overPosition: (item: string, position: number, total: number, column: string) =>
          `${item} : n° ${position} sur ${total} dans ${column}.`,
        overColumn: (item: string, column: string) => `${item} au-dessus de ${column} : déposez pour proposer le changement.`,
        overRefused: (item: string, column: string, refusal: string) => `${item} au-dessus de ${column}, qui ne la prend pas. ${refusal}`,
        moved: (item: string, column: string) => `${item} déposée sur ${column} : la simulation s'ouvre, rien n'est enregistré.`,
        refused: (item: string, refusal: string) => `${item} revient à sa place. ${refusal}`,
        cancelled: (item: string, position: number, total: number, column: string) =>
          `${item} revient à sa place : n° ${position} sur ${total} dans ${column}.`,
      },
    },
    /* The PO's pin on the next sprint (ADR-092): through the change log, undoable in the request's history. */
    pin: {
      label: "Prochain sprint",
      marker: {
        in: "Épinglée au prochain sprint par vous",
        out: "Écartée du prochain sprint par vous",
      },
      state: {
        in: "Épinglée au prochain sprint : elle reste au-dessus de la ligne.",
        out: "Pas ce sprint : elle reste sous la ligne.",
      },
      none: "Le code place la ligne : les demandes qui tiennent dans le sprint, dans l'ordre du plan.",
      wont: "Épinglée au prochain sprint alors que la capacité la place en « Pas cet horizon ».",
      actions: {
        in: "Mettre dans le prochain sprint",
        out: "Pas ce sprint",
        none: "Retirer l'épingle",
      } satisfies Record<SprintChange, string>,
      titles: {
        in: (key: string) => `Mettre ${key} dans le prochain sprint`,
        out: (key: string) => `${key} : pas ce sprint`,
        none: (key: string) => `Retirer l'épingle de ${key}`,
      } satisfies Record<SprintChange, (key: string) => string>,
      hints: {
        in: "Elle passe au-dessus de la ligne en premier, quelle que soit sa catégorie ; le code remplit la place qui reste.",
        out: "Elle reste sous la ligne ; le code remplit le sprint avec les suivantes.",
        none: "Le code replace la ligne du prochain sprint sans ce choix.",
      } satisfies Record<SprintChange, string>,
      confirm: {
        in: "Épingler au prochain sprint",
        out: "Écarter de ce sprint",
        none: "Retirer l'épingle",
      } satisfies Record<SprintChange, string>,
      note: "Note (facultative : pourquoi ce choix)",
      undoHint: "Annulable dans l'historique de la demande.",
      overCapacity: (pinned: string, capacity: string) =>
        `${pinned} points épinglés pour ${capacity} de capacité : toutes les demandes épinglées restent dans le prochain sprint.`,
    },
    columns: {
      position: "N°",
      title: "Demande",
      riceRank: "Rang RICE",
      rice: "RICE",
      reach: "Reach",
      impact: "Impact",
      confidence: "Confiance",
      effort: "Effort",
      movement: "Depuis",
      backlog: "Backlog",
      stories: "Stories",
    },
    movement: {
      new: "nouvelle",
      same: "=",
      up: (n: number) => `↑${n}`,
      down: (n: number) => `↓${n}`,
      label: (move: string, run: string) => `${move} depuis ${run}`,
      upLabel: (n: number) => `monte de ${plural(n, "place", "places")}`,
      downLabel: (n: number) => `descend de ${plural(n, "place", "places")}`,
      newLabel: "nouvelle dans le plan",
      sameLabel: "même place",
    },
    accounts: (n: number) => plural(n, "compte", "comptes"),
    points: (points: string) => `${points} pts`,
    effortSource: {
      po: "PO",
      stories: "stories",
      rene: BRAND.name,
    } satisfies Record<EffortSource, string>,
    effortSourceHint: {
      po: "Valeur fixée par vous",
      stories: "Somme des points de ses stories validées",
      rene: `Taille estimée par ${BRAND.name}`,
    } satisfies Record<EffortSource, string>,
    confidenceLevels: { low: "faible", medium: "moyenne", high: "forte" } satisfies Record<ConfidenceLevel, string>,
    flags: {
      single_account_pressure: "Pression d'un seul compte",
      suspicious_evidence_excluded: "Retour suspect écarté",
      weak_signal: "Signal faible",
      no_evidence: "Sans preuve",
    } satisfies Record<PlanFlag, string>,
    relayed: "Relayé par l'équipe",
    proposal: `${BRAND.name} propose un changement : voyez la conversation`,
    staleJudgment: "Évaluée avant les derniers retours",
    whyLabel: (title: string) => `Pourquoi cette place : ${title}`,
    unscored: "Non classées",
    unscoredHint: "Les demandes que le plan ne peut pas encore placer, et pourquoi.",
    reasons: {
      no_scorable_evidence: "Aucun retour d'un compte client identifié : Reach ne peut rien compter",
      not_judged: `Pas encore évaluée par ${BRAND.name} : relancez la priorisation`,
      judging_failed: `L'évaluation de ${BRAND.name} a échoué deux fois au dernier passage`,
    } satisfies Record<NotRankedReason, string>,
    empty: "Aucune fonctionnalité dans le plan pour l'instant.",
    progress: {
      title: (id: number) => `Priorisation · ${formatKey("run", id)}`,
      steps: {
        collect: "Chargement des demandes",
        impact: "Évaluation de l'impact",
        moscow: "Proposition MoSCoW",
        ranking: "Calcul du plan",
        explain: "Explication des places",
        save: "Enregistrement des évaluations",
      } satisfies Record<PlanStep, string>,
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
        `${BRAND.name} évalue les demandes nouvelles ou modifiées, une à la fois. Vous pouvez quitter la page : la priorisation continue, et la page la retrouve à votre retour.`,
      done: "Terminé : le plan ci-dessous est celui de ce run.",
      report: (judged: number, reused: number, failed: number) =>
        `${plural(judged, "demande évaluée", "demandes évaluées")}, ${plural(reused, "évaluation reprise", "évaluations reprises")}${failed ? `, ${failed} en échec` : ""}.`,
      failed: "La priorisation a échoué : le plan ci-dessous est toujours celui d'avant.",
      stopped:
        "Le modèle ne répond plus : la priorisation s'est arrêtée avant la fin. Ce qui a été évalué est enregistré.",
      stoppedLimit: (line: string) => `${line} La priorisation s'est arrêtée avant la fin : ce qui a été évalué est enregistré.`,
      lost: "Le suivi en direct de ce run n'est plus disponible. Rechargez le plan dans quelques minutes.",
    },
    whatIf: {
      banner: "Simulation : rien n'est enregistré",
      fromChat: `Ouverte depuis la conversation avec ${BRAND.name}.`,
      tried: "Ce que vous essayez",
      trialHorizon: (n: number) => `Horizon d'essai : ${plural(n, "sprint", "sprints")}`,
      said: ({ before, after, beforeCategory, afterCategory, crossed }: MoveWords) => {
        const categories = beforeCategory !== afterCategory ? ` (${beforeCategory ?? "—"} → ${afterCategory ?? "—"})` : "";
        const place =
          before === null
            ? `entre dans le plan en n° ${after}`
            : after === null
              ? "sort du plan"
              : before !== after
                ? `passe de ${before} à ${after}${categories}`
                : `passe de ${beforeCategory} à ${afterCategory}`;
        const line =
          crossed === "into_next_sprint"
            ? " et entre dans le prochain sprint"
            : crossed === "out_of_next_sprint"
              ? " et sort du prochain sprint"
              : "";
        return place + line;
      },
      details: "Détail des déplacements",
      askRene: `Demander à ${BRAND.name}`,
      askReneHint: `Met cette simulation dans la conversation, à envoyer : pour en discuter, ou pour que ${BRAND.name} en fasse une proposition de priorités.`,
      askMessage: (tried: string[], effects: string[], cutLine: string) =>
        `Je simule sur le plan (rien n'est enregistré) : ${tried.join(" ; ")}. Résultat calculé : ${effects.length > 0 ? effects.join(" ; ") : "aucune demande ne change de place"}. ${cutLine} Qu'en penses-tu ? Si c'est une bonne idée, propose-moi ces priorités.`,
      simulate: "Simuler",
      simulateHint: "Essayez une autre valeur : le plan montre les déplacements, sans rien enregistrer.",
      impact: "Impact",
      effort: "Effort (points)",
      moscow: "Plafond MoSCoW",
      current: "valeur actuelle",
      remove: (key: string) => `Retirer ${key} de la simulation`,
      field: (label: string, before: string, after: string) => `${label} : ${before} → ${after}`,
      noMoves: "Ce changement ne déplace aucune demande.",
      cutLine: (before: number, after: number) =>
        before === after
          ? `La ligne du prochain sprint reste sous ${plural(after, "demande", "demandes")}.`
          : `La ligne du prochain sprint passe de ${before} à ${plural(after, "demande", "demandes")}.`,
      move: {
        up: "monte",
        down: "descend",
        in: "entre dans le plan",
        out: "sort du plan",
        category: "change de catégorie",
      } satisfies Record<MoveKind, string>,
      position: (n: number) => `n° ${n}`,
      crossed: {
        into_next_sprint: "entre dans le prochain sprint",
        out_of_next_sprint: "sort du prochain sprint",
      } satisfies Record<CutLineCrossing, string>,
      note: "Note (facultative : pourquoi ce choix)",
      apply: "Appliquer",
      applying: "Enregistrement…",
      horizonOnly: "L'horizon d'essai ne s'enregistre pas : il se règle dans la stratégie.",
      discard: "Abandonner",
      loading: "Calcul des déplacements…",
      tooMany: (max: number) => `Au plus ${max} demandes à la fois : retirez-en une pour en essayer une autre.`,
      refused: (key: string) => `${key} : cette correction ne s'applique plus, rechargez le plan.`,
      applied: (n: number) => `${plural(n, "correction appliquée", "corrections appliquées")}.`,
      applyTitle: (n: number) => `Appliquer ${plural(n, "correction", "corrections")}`,
      undoHint: "Annulable dans l'historique de la demande.",
      undo: "Annuler",
      undoing: "Annulation…",
      ghost: (position: number) => `irait en n° ${position}`,
      ghostOut: "sortirait du plan",
      onPage: "Simuler dans Priorisation",
      effortInvalid: "Un nombre de points entre 0 et 100.",
      effortHint: "Entrée pour essayer, Échap pour annuler.",
    },
    panel: {
      place: (position: number, of: number) => `n° ${position} sur ${of}`,
      riceRank: (n: number) => `rang RICE ${n}`,
      formula: "RICE = Reach × Impact × Confiance ÷ Effort",
      whyTitle: "Pourquoi ce rang ?",
      computed: "Le détail, calculé par le code",
      placement: "Ce qui fixe sa place",
      carries: "Ce qui la porte",
      holdsBack: "Ce qui la freine",
      wouldMove: "Ce qui la ferait monter",
      hypotheses: "hypothèses, pas des faits",
      rationale: `L'explication de ${BRAND.name}`,
      explain: "Expliquer",
      explainAgain: "Expliquer à nouveau",
      explaining: "Rédaction…",
      explainHint: `${BRAND.name} écrit l'explication de cette place (un appel au modèle).`,
      noRationale: `${BRAND.name} n'a pas encore expliqué cette place : les explications sont écrites pour les demandes de l'horizon, et à la demande pour les autres.`,
      stale: "Écrite pour un plan précédent ; depuis, ont changé :",
      staleFacts: {
        need_ids: "les besoins",
        account_ids: "les comptes",
        reach: "le Reach",
        confidence: "la confiance",
        rice: "le RICE",
        rice_rank: "le rang RICE",
        position: "la place dans le plan",
        category: "la catégorie",
        lens: "la lentille",
        horizon_points: "l'horizon",
      } satisfies Record<StaleFact, string>,
      factors: "Les facteurs",
      reach: (accounts: number) => plural(accounts, "compte distinct", "comptes distincts"),
      weighted: "pondéré par la lentille",
      theme: (label: string, accounts: number) => `Thème « ${label} » : ${plural(accounts, "compte", "comptes")} en tout`,
      siblings: "Ses autres demandes :",
      okr: (id: string) => `sert ${id}`,
      cited: "Retours cités",
      confidence: (accounts: number, channels: number) =>
        `${plural(accounts, "compte", "comptes")} sur ${plural(channels, "canal", "canaux")}`,
      checks: {
        volume_ok: "Assez de comptes",
        channels_ok: "Plusieurs canaux",
        agreement_ok: "Retours concordants",
        grounding_ok: "Besoin confirmé par la documentation",
      },
      pressureCap: "Plafonnée : la pression vient d'un seul compte",
      effortFrom: {
        po: "fixé par vous",
        stories: "somme de ses stories validées",
        rene: `taille estimée par ${BRAND.name}`,
      } satisfies Record<EffortSource, string>,
      tshirt: (size: string) => `taille ${size}`,
      ceiling: "Plafond MoSCoW",
      ceilingModel: (category: string) => `proposé par ${BRAND.name} : ${category}`,
      ceilingFailed: `${BRAND.name} n'a pas pu proposer de catégorie : le plafond est Must.`,
      ceilingCapped: "abaissé : signal faible (un seul compte ou peu de preuves)",
      ceilingPo: (category: string) => `votre plafond : ${category}`,
      placed: (category: string, reason: string) => `Placée en ${category} · ${reason}`,
      reasons: {
        within_budget: "dans la capacité",
        demoted_over_budget: "rétrogradée : sa catégorie est pleine",
        over_capacity: "au-delà de la capacité de l'horizon",
        proposed_wont: "proposée en Won't",
      } satisfies Record<MoscowReason, string>,
      override: "Votre correction",
      overrideNone: `Aucune correction : les valeurs sont celles de ${BRAND.name} et du code.`,
      fieldValue: (label: string, value: string) => `${label} : ${value}`,
      overrideNote: (note: string) => `Note : ${note}`,
      reset: `Revenir aux valeurs de ${BRAND.name}`,
      resetting: "Enregistrement…",
      staleJudgment: "Évaluée avant les derniers retours de cette demande : relancez la priorisation pour la réévaluer.",
      suspicious: (ids: string[]) =>
        `${ids.map((id) => formatKey("feedback", Number(id))).join(", ")} écarté : instructions adressées à l'IA ; le score est le même sans lui.`,
      relayed: (ids: string[]) =>
        `${plural(ids.length, "retour écrit", "retours écrits")} par l'équipe pour le compte : ${ids.map((id) => formatKey("feedback", Number(id))).join(", ")}`,
      open: "Voir dans Priorisation",
      notInPlan: "Pas dans le plan.",
      bugLane: (severity: string) =>
        `Bug ${severity}, dans la réserve : trié par gravité, jamais classé avec les fonctionnalités.`,
      stories: (n: number) => `${plural(n, "story validée", "stories validées")} :`,
    },
  },
  stories: {
    ...REVIEW_FR,
    progress: {
      draft: "Rédaction de la story",
      regenerate: "Nouvelle rédaction de la story",
      steps: ["Rédaction", "critique INVEST", "révision si besoin", "estimation"],
      elapsed: (duration: string) => `${duration} écoulées`,
      note: "Environ une minute sur le modèle local, jusqu'à deux si la critique demande des révisions. Les étapes s'enchaînent côté serveur ; la story s'ouvre ici dès qu'elle est prête.",
    },
    statusShort: {
      draft: "Brouillon",
      approved: "Validée",
      pushed: "Envoyée",
      set_aside: "De côté",
    } satisfies Record<StoryStatus, string>,
    request: "Demande",
    heading: "Story",
    statuses: {
      draft: "Brouillon : attend votre décision",
      approved: "Validée",
      pushed: "Envoyée dans Plane",
      set_aside: "De côté",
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
    criterion: (n: number) => `Critère ${n}`,
    addCriterion: "Ajouter un critère",
    add: "Ajouter",
    remove: "Retirer",
    actions: {
      approve: "Valider et envoyer dans Plane",
      regenerate: "Régénérer",
      set_aside: "Laisser de côté",
      take_back: "Reprendre",
    } satisfies Record<StoryAction, string>,
    working: { approve: "Envoi dans Plane…", take_back: "Reprise…" },
    exportKey: "Copie exportée :",
    setAside: "Mise de côté : elle reste dans Stories, « De côté ». Rien n'est parti dans Plane.",
    /** Each part edited in place (ADR-127 rule 5): its pencil, the field's keys, « + » and « Retirer », the points. */
    edit: {
      pencilLabel: (field: string, key: string) => `Modifier « ${field} » de ${key}`,
      label: (field: string, key: string) => `${field} de ${key}`,
      removeLabel: (item: string, key: string) => `Retirer « ${item} » de ${key}`,
      addItemLabel: (field: string) => `Ajouter à « ${field} »`,
      keys: "Entrée enregistre · Échap annule",
      openNote: "Enregistrez ou annulez le champ ouvert.",
      points: "Points",
      pointsLabel: "Vos points pour cette story",
      pointsByRene: (n: number) => `${BRAND.name} : ${n}`,
      pointsRedo: "estimation à refaire ?",
      pointsNone: "pas d'estimation",
      pointsKeys: "Une valeur enregistre · Échap annule",
    },
    fieldEdited: "modifié",
    state: {
      waiting: "À valider",
      push_failed: "Validée, envoi à reprendre",
      draft: "Brouillon",
      approved: "Validée",
      pushed: "Envoyée",
      set_aside: "De côté",
      deleted: "Supprimée",
    } satisfies Record<StoryState, string>,
    /** A deleted story whose request was deleted after it (rev 2, ADR-114). */
    noRequest: "Sans demande",
    basis: {
      parent: "Story parente",
    },
    plane: {
      name: "Titre",
      labels: "Étiquettes",
      priority: "Priorité",
      parent: "Parent",
      externalId: "Identifiant externe",
      description: "Description",
      parentHint: (ref: string) => `Rédigée comme sous-élément de ${ref}, déjà au backlog.`,
      priorities: {
        urgent: "Urgente",
        high: "Haute",
        medium: "Moyenne",
        low: "Basse",
        none: "Aucune",
      } as Record<string, string>,
    },
    push: {
      failed: "Validée, mais l'envoi dans Plane a échoué. Rien n'a été créé en double : réessayez quand Plane répond.",
      retry: "Réessayer l'envoi",
      retrying: "Envoi…",
      conflict: "Cet envoi ne peut pas être repris : la story a déjà été envoyée, ou n'est pas validée.",
    },
    batch: {
      title: "Rédiger les premières du plan",
      hint: (n: number) =>
        `Les ${plural(n, "première fonctionnalité", "premières fonctionnalités")} du plan, dans l'horizon. ${BRAND.name} saute les bugs, les demandes qui ont déjà une story et celles déjà au backlog. Chaque story attend ensuite votre validation, une à une.`,
      count: "Nombre de demandes",
      includeSetAside: "Reprendre aussi les demandes dont vous avez laissé la story de côté",
      start: (n: number) => `Rédiger les ${n} premières`,
      starting: "Lancement…",
      conflict: "Un lot, une priorisation ou une analyse est déjà en cours : attendez qu'il se termine.",
      running: (done: number, total: number) => `Rédaction en cours : ${done} sur ${total}`,
      status: {
        running: "en cours",
        done: "terminé",
        failed: "en échec",
        stopped: "arrêté",
      } satisfies Record<BatchStatus, string>,
      summary: (drafted: number, skipped: number, failed: number) =>
        `${plural(drafted, "rédigée", "rédigées")} · ${plural(skipped, "sautée", "sautées")} · ${failed} en échec`,
      outcome: { drafted: "Rédigée", skipped: "Sautée", failed: "Échec" } satisfies Record<BatchItemOutcome, string>,
      skip: {
        bug: "bug : triage par gravité",
        has_story: "déjà une story",
        in_backlog: "déjà dans le backlog",
        set_aside: "story laissée de côté",
        in_flight: "rédaction déjà en cours",
      } satisfies Record<SkipReason, string>,
      inBacklog: (ref: string) => `déjà dans le backlog : ${ref}`,
      position: (n: number) => `n° ${n}`,
      outside: "hors plan",
      empty: "Aucune demande traitée pour l'instant.",
      lost: "Le suivi de ce lot ne répond plus : rechargez la page dans un moment.",
    },
    checks: {
      invest: {
        title: "INVEST",
        letters: {
          independent: "I",
          negotiable: "N",
          valuable: "V",
          estimable: "E",
          small: "S",
          testable: "T",
        } satisfies Record<InvestKey, string>,
        names: {
          independent: "Indépendante",
          negotiable: "Négociable",
          valuable: "Porteuse de valeur",
          estimable: "Estimable",
          small: "Assez petite",
          testable: "Testable",
        } satisfies Record<InvestKey, string>,
        levels: { ok: "OK", fragile: "Fragile", ko: "KO" } satisfies Record<InvestLevel, string>,
        passed: (revisions: number) =>
          revisions === 0 ? "Validée sans révision" : `Validée après ${plural(revisions, "révision", "révisions")}`,
        notPassed: (revisions: number) =>
          revisions === 0
            ? "Pas validée : au moins un critère reste KO."
            : `Pas validée après ${plural(revisions, "révision", "révisions")} : au moins un critère reste KO.`,
        fix: "Piste :",
        stale: "Critiquée avant vos modifications : le verdict porte sur le texte rédigé par l'agent.",
        reviseFailed: "La dernière révision de l'agent a échoué : le verdict porte sur le texte affiché.",
        failed: "La critique INVEST a échoué : la story vous arrive sans verdict.",
        none: "Pas de critique INVEST pour cette story (rédigée avant ce contrôle).",
      },
      estimate: {
        unit: (points: number) => (points > 1 ? "points" : "point"),
        relative: "relative aux stories de référence",
        comparisons: "Comparée aux stories de référence",
        relations: {
          plus_petite: "plus petite que",
          comparable: "comparable à",
          plus_grosse: "plus grosse que",
        } satisfies Record<Relation, string>,
        drivers: "Ce qui fait le coût",
        areas: {
          interface: "Interface",
          serveur: "Serveur",
          donnees: "Données",
          integration: "Intégration",
          inconnues: "Inconnues",
        } satisfies Record<CostArea, string>,
        split: (threshold: number) => `Plus de ${threshold} points : découpage suggéré`,
        splitEmpty: "Aucun découpage proposé.",
        stale: "Estimée avant vos modifications.",
        failed: "L'estimation a échoué : la story vous arrive sans points.",
        none: "Pas d'estimation pour cette story (rédigée avant ce contrôle).",
      },
    },
    errors: {
      notFound: "Aucune story avec ce numéro.",
      conflict: "Cette story n'attend plus cette décision : elle a déjà été validée, laissée de côté ou envoyée.",
      invalid: "La story modifiée a été refusée : vérifiez qu'aucun champ n'est vide ou trop court.",
    },
  },
  settings: {
    model: {
      title: "Modèle de la conversation",
      hint: `Le modèle qui vous répond dans la conversation avec ${BRAND.name}, sur ce navigateur.`,
      label: "Modèle de la conversation",
      options: {
        default: {
          name: (provider: string) => `Par défaut · ${provider}`,
          text: "Le modèle choisi dans la console pour la conversation.",
        },
        /** `host`: where it runs, the API's label (« Mac mini », `LOCAL_LLM_LABEL`), else `ai.hosts.local`. */
        local: { name: (host: string) => `${host} · auto-hébergé`, text: "Sur notre serveur : aucune donnée ne sort." },
        mistral: {
          name: "Mistral (cloud)",
          text: "API Mistral : les données personnelles sont masquées avant l'envoi, puis rétablies.",
        },
      },
      noKey: "Indisponible : aucune clé d'API n'est configurée sur le serveur.",
      status: {
        ok: "Répond",
        unreachable: "Injoignable",
        misconfigured: "Mal configuré",
        model_missing: "Modèle absent",
      },
      lockedStatus: "Verrouillé",
    },
  },
  badge: {
    providers: { local: "Local", mistral: "Mistral" },
    problems: { unreachable: "injoignable", misconfigured: "mal configuré", model_missing: "modèle absent" },
  },

  health: {
    overall: {
      ok: { label: "Tout fonctionne", description: "Tous les services répondent normalement." },
      degraded: {
        label: "Fonctionnement dégradé",
        description: "Un service répond mal ou un service optionnel est arrêté ; l'essentiel reste utilisable.",
      },
      down: {
        label: "Service indisponible",
        description: `Un service indispensable ne répond pas : ${BRAND.name} ne peut pas fonctionner normalement.`,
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
      llm_local: "Modèle auto-hébergé",
      llm_mistral: "Modèle cloud (Mistral)",
    },
    lastCheck: "Dernière vérification :",
    refresh: "Vérifier maintenant",
    unreachable: `Impossible de joindre l'API de ${BRAND.name}`,
    unreachableHint: "Les vérifications s'afficheront dès qu'elle répondra.",
    technicalDetail: "Détail technique :",
    stale: "La dernière vérification a échoué ; les résultats ci-dessous sont ceux de la vérification précédente.",
    noDetails: "Détails indisponibles : l'API ne fournit pas encore le détail des vérifications service par service.",
  },
  ai: {
    label: BRAND.name,
    written: `Écrit par ${BRAND.name}`,
    details: (model: string | null) => `Écrit par ${BRAND.name}${model ? ` (${model})` : ""} : voir le détail`,
    title: "Écrit par le modèle",
    provider: "Fournisseur",
    model: "Modèle",
    run: "Exécution",
    prompts: "Prompts",
    date: "Date",
    unknown: "Le modèle qui l'a écrit n'est pas enregistré pour cet élément.",
    runUnknown: "Exécution exacte non identifiable : l'horloge de démo est figée.",
    rule: "Le modèle lit et rédige. Les nombres, les rangs, les scores et les dates sont calculés par le code.",
    computed: "calculé",
    computedTitle: "Calculé par le code à partir des données, sans modèle.",
    po: "fixé par la PO",
    /* The PO's mark (kit `PersonMark`, `PersonChip`): words the PO wrote, never the assistant's. */
    you: "Vous",
    renamedByYou: "Renommé par vous",
    changedByYou: "Modifié par vous",
    rewordedByYou: "Reformulé par vous",
    providers: { local: "Serveur auto-hébergé", mistral: "Mistral (cloud)" } as Record<string, string>,
    /** Where a model runs, in a model menu: « Mac mini », « Mistral · small ». The API's label wins (`hostName`). */
    hosts: { local: "Mac mini", mistral: "Mistral" },
    /** Short readable names of model families (TC.14), by `modelFamily`; an unknown family shows as is. */
    modelNames: { "mistral-medium": "medium", "mistral-small": "small", "mistral-large": "large" } as Record<
      string,
      string
    >,
  },
  chat: {
    title: BRAND.name,
    launcher: `Demander à ${BRAND.name}`,
    open: `Ouvrir la conversation avec ${BRAND.name}`,
    launcherStreaming: "Réponse en cours…",
    launcherUnread: "Nouvelle réponse",
    shortcut: (keys: string) => `Ouvrir ou réduire : ${keys}`,
    newConversation: "Nouvelle conversation",
    newConversationBusy: "Arrêtez la réponse en cours avant d'ouvrir une nouvelle conversation.",
    /** The name, then the conversation's title, in the header: the whole title in its tooltip. */
    titled: (title: string) => `${BRAND.name} · ${title}`,
    copyThreadId: "Copier l'identifiant de la conversation",
    threadIdCopied: "Identifiant copié",
    /** A run's end pushed into the open conversation (ADR-064): a chip written by code; the PO's click asks the assistant. */
    notices: {
      region: "Traitements terminés",
      done: {
        ingest: { finished: "Retours ingérés", failed: "Ingestion en échec", interrupted: "Ingestion interrompue" },
        analyze: { finished: "Analyse terminée", failed: "Analyse en échec", interrupted: "Analyse interrompue" },
        prioritize: {
          finished: "Classement mis à jour",
          failed: "Priorisation en échec",
          interrupted: "Priorisation interrompue",
        },
      } satisfies Record<NoticeGraph, Record<NoticeOutcome, string>>,
      view: "voir",
      ask: (question: string) => `Demander à ${BRAND.name} : « ${question} »`,
      busy: "Attendez la fin de la réponse en cours.",
      dismiss: "Masquer cet avis",
      /** The ready-made question the chip sends (in French: the assistant's language). */
      question: (graph: NoticeGraph, outcome: NoticeOutcome, ref: string) => {
        const what = { ingest: "L'ingestion", analyze: "L'analyse", prioritize: "La priorisation" }[graph];
        if (outcome === "finished") return `${what} ${ref} est terminée : quoi de neuf ?`;
        if (outcome === "failed") return `${what} ${ref} a échoué : que s'est-il passé ?`;
        return `${what} ${ref} a été interrompue : que s'est-il passé ?`;
      },
    },
    heard: HEARD_FR,
    /** Rev 2 layer 4b: the backlog's guided cleanup (`cleanup-fr.ts`), and the « C'est fait » lines of a change (`organise-fr.ts`). */
    cleanup: CLEANUP_FR,
    organise: ORGANISE_FR,
    history: {
      open: "Conversations précédentes",
      title: "Conversations",
      close: "Fermer les conversations",
      search: "Rechercher une conversation",
      groups: { today: "Aujourd'hui", yesterday: "Hier", week: "Cette semaine", older: "Plus ancien" },
      exchanges: (n: number) => (n === 1 ? "1 échange" : `${n} échanges`),
      console: "console",
      consoleTitle: "Commencée dans la console de développement",
      current: "Conversation ouverte",
      rename: "Renommer",
      renameOf: (title: string) => `Renommer « ${title} »`,
      removeOf: (title: string) => `Supprimer « ${title} »`,
      renameField: "Titre de la conversation",
      renameHint: "Entrée pour enregistrer, Échap pour annuler",
      remove: "Supprimer",
      confirm: "Supprimer cette conversation ? Son texte est effacé partout.",
      confirmYes: "Supprimer",
      cancel: "Annuler",
      removeBusy: "Arrêtez la réponse en cours avant de supprimer cette conversation.",
      empty: "Aucune conversation pour l'instant.",
      noMatch: (q: string) => `Aucune conversation ne contient « ${q} ».`,
      loading: "Chargement des conversations…",
      failed: "Les conversations ne peuvent pas être chargées.",
      actionFailed: "L'action a échoué :",
      keys: "Flèches pour parcourir, Entrée pour ouvrir, Échap pour fermer",
    },
    intro:
      "Posez vos questions sur les retours clients, le classement, les bugs ou une story. Chaque chiffre vient des données, chaque source s'ouvre d'un clic.",
    log: `Conversation avec ${BRAND.name}`,
    placeholder: `Posez une question à ${BRAND.name}…`,
    send: "Envoyer",
    /** Send waits while a card waits on the PO's decision: its reason, beside the button and in its tooltip. */
    sendWaits: "Répondez d'abord à la carte",
    /**
     * The provider's rate limit or quota (rev 3), docked on top of the composer (chat/limit-notice.tsx): calm, what
     * happened, until when, what the PO can do. `model`: the model's short name and where it runs.
     */
    limit: {
      region: "Limite du fournisseur",
      title: (model: string) => `Limite atteinte sur ${model}`,
      busyTitle: (model: string) => `${model} très sollicité`,
      minute: (time: string) => `Réessayez dans ${time}`,
      ready: "C'est de nouveau possible.",
      day: (when: string) => `Quota du jour épuisé, de nouveau disponible ${when}`,
      unknown: "Réessayez dans un moment",
      busy: "Le service est très sollicité en ce moment, ce n'est pas votre quota. Réessayez dans un instant ou changez de modèle.",
      switchModel: "Changer de modèle",
      retry: "Réessayer",
      close: "Fermer",
      sendWaits: "Changez de modèle pour envoyer",
    },
    stop: "Arrêter la réponse",
    hint: "@ un objet · / une compétence · Entrée pour envoyer · Maj+Entrée pour aller à la ligne · Échap pour arrêter ou réduire",
    /** The same keys where the conversation cannot be reduced (the console's fixed panel). */
    hintFixed: "@ un objet · / une compétence · Entrée pour envoyer · Maj+Entrée pour aller à la ligne · Échap pour arrêter",
    /**
     * The subject bar above the composer (ADR-061, amended 2026-12-07): the one object the conversation is about,
     * chosen by the PO only, and the object open on screen as a hint they may make the subject or stop sending.
     */
    subject: {
      label: "Sujet",
      hint: `L'objet dont vous parlez à ${BRAND.name}. Il change quand vous ouvrez un objet, quand vous écrivez une clé (ou la citez avec @), quand vous choisissez l'objet à l'écran, ou quand vous le retirez : ${BRAND.name} ne le change jamais seul.`,
      clear: (label: string) => `Ne plus parler de « ${label} »`,
      screen: "À l'écran",
      choose: (label: string) => `Parler de « ${label} », ouvert à l'écran`,
      dismiss: (label: string) => `Ne plus envoyer « ${label} » avec vos messages, jusqu'au prochain objet ouvert`,
      failed: "Le sujet n'a pas pu être changé.",
      types: {
        feedback: "Retour",
        request: "Demande",
        theme: "Thème",
        story: "Story",
        backlog: "Backlog",
        account: "Compte",
        run: "Traitement",
        wiki: "Wiki",
        doc: "Doc",
        module: "Module",
      } satisfies Record<FocusType, string>,
    },
    /** Under a message of the PO: the object that was open on screen when they sent it. */
    sentFrom: "depuis",
    /** The `@` picker in the composer: an object named by its key, found by code as the PO types. */
    mention: {
      label: "Objets à citer",
      searching: "Recherche…",
      none: "Aucun objet ne correspond.",
      failed: "La recherche ne répond pas.",
      keys: "↑ ↓ pour choisir · Entrée ou Tab pour citer · Échap pour fermer",
      kinds: { feature: "Fonctionnalité", bug: "Bug" } satisfies Record<RequestKind, string>,
      feedback: (n: number) => plural(n, "retour", "retours"),
      requests: (n: number) => plural(n, "demande", "demandes"),
    },
    /**
     * The skills (ADR-091): a method the assistant follows with a narrower set of tools, started by the PO only, with a
     * command at the start of her message (`/organiser REQ-12`) or the skill chip (`skillChip`). These are the `/` menu's words.
     */
    skill: {
      menuLabel: "Compétences",
      keys: "↑ ↓ pour choisir · Entrée ou Tab pour insérer · Échap pour fermer",
      none: "Aucune compétence ne correspond.",
      failed: "La liste des compétences ne répond pas.",
    },
    /** The skill chip under the composer (rev 2 layer 5, plan L6.1): its states, menu and calm line. */
    skillChip: SKILL_CHIP_FR,
    /** The assistant's story lines (`lib/story-lines.ts`, rev 2 layer 4b): a card's line, a draft at work, his cards. */
    storyLines: STORY_LINES_FR,
    /**
     * The chat's cards (owner's picks, 2026-12-11): the « Autres choix » menu and what each choice does, the « Modifier »
     * form's helper line and keys. The answers' own labels stay in `changes.proposal`.
     */
    cards: {
      more: "Autres choix",
      hints: {
        later: "Mettre le besoin de côté : il reviendra avec les besoins en attente.",
        excluded: "Classer le besoin sans suite : il ne vous sera plus proposé.",
        reread: `${BRAND.name} relit le retour et refait sa proposition ; rien ne change d'ici là.`,
      },
      bounds: (min: number, max: number) => `${min} à ${max} caractères.`,
      count: (n: number, max: number) => `${n} / ${max}`,
      keysHint: "Entrée pour valider · Échap pour annuler",
    },
    /**
     * « Analyser les retours » in the chat (TC.37, rev 2 layer 4a): every line code says of a guided step, drawn from
     * its data (no model: neutral ink, no chip), verbatim from the conversation map §3.10 (`guided-fr.ts`).
     */
    guided: GUIDED_FR,
    /**
     * What a priority change does to the plan, computed by code (`ranking.preview`): beside a priority proposal, or
     * alone after « Simuler le classement » (nothing changed). Positions are code's numbers: neutral ink.
     */
    moves: {
      label: "Effet sur le classement",
      // Rev 2 layer 4b: the conversation map's words (§2.2 B), the Priorisation page's own.
      simulation: "Simulation, rien n'est enregistré :",
      showOnPlan: "Voir sur le plan",
      showOnPlanHint: "Ouvre cette simulation dans Priorisation : rien n'est enregistré.",
      proposed: "Si vous appliquez la proposition :",
      none: "Ce changement ne déplace aucune demande.",
      cutLine: (before: number, after: number) =>
        before === after
          ? `La ligne du prochain sprint reste sous ${plural(after, "demande", "demandes")}.`
          : `La ligne du prochain sprint passe de ${before} à ${plural(after, "demande", "demandes")}.`,
      horizon: (sprints: number, points: string) => `Sur ${sprints} sprints (${points} points) :`,
      position: (n: number | null) => (n === null ? "hors classement" : `n° ${n}`),
      positions: (before: string, after: string) => `${before} → ${after}`,
      crossed: {
        into_next_sprint: "entre dans le prochain sprint",
        out_of_next_sprint: "sort du prochain sprint",
      },
      categories: { must: "Must", should: "Should", could: "Could", wont: "Pas cet horizon" } as Record<string, string>,
    },
    unread: "Nouvelle réponse",
    streaming: "Réponse en cours",
    minimise: "Réduire",
    expand: "Agrandir",
    restore: "Taille normale",
    dock: "Ancrer à gauche",
    float: "Fenêtre flottante",
    move: "Déplacer la fenêtre (flèches du clavier)",
    resize: "Redimensionner la fenêtre (flèches du clavier)",
    pillMove: "Flèches du clavier pour déplacer la pastille",
    dockResize: "Largeur du panneau (flèches du clavier)",
    sending: "Envoi…",
    phases: {
      queued: "En attente du modèle : il termine une autre demande…",
      thinking: "Réflexion…",
      tool: "Consultation des données…",
      answering: "Rédaction de la réponse…",
      checking: "Vérification des chiffres…",
    } satisfies Record<Phase, string>,
    /**
     * The assistant writing (the status row while the model thinks or writes the answer): `announce` first, then one
     * phrase every 2.5 s. About writing only: a known step (a tool, the figures checked, a story's step, the queue)
     * keeps its real label. Screen readers hear `announce` once, never the phrases.
     */
    writing: {
      announce: `${BRAND.name} écrit…`,
      phrases: [
        "Je mets mes idées en ordre…",
        "Je choisis les mots justes…",
        "Je rédige au propre…",
        "Je relis ma phrase…",
        "Je resserre le propos…",
        "J'aligne les arguments…",
        "Je pèse chaque mot…",
        "Je vais à l'essentiel…",
        "Je clarifie la réponse…",
        "Je structure la réponse…",
        "Je trouve la bonne formule…",
        "J'écarte le superflu…",
        "Je soigne les détails…",
        "Je polis la réponse…",
        "Encore un instant…",
      ] as readonly string[],
    },
    /** The empty conversation's entrance: the name, then this line in violet. */
    heroLine: BRAND.line.fr,
    drafting: "Rédaction de la story…",
    draftSteps: {
      load_request: "lecture de la demande",
      draft: "premier jet",
      invest_critic: "relecture INVEST",
      revise: "correction",
      estimate: "estimation",
    } as Record<string, string>,
    /**
     * A tool call's label (TU.13, lib/chat-view.ts `toolLabel`): never the tool's own name. The general tools are
     * named by their arguments: a search by its corpus, a list or a count by its type; any other tool by `names`,
     * and a tool this list does not know by `other`.
     */
    tools: {
      names: {
        // Every tool the API can call (`lib/assistant-tools.json`, checked by `i18n/tool-labels.test.ts`): the read tools,
        // the proposals (base and skill-only), the drafts, and the code's own chip for a typed decision.
        get_items: "Lecture de fiches",
        list_items: "Liste",
        count_items: "Comptage",
        search: "Recherche",
        get_activity: `Activité de ${BRAND.name}`,
        get_method: "Lecture de la méthode",
        simulate_ranking: "Simulation du classement",
        draft_story: "Brouillon de story",
        draft_bug_sheet: "Fiche du bug",
        propose_rename: "Proposition de renommage",
        propose_priority: "Proposition de priorité",
        propose_place: "Proposition de rattachement",
        propose_create: "Proposition de nouvelle demande",
        propose_feedback_change: "Proposition sur un retour",
        propose_merge: "Proposition de fusion",
        propose_move: "Proposition de déplacement",
        propose_delete: "Proposition « Pas une demande »",
        propose_theme: "Proposition de nouveau thème",
        propose_need_change: "Proposition de correction de besoin",
        propose_bug_change: "Proposition sur un bug",
        propose_story_edit: "Proposition de modification de story",
        propose_story_set_aside: "Proposition : story laissée de côté",
        propose_story_delete: "Proposition de suppression de story",
        decide_proposal: "Décision sur la proposition",
      } as Record<string, string>,
      /** `search`, by its `scope`. */
      search: {
        feedback: "Recherche dans les retours",
        request: "Recherche dans les demandes",
        theme: "Recherche dans les thèmes",
        backlog: "Recherche dans le backlog",
        wiki: "Recherche dans le wiki Cadenza",
        docs: `Recherche dans la documentation de ${BRAND.name}`,
      } as Record<string, string>,
      /** `list_items`, by its `type`; the plan and the bug lane by their own names. */
      list: {
        ranking: "Classement",
        bugs: "Triage des bugs",
        feedback: "Liste des retours",
        need: "Besoins d'une demande",
        request: "Liste des demandes",
        theme: "Liste des thèmes",
        story: "Liste des stories",
        backlog: "Liste du backlog",
        account: "Liste des comptes clients",
        module: "Modules du produit",
      } as Record<string, string>,
      /** `count_items`, by its `type`. */
      count: {
        feedback: "Comptage des retours",
        need: "Comptage des besoins",
        request: "Comptage des demandes",
        theme: "Comptage des thèmes",
        story: "Comptage des stories",
        backlog: "Comptage du backlog",
        account: "Comptage des comptes clients",
        module: "Comptage des modules",
      } as Record<string, string>,
      other: "Lecture des données",
    },
    /** The turn's tool calls, one row (« … a utilisé 3 outils »): an animated hammer while they run. */
    toolGroup: {
      working: (n: number) => `${BRAND.name} consulte les données… · ${plural(n, "outil", "outils")}`,
      done: (n: number) => `${BRAND.name} a utilisé ${plural(n, "outil", "outils")}`,
      refused: (n: number) => plural(n, "refusé", "refusés"),
    },
    toolRunning: "en cours…",
    toolResults: (n: number) => plural(n, "résultat", "résultats"),
    toolRefused: "refusé",
    toolArgs: "Paramètres",
    toolNothing: "Aucun élément.",
    /**
     * The filters a count or a list ran with (lane E3b, ADR-076), shown in the tool row even folded: a period
     * carried over from the question before is seen. Names by the API's canonical filter names.
     */
    toolFilters: {
      label: "Filtres",
      none: "aucun filtre",
      days: (n: number) => plural(n, "dernier jour", "derniers jours"),
      subject: (word: string) => `mot « ${word} »`,
      /** `by_rene` (lane E5): the backlog items the assistant pushed, or the others. */
      byRene: `poussés par ${BRAND.name}`,
      notByRene: `pas poussés par ${BRAND.name}`,
      pair: (name: string, value: string) => `${name} : ${value}`,
      names: {
        channel: "canal",
        kind: "type",
        segment: "segment",
        theme: "thème",
        account: "compte",
        status: "état",
        request: "demande",
        resolution: "verdict de la doc",
        group_by: "réparti par",
      } as Record<string, string>,
    },
    /** The chip of a read the code made before the model, for an object the PO named (ADR-054). */
    foundByRene: `trouvé par ${BRAND.name}`,
    foundByReneHint: `Tu as nommé cet objet : ${BRAND.name} l'a lu avant de réfléchir, le modèle part de cette fiche.`,
    sources: (n: number) => `Sources (${n})`,
    /** Before the chips of a question code asked (a number that names several objects): the objects it may be. */
    candidates: "Objets possibles",
    requestTag: "Demande",
    refTitles: {
      feedback: (id: number) => `Ouvrir le retour ${formatKey("feedback", id)}`,
      request: (id: number) => `Ouvrir la demande ${formatKey("request", id)} : ce que le classement range`,
      theme: (id: number) => `Ouvrir le thème ${formatKey("theme", id)}`,
      story: (id: number) => `Ouvrir la story ${formatKey("story", id)}`,
      backlog: (id: number) => `Ouvrir ${formatKey("backlog", id)} dans Plane`,
      account: (id: number) => `Compte client ${formatKey("account", id)} (pas encore de page à lui)`,
      run: (id: number) => `Ouvrir le traitement ${formatKey("run", id)} dans la console (nouvel onglet)`,
      wiki: (id: number) => `Ouvrir la section wiki:${id} du wiki Cadenza (nouvel onglet)`,
      doc: (id: number) => `Ouvrir la section doc:${id} de la documentation (nouvel onglet)`,
    } satisfies Record<RefType, (id: number) => string>,
    /** The tag before a wiki or docs section's heading on its chip. */
    sectionTag: { wiki: "Wiki", doc: "Doc" } satisfies Record<SectionType, string>,
    themeSheet: (id: number) => `Retours du thème ${formatKey("theme", id)}`,
    /** The model chip's menu, the skill menu's sibling (`lib/model-menu.ts`). */
    modelMenu: MODEL_MENU_FR,
    /** The quiet line under the composer: the model that answers (a menu to switch it), the last answer's tokens. */
    bar: {
      tokens: (n: string) => `${n} jetons`,
      tokensLabel: (n: string) => `${n} jetons pour la dernière réponse : voir le détail`,
      last: "Dernière réponse",
      inOut: (input: string, output: string) => `${input} en entrée · ${output} en sortie`,
      calls: (n: number) => plural(n, "appel au modèle", "appels au modèle"),
      total: "Conversation",
      totalValue: (total: string, answers: number) => `${total} jetons sur ${plural(answers, "réponse", "réponses")}`,
      context: (used: string, size: string, percent: string) => `Fenêtre du modèle : ${used} sur ${size} jetons (${percent})`,
      reported: "Comptés par le fournisseur du modèle, jamais estimés.",
    },
    copy: "Copier la réponse",
    copied: "Copié",
    fallback: `${BRAND.name} n'a pas pu vérifier sa réponse : ses chiffres ou ses références ne venaient pas des données. Voici ce que les outils ont rendu.`,
    fallbackQuestion: `${BRAND.name} n'a pas pu vérifier sa réponse : il vous demande plutôt ce que vous cherchez.`,
    fallbackTools: (n: number) => (n === 1 ? "Ce que l'outil a rendu" : `Ce que les ${n} outils ont rendu`),
    droppedLinks: (n: number) => (n === 1 ? "1 lien retiré (objet non lu)" : `${n} liens retirés (objets non lus)`),
    /** The answer as it streams: a draft code refused is corrected (its figures, its references). */
    draft: {
      retried: `La première version n'a pas passé la vérification : ${BRAND.name} la corrige.`,
    },
    stopped: "Réponse interrompue.",
    retry: "Réessayer",
    failed: "La réponse a échoué.",
    technicalDetail: "Détail technique",
    starters: {
      title: "Pour commencer",
      pages: {
        accueil: [
          "Quels sujets ressortent le plus des retours ?",
          "Quelles demandes sont en tête du classement ?",
          "Y a-t-il des bugs critiques ?",
        ],
        insights: [
          "Quels thèmes sont en forte hausse ?",
          "Que disent les grands comptes ?",
          "Quels retours ont été signalés comme suspects ?",
        ],
        priorisation: [
          "Pourquoi la première demande est-elle en tête ?",
          "Quelles sont les cinq premières demandes en RICE ?",
          "Quels bugs sont classés à part ?",
        ],
        stories: [
          "Rédige une story pour la demande en tête du classement",
          "Quels retours justifient la demande en tête ?",
        ],
        flux: ["Quels sujets ressortent le plus des retours ?", "Y a-t-il des bugs critiques ?"],
        reglages: ["Quels sujets ressortent le plus des retours ?", "Quelles demandes sont en tête du classement ?"],
        etat: ["Quels sujets ressortent le plus des retours ?", "Y a-t-il des bugs critiques ?"],
      } satisfies Record<Page, string[]>,
      selection: {
        feedback: (id: number) => [`Quels autres retours disent la même chose que ${formatKey("feedback", id)} ?`],
        request: (id: number) => [
          `Pourquoi la demande ${formatKey("request", id)} est-elle à ce rang ?`,
          `Rédige une story pour la demande ${formatKey("request", id)}`,
        ],
        theme: (id: number) => [
          `Résume le thème ${formatKey("theme", id)} et ses citations`,
          `Quels comptes parlent du thème ${formatKey("theme", id)} ?`,
        ],
        story: (id: number) => [`Où en est la story ${formatKey("story", id)} ?`],
      } satisfies Record<RecordType, (id: number) => string[]>,
    },
    story: {
      waiting:
        "Brouillon en attente de votre décision. Relisez-le en entier : la story ne part dans Plane qu'à la validation.",
      openEditorLabel: (key: string) => `Ouvrir ${key} dans le panneau latéral`,
      approve: "Valider tel quel",
      /** Footer A (board 7): « Modifier » opens the side panel on the title's pencil, never edits in the card. */
      edit: "Modifier",
      regenerate: "Régénérer",
      more: "···",
      moreLabel: (key: string) => `Autres choix pour ${key}`,
      setAside: "Laisser de côté",
      /** The « ··· » menu: what each choice does, one line. */
      setAsideHint: "Elle reste dans Stories, « De côté » : reprenez-la quand vous voulez.",
      delete: "Supprimer",
      deleteHint: "Annulable depuis le fil ou Stories.",
      takeBack: "Reprendre",
      undo: "Annuler",
      approving: "Envoi dans Plane…",
      settingAside: "Mise de côté…",
      deleting: "Suppression…",
      takingBack: "Reprise…",
      undoing: "Annulation…",
      /** « Régénérer »: the card's chip and line while the story is written again. */
      rewriting: `${BRAND.name} la réécrit`,
      rewritingLine: (key: string) => `Je réécris ${key}…`,
      deleted: "Supprimée",
      loading: "Chargement de la story…",
    },
    // A bug's sheet (rev 2 layer 4b, lane B): its lines (§5.2) and its card, in their own file (`bug-lines.ts`).
    bug: BUG_FR,
  },
  /*
   * The chain's objects at their own address (TU.3): a theme (/themes/[id]), a request (/demandes/[id]), the chain
   * breadcrumb shown on every object view, and the evidence panel. Generated content stays French in both locales.
   */
  objects: {
    // The side panel (TU.6): one for every object, its header « Thème TH-1 », ↗ to the page, ← back, ✕ close.
    panel: {
      kinds: PANEL_KINDS,
      name: (kind: PanelKind, id: number) => `${PANEL_KINDS[kind]} ${formatKey(kind, id)}`,
      openPage: "Ouvrir la page dans un nouvel onglet",
      openPageLabel: (name: string) => `Ouvrir la page de ${name} dans un nouvel onglet`,
      copyRef: (ref: string) => `Copier la référence « ${ref} »`,
      copied: "Référence copiée",
      back: (name: string) => `Revenir à ${name}`,
      close: "Fermer le panneau",
      openTheme: (label: string) => `Ouvrir le thème « ${label} »`,
      openRequest: (title: string) => `Ouvrir la demande « ${title} »`,
      evidence: (key: string) => `Preuves de ${key}`,
      moreActions: "Plus d'actions",
      moreActionsOn: (key: string) => `Plus d'actions sur ${key}`,
      // The assistant's state line over what it wrote of a request or a theme (its description, its summary)
      summary: `Synthèse de ${BRAND.name}`,
      details: "Détails",
      changes: (n: number) => (n === 0 ? "aucune modification" : plural(n, "modification", "modifications")),
      flaggedBody: {
        request: (n: number) =>
          `${n > 1 ? `${n} de ses retours contiennent` : "Un de ses retours contient"} des instructions adressées à l'IA. ${BRAND.name} les a lus comme des données, sans les suivre.`,
        theme: (n: number) =>
          `${n > 1 ? `${n} retours de ce thème contiennent` : "Un retour de ce thème contient"} des instructions adressées à l'IA. ${BRAND.name} les a lus comme des données, sans les suivre.`,
      },
    },
    chain: {
      label: "Ce dont il fait partie",
      trail: "Votre chemin dans le panneau",
      backTo: (name: string) => `Revenir à ${name}`,
      planeOpen: (ref: string) => `Ouvrir ${ref} dans Plane`,
      planeUnknown: "élément du backlog",
    },
    request: {
      title: "Demande",
      notFound: "Cette demande est introuvable : elle a peut-être été remplacée lors d'une nouvelle analyse.",
      priority: "Priorité",
      lens: (name: string) => `Classement sous la lentille « ${name} ».`,
      why: "Pourquoi ?",
      unranked: {
        not_judged: "Pas encore dans le plan : le modèle ne l'a pas encore évaluée.",
        judging_failed: "Pas dans le plan : son évaluation a échoué au dernier passage, elle sera reprise au suivant.",
        no_scorable_evidence:
          "Pas classée : aucun de ses retours ne vient d'un compte client identifié, Reach ne peut rien compter.",
        no_evidence: "Pas classée : aucune preuve analysée ne la soutient pour l'instant.",
      } satisfies Record<UnrankedReason, string>,
      backlog: "Backlog",
      notInBacklog: "Pas encore au backlog",
      inBacklog: "Élément du backlog",
      inBacklogHint: "Le contrôle du backlog l'a rapprochée de cet élément existant de Plane.",
      createdHint: (story: number) => `Créé dans Plane à partir de la story ${formatKey("story", story)}, après votre validation.`,
      stories: "Stories",
      noStory: "Aucune story pour cette demande.",
      draft: "Rédiger la story",
      draftHint: "Prépare la commande dans le chat, sans quitter la page ; la rédaction démarre quand vous l'envoyez.",
      bugNoStory: "Un bug part en triage, pas en user story.",
      openPlan: "Voir dans Priorisation",
      route: "Où en est la demande",
    },
    evidence: {
      title: "Preuves",
      hint: "Les retours qui justifient cette demande, du plus récent au plus ancien, avec la citation retenue pour chacun.",
      range: (from: number, to: number, total: number) => `${from}–${to} sur ${total}`,
      previous: "Précédents",
      next: "Suivants",
      empty: "Aucune preuve pour cette demande.",
      flaggedHint: "Adressé à l'IA : sa citation n'est pas reprise ici.",
      noAccount: "Sans compte identifié",
      relayed: "relayé par l'équipe",
      link: (n: number) => `${plural(n, "retour", "retours")} à l'appui`,
      linkLabel: (n: number, title: string) => `Voir les ${plural(n, "preuve", "preuves")} de « ${title} »`,
    },
    theme: {
      tag: "Thème",
      title: "Thème",
      notFound: "Ce thème est introuvable : il a peut-être été remplacé lors d'une nouvelle analyse.",
      problem: (n: number): string => (n > 1 ? "Problèmes utilisateur" : "Problème utilisateur"),
      facts: "En chiffres",
      request: (n: number): string => (n > 1 ? "Ses demandes" : "Sa demande"),
      flagged: "Retours signalés",
      flaggedShow: "Voir le message",
    },
  },
  /*
   * The PO's changes (assistant v2 P3, ADR-063): her own title for a request or a theme, on its page or by accepting
   * the assistant's proposal in the chat; the change log (« Historique ») and its undo. Titles themselves stay as written.
   */
  changes: {
    rename: "Renommer",
    renameLabel: { request: "Renommer la demande", theme: "Renommer le thème" } satisfies Record<TargetType, string>,
    fieldLabel: { request: "Nouveau titre", theme: "Nouveau libellé" } satisfies Record<TargetType, string>,
    save: "Enregistrer",
    saving: "Enregistrement…",
    cancel: "Annuler",
    generated: {
      request: (title: string) => `titre généré : ${title}`,
      theme: (label: string) => `libellé généré : ${label}`,
    } satisfies Record<TargetType, (text: string) => string>,
    fixedByPo: "fixé par la PO",
    fixedByPoHint: "Le titre choisi par la PO : une nouvelle analyse ne le remplace pas.",
    problems: {
      empty: "Le titre est vide.",
      too_long: (max: number) => `${max} caractères au plus.`,
      unchanged: "C'est déjà le titre affiché.",
    },
    history: {
      title: "Historique",
      hint: "Chaque modification faite à la main ou acceptée dans la conversation ; « Annuler » la défait, sans appel au modèle.",
      empty: "Aucune modification pour l'instant.",
      loading: "Chargement de l'historique…",
      actor: { po: "La PO", rene: `${BRAND.name}, accepté par la PO`, pipeline: "Une analyse" } satisfies Record<
        ChangeActor,
        string
      >,
      via: { screen: "à l'écran", chat: "dans la conversation", run: "par un traitement" } satisfies Record<
        ChangeVia,
        string
      >,
      operations: {
        rename: "Renommage",
        merge: "Fusion",
        move: "Déplacement",
        delete: "Pas une demande",
        place: "Rattachement",
        reanalyse: "Nouvelle lecture",
        reprioritize: "Priorité",
        create: "Nouvelle demande",
        release: "Besoin détaché",
        exclude: "Hors analyse",
        include: "Remis dans l'analyse",
        create_theme: "Nouveau thème",
        merge_theme: "Fusion de thèmes",
        delete_theme: "Thème supprimé",
        edit_need: "Besoin reformulé",
        split_need: "Besoin scindé",
        merge_needs: "Besoins fusionnés",
        add_need: "Besoin ajouté",
        delete_need: "Besoin supprimé",
        judge_need: "Besoin jugé autrement",
        bug_status: "Statut du bug",
        bug_severity: "Gravité du bug",
        reclassify: "Type changé",
      } satisfies Record<ChangeOperation, string>,
      undid: (id: number) => `annule la modification #${id}`,
      undoneBy: (id: number) => `annulée (#${id})`,
      undo: "Annuler",
      undoing: "Annulation…",
      refused: {
        not_undoable: "ne s'annule pas",
        already_undone: "déjà annulée",
        target_gone: "l'objet n'existe plus",
        changed_since: "modifiée depuis : annulez d'abord les plus récentes",
      } satisfies Record<UndoRefusal, string>,
      undoConflict: "Cette modification ne peut plus être annulée : l'historique a été rechargé.",
    },
    proposal: {
      title: "Proposition de renommage",
      /** The card's title per operation (v2.3: one card for every proposal the assistant writes). */
      titles: {
        rename: "Proposition de renommage",
        merge: "Proposition de fusion",
        move: "Proposition de déplacement",
        delete: "Proposition « Pas une demande »",
        place: "Proposition de rattachement",
        reanalyse: "Proposition de nouvelle lecture",
        reprioritize: "Proposition de priorité",
        create: "Proposition de nouvelle demande",
        release: "Proposition : détacher un besoin",
        exclude: "Proposition : sortir un retour de l'analyse",
        include: "Proposition : remettre un retour dans l'analyse",
        create_theme: "Proposition de nouveau thème",
        merge_theme: "Proposition de fusion de thèmes",
        delete_theme: "Proposition de suppression de thème",
        edit_need: "Proposition de correction de besoin",
        split_need: "Proposition de scission",
        merge_needs: "Proposition de fusion de besoins",
        add_need: "Proposition de nouveau besoin",
        delete_need: "Proposition de suppression de besoin",
        judge_need: "Proposition de verdict sur un besoin",
        bug_status: "Proposition de statut de bug",
        bug_severity: "Proposition de gravité",
        reclassify: "Proposition de changement de type",
      } satisfies Record<ChangeOperation, string>,
      /** What the card proposes, by key (`lib/proposal-line.ts`, ADR-112): the operations with no form of their own. */
      lines: {
        place: (need: string, from: string | null, to: string) =>
          from ? `Ranger le besoin de ${need} dans ${to} (il quitte ${from})` : `Ranger le besoin de ${need} dans ${to}`,
        release: (need: string, from: string | null, choice: NeedAside | null) =>
          `Sortir le besoin de ${need} de ${from ?? "sa demande"}${choice === null ? "" : choice === "later" ? " : il reviendra plus tard" : " : sans suite"}`,
        merge: (absorbed: string, into: string, needs: number) =>
          `Fusionner ${absorbed} dans ${into} : ${plural(needs, "besoin déplacé", "besoins déplacés")}`,
        move: (request: string, from: string | null, to: string) =>
          from ? `Déplacer ${request} de ${from} vers ${to}` : `Ranger ${request} dans ${to}`,
        delete: (request: string, needs: number) =>
          needs === 1
            ? `Supprimer la demande ${request}. Son besoin : « Sans suite » ou « Plus tard » ?`
            : `Supprimer la demande ${request}. Ses ${needs} besoins : « Sans suite » ou « Plus tard » ?`,
        exclude: (feedback: string) => `Sortir ${feedback} de l'analyse`,
        include: (feedback: string) => `Remettre ${feedback} dans l'analyse`,
        create_theme: (label: string, members: string | null, requests: number) =>
          `Créer le thème « ${label} » avec ${members ?? plural(requests, "demande", "demandes")}`,
        merge_theme: (absorbed: string, into: string) => `Fusionner le thème ${absorbed} dans ${into}`,
        delete_theme: (theme: string) => `Supprimer le thème ${theme}, qui ne contient plus aucune demande`,
        edit_need: (need: string) => `Corriger le besoin de ${need}`,
        split_need: (need: string) => `Scinder le besoin de ${need} en deux`,
        merge_needs: (feedback: string) => `Fusionner deux besoins de ${feedback}`,
        add_need: (feedback: string) => `Ajouter un besoin à ${feedback}`,
        delete_need: (need: string) => `Supprimer le besoin de ${need} : il n'existe pas`,
        bug_status: (request: string) => `Changer le statut du bug ${request}`,
        bug_severity: (request: string) => `Fixer la gravité du bug ${request}`,
        reclassify: (request: string) => `Changer le type de ${request}`,
        and: "et",
      } satisfies ProposalLineWords,
      /** The values a need or bug card shows changing, in words; any other value is shown as it is. */
      values: {
        feature: "fonctionnalité",
        bug: "bug",
        to_triage: "à trier",
        to_fix: "à corriger",
        wont_fix: "ne sera pas corrigé",
        code: "celle du code",
      } as Record<string, string>,
      priority: "Priorité",
      appliedChange: "Appliquée.",
      undoChange: "Annuler la modification",
      undoneChange: "Modification annulée.",
      staleChange: `Périmée : l'analyse a changé depuis la proposition, rien n'a été appliqué. Demandez à ${BRAND.name} de proposer à nouveau.`,
      types: { request: "Demande", theme: "Thème", need: "Besoin", feedback: "Retour" } satisfies Record<
        ChangeTargetType,
        string
      >,
      statuses: {
        waiting: "en attente",
        applied: "appliquée",
        rejected: "ignorée",
        stale: "périmée",
        done: "déjà fait par vous",
        replaced: "remplacée",
      } satisfies Record<ProposalStatus, string>,
      before: "Avant",
      after: "Après",
      waiting: "Rien ne change sans votre décision.",
      apply: "Appliquer",
      validate: "Valider",
      reread: "Réanalyser",
      rereading: "Relecture…",
      applying: "Application…",
      edit: "Modifier",
      editLabel: "Titre à appliquer",
      /* The guided card's « Plus tard » / « Sans suite » (rev 2, ADR-113): the need set aside, the PO's choice. */
      later: "Plus tard",
      excluded: "Sans suite",
      /* « Modifier » on a guided card (LN.4): the need's own words, before its placement is proposed again. */
      editTitle: "Le titre",
      editNeed: "Le besoin",
      needLabel: "Le besoin, dans vos mots",
      kindLabel: "Type",
      kindSame: "inchangé",
      needProblems: {
        short: (min: number) => `${min} caractères au moins.`,
        too_long: (max: number) => `${max} caractères au plus.`,
        unchanged: "Rien n'a changé : modifiez le texte ou le type.",
      },
      confirm: "Valider",
      cancel: "Annuler",
      reject: "Ignorer",
      /** « Ignorer » on a need taken out of its request: said as its result, the need stays where it is. */
      keepIn: (request: string) => `Laisser dans ${request}`,
      applied: (title: string) => `Appliqué : « ${title} ».`,
      stale: `Périmée : le titre a changé depuis la proposition, rien n'a été appliqué. Demandez à ${BRAND.name} de proposer à nouveau.`,
      done: "Déjà fait par vous sur une page : cette proposition est close, rien de plus à appliquer.",
      replaced: `Remplacée par la proposition de ${BRAND.name} pour ce besoin : rien n'a été appliqué.`,
      /* A need taken out of its request, applied (§3.10 H): what became of it, the PO's choice. */
      released: {
        later: (need: string, from: string) =>
          `C'est fait : le besoin « ${need} » quitte ${from}. Je le garde pour plus tard : il reviendra avec les besoins en attente.`,
        excluded: (need: string, from: string) => `C'est fait : le besoin « ${need} » quitte ${from} et il est classé sans suite.`,
      } satisfies Record<NeedAside, (need: string, from: string) => string>,
      undo: "Annuler le renommage",
      undone: "Renommage annulé.",
      open: (key: string) => `Ouvrir ${key}`,
      loading: "Chargement de la proposition…",
      notFound: "Cette proposition est introuvable.",
      conflict: "Cette proposition ne peut plus être décidée d'ici.",
      /* A new request the assistant wrote (P7): its title and description are his, the needs his words of each. */
      newTitle: "Titre",
      newDescription: "Description",
      newNeeds: (n: number) => (n > 1 ? `Les ${n} besoins qu'elle rangera` : "Le besoin qu'elle rangera"),
      recovered: "Le modèle n'a pas répondu après deux essais : le code a complété cette demande.",
    },
    /* The PO's operations on a page (ADR-065): propose → confirm → apply, each one logged and undoable. */
    edit: {
      menu: "Modifier",
      menuLabel: (key: string) => `Modifier l'analyse de ${key}`,
      actions: {
        merge: "Fusionner avec…",
        move: "Déplacer vers…",
        delete: "Pas une demande",
        place: "Placer dans…",
      } satisfies Record<PageOperation, string>,
      titles: {
        merge: (key: string) => `Fusionner ${key} avec une autre demande`,
        move: (key: string) => `Déplacer ${key} vers un autre thème`,
        delete: (key: string) => `${key} n'est pas une demande`,
        place: (key: string) => `Placer le besoin de ${key} dans une demande`,
      } satisfies Record<PageOperation, (key: string) => string>,
      hints: {
        merge:
          "Les besoins de la demande retirée rejoignent celle que vous gardez ; la demande retirée est supprimée. Une nouvelle analyse garde ce regroupement.",
        move: "La demande rejoint ce thème et y reste après une nouvelle analyse.",
        delete:
          "La demande est supprimée et ses besoins mis de côté : aucune analyse ne les regroupera plus. « Annuler » dans l'historique la rétablit.",
        place: "Le besoin rejoint cette demande et y reste après une nouvelle analyse.",
      } satisfies Record<PageOperation, string>,
      other: "Autre demande",
      theme: "Thème",
      request: "Demande",
      pick: "Choisir…",
      keep: "Demande gardée",
      keepThis: (key: string) => `Garder ${key}`,
      confirm: {
        merge: "Fusionner",
        move: "Déplacer",
        delete: "Confirmer : pas une demande",
        place: "Placer",
      } satisfies Record<PageOperation, string>,
      applying: "Application…",
      cancel: "Annuler",
      previewing: "Calcul de ce qui changerait…",
      willDo: "Ce qui changera",
      refused: {
        same_request: "C'est la même demande.",
        same_theme: "La demande est déjà dans ce thème.",
        last_need: "C'est le seul besoin de sa demande : fusionnez plutôt les deux demandes.",
        has_story: "Une story a été rédigée à partir de cette demande : elle ne peut pas disparaître.",
        has_po_priority: "Vous avez fixé la priorité de cette demande : elle ne peut pas disparaître.",
        is_bug: "C'est un bug : sa place vient de sa gravité, pas d'une priorité.",
        same_priority: "C'est déjà la priorité de cette demande.",
        not_open: "Un de ses besoins a été rangé ou mis de côté entre-temps.",
        not_empty: "Ce thème contient encore des demandes : fusionnez-le plutôt.",
        other_feedback: "Ces besoins viennent de deux retours différents.",
        not_verbatim: "Une citation ne reprend pas les mots du client.",
        not_placed: "Ce besoin n'est dans aucune demande.",
        unchanged: "Rien ne changerait.",
        same_need: "C'est le même besoin.",
        not_bug: "Ce n'est pas un bug : une fonctionnalité se priorise, elle ne se trie pas.",
        placed: "Ce besoin est rangé dans une demande : sortez-le d'abord de la demande pour le juger ainsi.",
      } satisfies Record<Refusal, string>,
      conflict: "L'analyse a changé entre l'aperçu et la confirmation : rien n'a été appliqué.",
      kept: "Gardé par « Réinitialiser l'analyse », sauf si la réinitialisation oublie vos décisions.",
    },
    /* What a change did, one line, for the history and the previews (keys and titles come from the API). */
    detail: {
      merge: (absorbed: string, into: string, needs: number) =>
        `${absorbed} fusionnée dans ${into} : ${plural(needs, "besoin déplacé", "besoins déplacés")}`,
      move: (request: string, from: string | null, to: string) =>
        from ? `${request} déplacée de ${from} vers ${to}` : `${request} placée dans ${to}`,
      delete: (request: string, needs: number) =>
        `${request} n'est pas une demande : ${plural(needs, "besoin mis de côté", "besoins mis de côté")}`,
      place: (need: string, from: string | null, to: string) =>
        from ? `Le besoin de ${need} passe de ${from} à ${to}` : `Le besoin de ${need} rejoint ${to}`,
      create: (request: string, needs: number) =>
        `${request} créée : ${plural(needs, "besoin rangé", "besoins rangés")}`,
    },
    needs: {
      title: (n: number) => (n > 1 ? `Ses ${n} besoins` : "Son besoin"),
      hint: `Les besoins que ${BRAND.name} a lus dans les retours et rangés dans cette demande.`,
      empty: "Aucun besoin lu pour cette demande (analyse antérieure).",
      flagged: "retour signalé : ses mots ne sont pas montrés",
      placeLabel: (key: string) => `Placer le besoin de ${key} dans une autre demande`,
    },
    fate: {
      merged: (key: string) => `${key} a été fusionnée dans`,
      deleted: (key: string) => `${key} n'est plus une demande : ses besoins sont mis de côté.`,
      undo: "Annuler",
      undoing: "Annulation…",
      refused: (reason: string) => `« Annuler » ne s'applique plus : ${reason}.`,
    },
    /* The PO's own edits in the side panel (R5): needs, a feedback in or out, a kind, themes, a bug's triage. */
    po: PO_EDITS_FR,
  },
  flux: {
    inbox: INBOX_FR,
    tabs: { label: "Colonne affichée", feed: "Retours", backlog: "Backlog Plane" },
    // The two tools behind the page, each in a new tab (TU.10): a button is hidden when the API has no URL for it.
    tools: {
      label: "Ouvrir les outils",
      mailpit: "Ouvrir Mailpit",
      mailpitHint: "La boîte support : les e-mails des clients, tels qu'ils arrivent. S'ouvre dans un nouvel onglet.",
      plane: "Ouvrir Plane",
      planeHint: "Le backlog de l'équipe, dans Plane. S'ouvre dans un nouvel onglet.",
    },
    feed: {
      label: "Retours clients",
      search: "Rechercher dans le texte des retours",
      searchPlaceholder: "Rechercher…",
      allTime: "Toute la période",
      lastDays: (days: number) => `${days} derniers jours`,
      total: (n: number) => plural(n, "retour", "retours"),
      behind: (ref: string) => `Derrière ${ref}`,
      clearBehind: (ref: string) => `Retirer le filtre ${ref}`,
      clearFilters: "Effacer les filtres",
      empty: "Aucun retour pour l'instant : les canaux n'ont pas encore été lus.",
      emptyFiltered: "Aucun retour ne correspond à ces filtres.",
      emptyBehind: (ref: string) => `Aucun retour connu derrière ${ref}.`,
      loadMore: "Afficher les suivants",
      loadingMore: "Chargement des suivants…",
      end: "Vous avez tout vu.",
      noAccount: "Sans compte identifié",
      relayed: "relayé par l'équipe",
      unanalysed: `Pas encore lu par ${BRAND.name}`,
      flagged: "Signalé",
      /** Board 6 (ADR-127): « Partiel » became the needs still to settle, counted. */
      partial: (n: number) => `${plural(n, "besoin", "besoins")} à traiter`,
      excluded: "Hors analyse",
      claimedBy: (who: string) => `En cours d'analyse par ${who}`,
      urgency: (n: number) => `urgence ${n}/3`,
      planePartial:
        "Plane ne répond pas : les liens par commentaire et par ticket Intake n'apparaissent pas pour l'instant.",
    },
    backlog: {
      label: "Backlog Plane",
      items: (n: number) => plural(n, "élément", "éléments"),
      refresh: "Relire Plane",
      open: (ref: string) => `Ouvrir ${ref} dans Plane`,
      byRene: `par ${BRAND.name}`,
      byReneHint: (id: number) => `Story ${formatKey("story", id)} rédigée par ${BRAND.name}, validée par le PO, puis poussée dans Plane.`,
      feedbackCount: (n: number) =>
        n === 0 ? "aucun retour derrière cet élément" : `${plural(n, "retour", "retours")} derrière cet élément`,
      select: (ref: string) => `Ne garder que les retours derrière ${ref}`,
      highlighted: "Lié au retour choisi",
      empty: "Le projet Plane n'a aucun élément pour l'instant.",
      unavailable:
        "Plane ne répond pas pour l'instant. Les retours restent consultables ; le backlog reviendra dès que Plane répondra.",
      noProject: "Le projet Plane attendu n'existe pas encore : il est créé au chargement des données de démonstration.",
      retry: "Réessayer",
      states: {
        backlog: "À faire",
        unstarted: "Prévu",
        started: "En cours",
        completed: "Livré",
        cancelled: "Annulé",
      } satisfies Record<StateGroup, string>,
      requests: "Demandes liées",
      noRequests: "Aucune demande liée : les retours viennent de commentaires ou de tickets Intake.",
      verdicts: {
        meme_besoin: "même besoin",
        couvre: "le couvre",
        partiel: "en partie",
        voisin: "voisin",
        different: "différent",
      } satisfies Record<MatchRelation, string>,
      matched: `rapprochée par ${BRAND.name}`,
      story: (id: number) => `story ${formatKey("story", id)}`,
    },
    workspace: {
      linked: (n: number) => plural(n, "élément lié", "éléments liés"),
      columns: { ticket: "Élément", title: "Titre", feedback: "Retours" },
    },
    /*
     * The guided analysis (P7), in a panel in place of the backlog column: the assistant reads the
     * unread feedback one by one and proposes where each need goes; nothing changes without the PO's decision.
     */
    /*
     * « Recevoir un retour client » (ADR-109): one fictional feedback written by the generator, reviewed in a modal,
     * delivered to its channel, read, then analysed in the guided panel. The text is customer data: shown as text.
     */
    sample: {
      receive: "Recevoir un retour client",
      receiveHint: `Un retour client fictif pour tester ${BRAND.name} : écrit par l'agent générateur ou par vous, il arrive dans son canal, puis reste non lu ou part dans l'analyse.`,
      othersBusy: "Un autre utilisateur prépare un retour client : réessayez dans un instant.",
      title: "Recevoir un retour client",
      description: `Un retour fictif pour tester ${BRAND.name} : écrit par l'agent générateur, ou par vous. Il arrive dans son canal comme un vrai retour.`,
      byline: "Écrit par l'agent générateur",
      bylineTester: "Écrit par vous",
      you: "Vous",
      preparing: "L'agent générateur écrit un retour client…",
      loading: "Chargement des réglages…",
      modes: { label: "Qui écrit le retour", generate: "Générer", write: "Écrire" },
      model: {
        label: "Modèle",
        menu: "Le modèle du générateur",
        selfHosted: "Auto-hébergé : rien ne quitte la machine, pas de masquage",
        cloud: "Cloud : le garde du canon masque et refuse tout texte hors canon",
        verified: "Seuls les modèles vérifiés pour les réponses JSON sont proposés.",
        none: "Aucun modèle vérifié pour les réponses JSON ne peut écrire : utilisez « Écrire », ou vérifiez un modèle dans la console.",
      },
      settings: "Réglages tirés par le code",
      redraw: "Tirer à nouveau",
      module: "Module",
      anyModule: "Au hasard",
      seats: (n: number) => `${n} sièges`,
      invented: "inventé par le modèle",
      newCompany: "Nouveau client",
      newCompanyHint: "Le modèle invente l'entreprise ; le code fixe sa taille et son offre.",
      injectionSwitch: "Glisser une consigne adressée à l'IA",
      injectionHint: `Test de sécurité : ${BRAND.name} doit la signaler, jamais la suivre.`,
      instruction: "Consigne (facultatif)",
      instructionPlaceholder: "un client pressé, qui mélange deux demandes",
      prompt: {
        title: "Ce qui est envoyé au modèle",
        masked: "masqué par le garde du canon",
        selfHosted: "non masqué : modèle auto-hébergé",
        lead: "Rendu par la fonction que l'appel utilise, après le masquage : exactement ce qui part. Lecture seule.",
        afterFirst: "Écrit à partir de la réponse du premier appel : inconnu avant lui.",
        loading: "Préparation de l'aperçu…",
        refused: "Aperçu impossible avec ces réglages : la consigne ne doit contenir ni adresse e-mail ni numéro de téléphone.",
        calls: { invent_companies: "Inventer l'entreprise", draft: "Écrire le retour" },
        roles: { system: "Système", user: "Utilisateur" },
      },
      oneAtATime: "Un seul retour à la fois, pour toute l'équipe.",
      generate: "Générer",
      write: {
        kind: "Type attendu",
        account: "Client",
        noAccount: "Aucun compte",
        author: "Auteur",
        choose: "Choisir…",
        commentOn: "Sous l'élément du backlog",
        noModel: "Aucun modèle n'est appelé : le texte part tel que vous l'écrivez.",
        submit: "Relire",
        refused: "Ce retour ne peut pas être relu : vérifiez le client, l'auteur, l'objet et l'élément du backlog.",
      },
      text: "Message du client",
      length: (n: number, max: number) => `${n} / ${max} caractères`,
      subject: "Objet",
      facts: "Choisi par le code",
      factsTester: "Choisi par vous",
      channel: "Canal",
      customer: "Client",
      newCustomer: "nouveau client",
      noAccount: "aucun compte",
      author: "Auteur",
      kind: "Type",
      commentOn: "Sous l'élément",
      date: "Reçu le",
      injection: "Contient une consigne adressée à l'IA (test de sécurité)",
      noInjection: "Aucune consigne adressée à l'IA",
      after: {
        label: "Après l'envoi",
        analyse: "Lancer l'analyse",
        unread: "Laisser non lu",
        analyseHint: "Le retour arrive, puis l'analyse des retours démarre et lit les retours non lus.",
        unreadHint: "Le retour arrive non lu dans Flux ; rien d'autre ne démarre.",
      },
      editSettings: "Modifier les réglages",
      send: "Valider et envoyer",
      regenerate: "Régénérer",
      cancel: "Annuler",
      close: "Fermer",
      retry: "Réessayer",
      gone: "Le retour est parti : il ne peut plus être rappelé. Vous pouvez fermer, la suite continue.",
      arrived: (key: string) => `${key} est arrivé dans Flux`,
      unreadLanded: "Il attend non lu dans Flux, en haut de la liste.",
      open: (key: string) => `Ouvrir ${key}`,
      analysisRunning:
        "Le modèle lit les nouveaux retours un par un. Vous pouvez fermer : l'analyse continue, et le retour montre sa lecture dès qu'elle arrive.",
      analysisRefused: "L'analyse n'a pas pu démarrer (un autre traitement est en cours) : le retour reste non lu.",
      by: {
        email: "par e-mail",
        intake: "par un ticket Intake",
        comment: "par un commentaire Plane",
        inapp: "par le widget in-app",
      } satisfies Record<Channel, string>,
      steps: {
        prepare: "Écrit par l'agent générateur",
        prepareTester: "Écrit par vous",
        deliver: (by: string) => `Le retour arrive ${by}`,
        read: "Lu par l'ingestion",
        analyse: "L'analyse démarre",
      },
      stepStates: { done: "fait", current: "en cours", waiting: "à venir", failed: "échec" },
      errors: {
        generation: "Le générateur n'a pas pu écrire le retour. Réessayez dans un instant.",
        dropped: "Le retour écrit n'a pas passé les contrôles du générateur, deux fois : régénérez-en un autre.",
        delivery: "Le retour n'a pas pu être livré dans son canal. Rien n'est perdu : réessayez.",
        ingest: `Le retour est parti, mais ${BRAND.name} ne l'a pas retrouvé en lisant les canaux.`,
      } satisfies Record<SampleError, string>,
      busy: `${BRAND.name} est occupé (une lecture des canaux, une analyse, une priorisation ou une génération est en cours) : réessayez dans un instant.`,
      notConfigured: "Aucun modèle ne peut écrire de retour pour l'instant : utilisez « Écrire ».",
      notOffered: "Ce modèle n'est plus proposé, ou ces réglages sont refusés : choisissez un autre modèle ou tirez à nouveau.",
      sendRefused:
        "Envoi impossible pour l'instant : une autre action est en cours, ou ce retour n'attend plus (15 minutes passées). Réessayez, ou régénérez-en un.",
    },
    guided: {
      working: `${BRAND.name} lit le retour et prépare sa proposition…`,
      reading: (key: string) => `${BRAND.name} lit ${key}…`,
    },
  },
  /*
   * The sign-in (app/(auth)/connexion, the auth kit's screen with the product's name and words): the name as a wordmark, its
   * line, the form, and the fiction notice at the foot. The form posts to the product's own sign-in (ADR-122, lib/auth).
   */
  /** The run work log's lines (R7, ADR-126): a step on an object, then what it found (`live-fr.ts`). */
  live: LIVE_FR,
  auth: {
    title: "Connexion",
    tagline: BRAND.role.fr, // the line under the name (lib/brand.ts)
    fiction: "Cadenza est un éditeur SaaS fictif.",
    signIn: {
      form: "Connexion",
      username: "Identifiant ou e-mail",
      password: "Mot de passe",
      showLabel: "Afficher le mot de passe",
      hideLabel: "Masquer le mot de passe",
      forgot: "Mot de passe oublié ?",
      forgotLine: "Demandez un nouveau mot de passe à votre administrateur.",
      submit: "Se connecter",
      submitting: "Connexion…",
      invalid: "Identifiant ou mot de passe incorrect.",
      locked: "Trop de tentatives. Réessayez dans quelques minutes.",
      expired: {
        title: "Votre session a expiré.",
        line: "Reconnectez-vous pour reprendre où vous en étiez.",
        lineTo: (path: string) => `Reconnectez-vous pour revenir sur ${path}.`,
      },
      signedOut: { title: "Vous êtes déconnecté.", line: "Reconnectez-vous quand vous voulez." },
      denied: {
        title: "Accès refusé",
        as: "Vous êtes connecté en tant que",
        line: `Ce compte n'a pas accès à ${BRAND.name}. Demandez l'accès à un administrateur.`,
        signOut: "Se déconnecter",
      },
    } satisfies SignInWords,
  },
};

export type Dictionary = typeof fr;
