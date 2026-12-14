/**
 * The run work log's lines in French (R7, ADR-126): what a step does to the object on screen (« lit le retour »),
 * then what it found (« 2 besoins, 1 bug »), written by code from the row's codes and numbers (`lib/live-work.ts`).
 * The mark beside a line carries the assistant's name: these lines say what it does, never who. The English twin is
 * `live-en.ts`; both are walked step by step by `lib/live-work.test.ts`. Its imports name their files whole (`.ts`):
 * `node --test` reads it as it is.
 */

import type { LiveWords } from "../live-work.ts";

const plural = (n: number, one: string, many: string) => `${n} ${n > 1 ? many : one}`;

export const LIVE_FR: LiveWords = {
  steps: {
    fetch_mailpit: "relève le courrier",
    fetch_storage_drops: "relève les messages de l'application",
    save_feedback: "enregistre le retour",
    read_feedback: "lit le retour",
    check_readings: "vérifie les citations",
    judge_needs: "juge les besoins",
    write_requests: "écrit la demande",
    save_requests: "enregistre la demande",
    match_to_backlog: "cherche dans le backlog",
    assign_to_themes: "range dans les thèmes",
    group_new_themes: "regroupe les demandes",
    name_themes: "nomme le thème",
    save_themes: "enregistre le thème",
    place_needs: "range le besoin",
    assess_impact: "évalue l'impact",
    propose_moscow: "propose une catégorie MoSCoW",
    explain_ranks: "explique le rang",
    draft: "rédige la story",
    invest_critic: "relit la story",
    revise: "révise la story",
    estimate: "estime la story",
  } as Record<string, string>,
  working: "au travail",
  reasons: {
    invalid_twice: "réponse illisible deux fois",
    unfinished: "interrompu",
    decided: "déjà tranché entre-temps",
    step_failed: "étape en échec",
    unloadable: "illisible, non chargé",
  } as Record<string, string>,
  failed: "n'a pas abouti",
  needs: (n) => (n === 0 ? "aucun besoin" : plural(n, "besoin", "besoins")),
  bugs: (n) => plural(n, "bug trouvé", "bugs trouvés"),
  natures: { question: "une question", praise: "un compliment", other: "sans besoin" } as Record<string, string>,
  flagged: "consigne suspecte écartée",
  quotesDropped: (n) => plural(n, "citation retirée", "citations retirées"),
  quotesKept: "citations vérifiées",
  resolutions: {
    exists: "déjà possible",
    known_limit: "limite connue",
    shipped: "déjà livré",
    defect: "défaut",
    new: "nouveau",
  } as Record<string, string>,
  documented: "documenté",
  fallback: "décidé par défaut",
  skipped: "sous le seuil",
  split: (n) => `en ${plural(n, "demande", "demandes")}`,
  requestKinds: { bug: "bug" } as Record<string, string>,
  recovered: "complétée par le code",
  saved: "enregistrée",
  attached: (n) => plural(n, "rattaché", "rattachés"),
  matched: (ref) => `déjà au backlog : ${ref}`,
  unmatched: "pas dans le backlog",
  requests: (n) => plural(n, "demande", "demandes"),
  placedIn: (key) => `rangé dans ${key}`,
  placedNew: "nouvelle demande proposée",
  arrived: "nouveau retour",
  known: "déjà connu",
  impactLevels: {
    minimal: "minimal",
    low: "faible",
    medium: "moyen",
    high: "fort",
    massive: "massif",
  } as Record<string, string>,
  impact: (level, size) => `impact ${level}, taille ${size}`,
  moscow: { must: "Must", should: "Should", could: "Could", wont: "Won't" } as Record<string, string>,
  cited: (n) => (n === 0 ? "sans citation" : plural(n, "citation", "citations")),
  passed: "critères INVEST tenus",
  notPassed: "à réviser",
  revisions: (n) => plural(n, "révision", "révisions"),
  points: (n) => plural(n, "point", "points"),
  drafted: "story rédigée",
};
