/**
 * The sets card's groups (owner, 2026-12-11): the PO's folders (each, even empty, by name), then the sets in no
 * folder, then the lead's sets (golden and resolved, read-only: they keep their place), each newest first as the API
 * lists them. The older versions of the lead's sets show only on demand, but the one in use always. Pure.
 */
import type { Folder, SetSummary } from "./api";

export type GroupKind = "folder" | "none" | "lead";
export type SetGroup = { key: string; kind: GroupKind; name: string | null; sets: SetSummary[]; folder: Folder | null };

export function setGroups(sets: readonly SetSummary[], folders: readonly Folder[], show: { older: boolean; inUse: string | null }): SetGroup[] {
  const listed = sets.filter((s) => show.older || !s.superseded || s.set === show.inUse);
  const groups: SetGroup[] = folders.map((f) => ({
    key: `folder:${f.name}`,
    kind: "folder",
    name: f.name,
    folder: f,
    sets: listed.filter((s) => s.folder === f.name),
  }));
  const known = new Set(folders.map((f) => f.name));
  const loose = listed.filter((s) => !s.folder || !known.has(s.folder));
  const none = loose.filter((s) => !s.read_only);
  const lead = loose.filter((s) => s.read_only);
  if (none.length) groups.push({ key: "none", kind: "none", name: null, folder: null, sets: none });
  if (lead.length) groups.push({ key: "lead", kind: "lead", name: null, folder: null, sets: lead });
  return groups;
}
