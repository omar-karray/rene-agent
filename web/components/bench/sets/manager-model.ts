/**
 * The sets manager's rules (round 7), pure: what its left pane lists (All sets, the drafts, each folder, the sets in
 * none, the lead's), which sets the right pane shows for a place and a search, where a set came from, what a drag
 * carries and where it may land, and the selection's ticks. The components only draw what these say.
 */
import type { Folder, SetSummary } from "./api";

/** A place of the left pane: every set, the drafts, a folder by name, the sets in none, the lead's. */
export type PlaceKey = "all" | "drafts" | "none" | "lead" | `folder:${string}`;
export type PlaceKind = "all" | "drafts" | "folder" | "none" | "lead";
export type Place = {
  key: PlaceKey;
  kind: PlaceKind;
  /** The folder's name (a `folder` place), else null. */
  name: string | null;
  count: number;
  /** A drop target: where a dragged set may go (a folder, or out of any). */
  droppable: boolean;
};

/** Where a set came from, as its row says it. */
export type SetSource = "lead" | "conversation" | "imported" | "copy" | "generated";

export const folderKey = (name: string): PlaceKey => `folder:${name}`;

/** The lead's older versions hide unless asked; the one in use always shows. */
export function listed(sets: readonly SetSummary[], show: { older: boolean; inUse: string | null }): SetSummary[] {
  return sets.filter((s) => show.older || !s.superseded || s.set === show.inUse);
}

/** The left pane: All sets, the drafts when any, each folder (even empty), the sets in none, the lead's. */
export function places(sets: readonly SetSummary[], folders: readonly Folder[], drafts: number): Place[] {
  const known = new Set(folders.map((f) => f.name));
  const mine = sets.filter((s) => !s.read_only);
  const out: Place[] = [{ key: "all", kind: "all", name: null, count: sets.length, droppable: false }];
  if (drafts > 0) out.push({ key: "drafts", kind: "drafts", name: null, count: drafts, droppable: false });
  for (const f of folders) {
    out.push({ key: folderKey(f.name), kind: "folder", name: f.name, count: mine.filter((s) => s.folder === f.name).length, droppable: true });
  }
  out.push({ key: "none", kind: "none", name: null, count: mine.filter((s) => !s.folder || !known.has(s.folder)).length, droppable: true });
  const lead = sets.filter((s) => s.read_only).length;
  if (lead > 0) out.push({ key: "lead", kind: "lead", name: null, count: lead, droppable: false });
  return out;
}

const matches = (s: SetSummary, words: string[]) => {
  const hay = `${s.title ?? ""} ${s.set} ${s.folder ?? ""} ${s.source ?? ""}`.toLowerCase();
  return words.every((w) => hay.includes(w));
};

/** The sets a place holds, narrowed by the search (every word, in the title, id, folder or lead source). */
export function setsOf(sets: readonly SetSummary[], folders: readonly Folder[], key: PlaceKey, search: string): SetSummary[] {
  const known = new Set(folders.map((f) => f.name));
  const inPlace = sets.filter((s) => {
    if (key === "all") return true;
    if (key === "lead") return Boolean(s.read_only);
    if (s.read_only) return false;
    if (key === "none") return !s.folder || !known.has(s.folder);
    if (key === "drafts") return false;
    return s.folder === key.slice("folder:".length);
  });
  const words = search.trim().toLowerCase().split(/\s+/).filter(Boolean);
  return words.length ? inPlace.filter((s) => matches(s, words)) : inPlace;
}

export function sourceOf(s: SetSummary): SetSource {
  if (s.read_only) return "lead";
  if (s.thread) return "conversation";
  if (s.imported) return "imported";
  if (s.copy_of) return "copy";
  return "generated";
}

/** Where a drop on this place sends the sets: a folder's name, null for out of any; undefined, not a target. */
export function dropFolder(place: Place): string | null | undefined {
  if (!place.droppable) return undefined;
  return place.kind === "folder" ? place.name : null;
}

/** The sets a drag carries: the ticked ones when the dragged row is ticked, else that row alone. */
export function dragged(id: string, ticked: ReadonlySet<string>): string[] {
  return ticked.has(id) ? [...ticked] : [id];
}

/** The drag's own data type, so a drop of anything else (text, a file) is ignored. */
export const DRAG_TYPE = "application/x-bench-sets";

/** The sets a drop would really move: those not already in that folder. */
export function toMove(ids: readonly string[], sets: readonly SetSummary[], folder: string | null): string[] {
  const where = new Map(sets.map((s) => [s.set, s.folder ?? null]));
  return ids.filter((id) => where.has(id) && where.get(id) !== folder);
}

/** A tick flipped. */
export function ticked(current: ReadonlySet<string>, id: string): Set<string> {
  const next = new Set(current);
  if (!next.delete(id)) next.add(id);
  return next;
}

/** « Select all » on the rows shown: all of them ticked, or, when they all are, none. The lead's never tick. */
export function tickAll(current: ReadonlySet<string>, rows: readonly SetSummary[]): Set<string> {
  const ids = rows.filter((s) => !s.read_only).map((s) => s.set);
  const all = ids.length > 0 && ids.every((id) => current.has(id));
  const next = new Set(current);
  for (const id of ids) {
    if (all) next.delete(id);
    else next.add(id);
  }
  return next;
}

/** The ticks still standing once the list changed (a set deleted or gone): only ids still listed and writable. */
export function stillTicked(current: ReadonlySet<string>, sets: readonly SetSummary[]): Set<string> {
  const writable = new Set(sets.filter((s) => !s.read_only).map((s) => s.set));
  return new Set([...current].filter((id) => writable.has(id)));
}

/** Why a folder cannot be deleted now (it holds sets), or null. */
export function folderKept(place: Place): number | null {
  return place.kind === "folder" && place.count > 0 ? place.count : null;
}
