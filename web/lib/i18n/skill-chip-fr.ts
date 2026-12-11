/**
 * The skill chip's words in French (rev 2 layer 5, plan L6.1): the chip under René's composer, its menu, and the calm
 * line after a refused change. « vous », short, code's words. The English twin is `skill-chip-en.ts`; both are walked
 * by `lib/skill-chip.test.ts`. Imports name their files whole (`.ts`): `node --test` reads it as it is.
 */

import { BRAND } from "../brand.ts";
import type { SkillChipWords } from "../skill-chip.ts";

export const SKILL_CHIP_FR: SkillChipWords = {
  choose: "Compétence",
  chooseLabel: `Choisir une compétence pour ${BRAND.name}`,
  chipLabel: (title, pinned) =>
    `Compétence : ${title}${pinned ? " (épinglée)" : ""}. Changer, épingler ou quitter`,
  menuTitle: `Compétence de ${BRAND.name}`,
  noneHint: `Sans compétence, ${BRAND.name} répond avec ses actions de base.`,
  activeHint: `${BRAND.name} suit la méthode de la compétence, avec ses outils en plus des actions de base, jusqu'à ce que vous la quittiez.`,
  loading: "Chargement des compétences…",
  listFailed: "La liste des compétences ne répond pas.",
  empty: "Aucune compétence sur ce jeu d'outils.",
  pin: "Épingler",
  unpin: "Désépingler",
  pinHint: `Épinglée, ${BRAND.name} reste dans cette compétence : il n'en change pas de lui-même.`,
  pinnedMark: "épinglée",
  leave: "Quitter",
  leaveLabel: (title) => `Quitter la compétence « ${title} »`,
  busy: "Une réponse est en cours : vous changerez de compétence une fois qu'elle sera finie.",
  pending: "Changement en cours…",
  errors: {
    busy: "La compétence n'a pas changé : une réponse était en cours. Réessayez quand elle sera finie.",
    gone: "La compétence n'a pas changé : elle n'est plus proposée.",
    failed: "La compétence n'a pas changé. Réessayez dans un instant.",
  },
};
