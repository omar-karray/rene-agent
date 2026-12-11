"use client";

import { useQuery } from "@tanstack/react-query";
import { Select, type FieldControl } from "@/components/kit/console/fields";
import { cn } from "@/lib/utils";
import { BENCH } from "../dictionary";
import { SETS_KEY, setsApi, type Folder } from "./api";

/*
 * The sets' folders (owner, 2026-12-11): one level under the sets directory, named by the PO; any language's letters
 * (round 6's root cause: an ASCII-only gate refused « Thèmes clés »), the API alone judges a name. The folder a set
 * goes to (`FolderSelect`: « Edit set », a draft, the generator) is the console's one select style; a folder is made
 * and renamed in the manager's left pane (`manager-places.tsx`, in place).
 */

const W = BENCH.sets.folders;
export const FOLDERS_KEY = [...SETS_KEY, "folders"] as const;
/** A folder name's cap (api/app/bench/sets/files.py `FOLDER_CHARS`). */
export const FOLDER_CHARS = 40;
const NONE = "";

export function useFolders() {
  return useQuery({ queryKey: FOLDERS_KEY, queryFn: setsApi.folders });
}

export function FolderSelect({
  folders,
  value,
  onChange,
  disabled,
  control,
  label = W.pick,
  size,
  className,
}: {
  folders: Folder[];
  value: string | null;
  onChange: (folder: string | null) => void;
  disabled?: boolean;
  size?: "default" | "compact";
  /** The field's id and note, when it sits in a `Field`; else it says its own label. */
  control?: FieldControl;
  label?: string;
  className?: string;
}) {
  return (
    <Select
      {...control}
      size={size}
      aria-label={control ? undefined : label}
      value={value ?? NONE}
      disabled={disabled}
      onChange={(e) => onChange(e.target.value === NONE ? null : e.target.value)}
      className={cn("w-full", className)}
    >
      <option value={NONE}>{W.noFolder}</option>
      {folders.map((f) => (
        <option key={f.name} value={f.name}>
          {f.name}
        </option>
      ))}
    </Select>
  );
}
