/**
 * The model chip's words in French (rev 2 layer 5): its menu, the skill menu's sibling, and the calm line under the
 * composer. « vous », short, code's words. The English twin is `model-menu-en.ts`; both are walked by
 * `lib/model-menu.test.ts`. Imports name their files whole (`.ts`): `node --test` reads it as it is.
 */

import { BRAND } from "../brand.ts";
import type { ModelMenuWords } from "../model-menu.ts";

export const MODEL_MENU_FR: ModelMenuWords = {
  chipLabel: (name) => `Modèle : ${name}. Changer de modèle`,
  unknown: "Modèle",
  menuTitle: "Modèle de la conversation",
  byDefault: "Par défaut",
  byDefaultLine: (label) => `Choisi dans la console : ${label}`,
  places: { self: "Auto-hébergé : rien ne quitte la machine", cloud: "Cloud : données personnelles masquées" },
  locked: "Verrouillé tant que les données ne sont pas pseudonymisées",
  noKey: "Aucune clé d'API sur le serveur",
  down: (host, problem) => `${host} : ${problem}`,
  loading: "Chargement des modèles…",
  listFailed: "La liste des modèles ne répond pas pour l'instant.",
  busy: "Une réponse est en cours : vous changerez de modèle une fois qu'elle sera finie.",
  hint: `Ce choix ne vaut que pour vos conversations avec ${BRAND.name}, dans ce navigateur. L'analyse, la priorisation et les stories suivent chacune le modèle choisi pour elle dans la console.`,
  errors: {
    down: (host, problem) => `${host} : ${problem}. Choisissez un autre modèle pour la prochaine réponse.`,
    fallback: (label) => `Votre modèle n'est plus proposé : ${BRAND.name} répond avec ${label}.`,
    failed: "La liste des modèles ne répond pas pour l'instant.",
  },
};
