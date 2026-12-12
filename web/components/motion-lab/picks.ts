import { shortLabel, variant, type Shape, type VariantId } from "./variants";

/*
 * « Mes choix »: the owner's one pick per moment, defaulting to the designer's recommendations, kept in this browser
 * (localStorage) and said as one line to copy (`intro=intro-relay working=thinking-g …`). Pure: the lab's store and its
 * screens read it; the tests check it without a browser.
 */

/** What the product shows today at 16 px while René works (`ReneMark`, globals.css: the slow wave). */
export const TODAY = "today";
/** No motion at all for an extra. */
export const NONE = "none";

export type Choice = VariantId | typeof TODAY | typeof NONE;

export type MomentId = "intro" | "working" | "small" | "waiting" | "small-waiting" | "sent" | "hover";

export type Moment = {
  id: MomentId;
  /** In the switcher's label and the summary's legend. */
  title: string;
  /** The mark it plays on. */
  shape: Shape;
  options: readonly Choice[];
  /** The designer's pick, shown « recommandé ». */
  recommended: Choice;
};

export const MOMENTS: readonly Moment[] = [
  {
    id: "intro",
    title: "Intro",
    shape: "eight",
    options: ["intro-unfold", "intro-turn", "intro-draw", "intro-relay"],
    recommended: "intro-relay",
  },
  { id: "working", title: "Working (eight)", shape: "eight", options: ["thinking-g", "waiting-b"], recommended: "thinking-g" },
  {
    id: "small",
    title: "Working, small (four)",
    shape: "four",
    options: ["small-fs45", "small-fs90", "waiting-small-wave", TODAY],
    recommended: "small-fs45",
  },
  { id: "waiting", title: "Waiting (eight)", shape: "eight", options: ["waiting-b", "thinking-g"], recommended: "waiting-b" },
  {
    id: "small-waiting",
    title: "Waiting, small (four)",
    shape: "four",
    options: ["waiting-small-wave", "small-fs45", "small-fs90"],
    recommended: "waiting-small-wave",
  },
  { id: "sent", title: "Sent", shape: "four", options: ["extra-sent", NONE], recommended: "extra-sent" },
  { id: "hover", title: "Launcher hover", shape: "four", options: ["extra-hover", NONE], recommended: "extra-hover" },
];

export type Picks = Readonly<Record<MomentId, Choice>>;

export function moment(id: MomentId): Moment {
  const found = MOMENTS.find((m) => m.id === id);
  if (!found) throw new Error(`no moment ${id}`);
  return found;
}

export const RECOMMENDED: Picks = Object.fromEntries(MOMENTS.map((m) => [m.id, m.recommended])) as Record<MomentId, Choice>;

/** The one line the owner copies: every moment in order, `moment=id`. */
export function summary(picks: Picks): string {
  return MOMENTS.map((m) => `${m.id}=${picks[m.id]}`).join(" ");
}

export const PICKS_STORAGE_KEY = "rene.motion-lab.picks.v1";

/** The stored picks, each checked against its moment's options; anything unknown or missing is the recommended one. */
export function parsePicks(raw: string | null): Picks {
  let stored: unknown = null;
  try {
    stored = raw ? JSON.parse(raw) : null;
  } catch {
    stored = null;
  }
  const record = stored !== null && typeof stored === "object" ? (stored as Record<string, unknown>) : {};
  return Object.fromEntries(
    MOMENTS.map((m) => {
      const value = record[m.id];
      return [m.id, m.options.includes(value as Choice) ? (value as Choice) : m.recommended];
    }),
  ) as Record<MomentId, Choice>;
}

/** A choice's words on its switcher button. */
export function choiceLabel(momentId: MomentId, choice: Choice): string {
  if (choice === TODAY) return "Today's";
  if (choice === NONE) return "None";
  // The small working loop's wave is the waiting wave, named by its shape here (the brief's « wave »).
  if (momentId === "small" && choice === "waiting-small-wave") return "Wave";
  return shortLabel(variant(choice));
}

/** The variant a choice plays, or none (`today` is drawn by the product's own component; `none` is still). */
export function variantOf(choice: Choice): VariantId | null {
  return choice === TODAY || choice === NONE ? null : choice;
}
