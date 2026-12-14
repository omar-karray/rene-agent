/**
 * What the assistant says once a change of the backlog is done, in French (rev 2 layer 4b): the « C'est fait : … » lines of the
 * conversation map §4.1 C (organise) and §2.2 D (a priority), and « Annuler »'s « C'est annulé : … ». Code gives the
 * keys and counts; singular and plural follow the count. A card applied in the chat and a change heard from a page say
 * the same words (`lib/organise-lines.ts`). The English twin is `organise-en.ts`; both are walked by
 * `lib/organise-lines.test.ts`. Its imports name their files whole (`.ts`) or are types: `node --test` reads it as is.
 */

import type { NeedAside } from "../changes";
import type { OrganiseWords, Priority } from "../organise-lines";

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

const IMPACT = { minimal: "minimal", low: "faible", medium: "moyen", high: "fort", massive: "massif" } as const;
const MOSCOW = { must: "Must", should: "Should", could: "Could", wont: "Won't" } as const;

function priority(p: Priority): string {
  return [
    p.moscow ? MOSCOW[p.moscow] : null,
    p.impact_level ? `Impact ${IMPACT[p.impact_level]}` : null,
    p.effort_points != null ? plural(p.effort_points, "point", "points") : null,
  ]
    .filter(Boolean)
    .join(" · ");
}

function deleted(request: string, needs: number, choice: NeedAside | null): string {
  if (choice === null) {
    return needs === 1
      ? `C'est fait : ${request} n'est plus une demande, et son besoin est mis de côté.`
      : `C'est fait : ${request} n'est plus une demande, et ses ${needs} besoins sont mis de côté.`;
  }
  if (choice === "later") {
    return needs === 1
      ? `C'est fait : ${request} est supprimée ; son besoin reviendra avec les besoins en attente.`
      : `C'est fait : ${request} est supprimée ; ses ${needs} besoins reviendront avec les besoins en attente.`;
  }
  return needs === 1
    ? `C'est fait : ${request} est supprimée ; son besoin est classé sans suite.`
    : `C'est fait : ${request} est supprimée ; ses ${needs} besoins sont classés sans suite.`;
}

export const ORGANISE_FR: OrganiseWords = {
  ignored: "Entendu, je laisse tout en l'état : rien n'a changé.",
  renamed: (key: string, title: string, theme: boolean, edited: boolean) =>
    `C'est fait : ${theme ? "le thème " : ""}${key} s'appelle maintenant « ${title} »${edited ? ", avec votre titre" : ""}.`,
  merged: (absorbed: string, into: string, total: number | null) =>
    `C'est fait : ${absorbed} est fusionnée dans ${into}${total === null ? "" : `, qui regroupe maintenant ${plural(total, "besoin", "besoins")}`}.`,
  moved: (request: string, theme: string, title: string | null) =>
    `C'est fait : ${request} est maintenant dans le thème ${theme}${title ? ` « ${title} »` : ""}.`,
  deleted,
  placed: (feedback: string, statement: string | null, to: string, from: string | null) => {
    const need = statement ? `le besoin « ${statement} » de ${feedback}` : `le besoin de ${feedback}`;
    return from ? `C'est fait : ${need} passe de ${from} à ${to}.` : `C'est fait : ${need} rejoint ${to}.`;
  },
  created: (request: string, needs: number) =>
    `C'est fait : la demande ${request} est créée, avec ${plural(needs, "besoin", "besoins")}.`,
  themeCreated: (theme: string, title: string | null, members: string | null, requests: number | null) =>
    `C'est fait : le thème ${theme}${title ? ` « ${title} »` : ""} est créé, avec ${members ?? plural(requests ?? 0, "demande", "demandes")}.`,
  themesMerged: (absorbed: string, into: string, total: number | null) =>
    `C'est fait : ${absorbed} est fusionné dans ${into}${total === null ? "" : `, qui regroupe maintenant ${plural(total, "demande", "demandes")}`}.`,
  themeDeleted: (theme: string) => `C'est fait : le thème ${theme} est supprimé.`,
  pinnedIn: (request: string) => `C'est fait : ${request} est épinglée au prochain sprint, elle reste au-dessus de la ligne.`,
  pinnedOut: (request: string) => `C'est fait : ${request} est écartée de ce sprint, elle reste sous la ligne.`,
  unpinned: (request: string) =>
    `C'est fait : l'épingle de ${request} est retirée ; le code replace la ligne du prochain sprint.`,
  prioritized: (request: string, after: string) => `C'est fait : ${request} passe en ${after}.`,
  cleared: (request: string) => `C'est fait : ${request} retrouve la priorité calculée par le code.`,
  priority,
  undoneMerge: (absorbed: string, needs: number | null) =>
    needs === null
      ? `C'est annulé : ${absorbed} est de retour.`
      : `C'est annulé : ${absorbed} est de retour, avec ${needs === 1 ? "son besoin" : `ses ${needs} besoins`}.`,
  undonePriority: (request: string, before: string | null) =>
    before === null
      ? `C'est annulé : ${request} retrouve la priorité calculée par le code.`
      : `C'est annulé : ${request} retrouve sa priorité d'avant (${before}).`,
  and: "et",
};
