"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, FolderPlus, LoaderCircle, X } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { BENCH } from "../dictionary";
import { SETS_KEY, setsApi, type Folder } from "./api";

/*
 * The sets' folders (owner, 2026-12-11): one level under the sets directory, named by the PO. The folder a set goes to
 * (`FolderSelect`: Edit set, a draft, the generator, Move) and the inline form that creates or renames one in the sets
 * panel (`FolderForm`). Round 6's root cause: this form greyed « Create » with an ASCII-only pattern, so a French name
 * (« Thèmes clés ») could never be sent, and the API refused it too. Now the API alone judges the name (letters of
 * any language, NFC), and its refusal is shown here, in place.
 */

const W = BENCH.sets.folders;
const NONE = "__none__"; // a Radix Select item cannot hold the empty string
export const FOLDERS_KEY = [...SETS_KEY, "folders"] as const;
/** A folder name's cap (api/app/bench/sets/files.py `FOLDER_CHARS`). */
export const FOLDER_CHARS = 40;

export function useFolders() {
  return useQuery({ queryKey: FOLDERS_KEY, queryFn: setsApi.folders });
}

/** The name as the API will read it: trimmed, inner spaces folded. */
export const cleanFolder = (name: string) => name.trim().replace(/\s+/g, " ");
/** Whether « Create » / « Rename » may send: a name, a new one. The API alone judges its characters. */
export const canSendFolder = (name: string, renaming: string | null) => cleanFolder(name) !== "" && cleanFolder(name) !== renaming;

export function FolderSelect({
  folders,
  value,
  onChange,
  disabled,
  id,
  label = W.pick,
}: {
  folders: Folder[];
  value: string | null;
  onChange: (folder: string | null) => void;
  disabled?: boolean;
  id?: string;
  label?: string;
}) {
  return (
    <Select value={value ?? NONE} onValueChange={(v) => onChange(v === NONE ? null : v)} disabled={disabled}>
      <SelectTrigger id={id} size="sm" aria-label={label} className="min-w-40 text-xs">
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        <SelectItem value={NONE} className="text-xs">
          {W.noFolder}
        </SelectItem>
        {folders.map((f) => (
          <SelectItem key={f.name} value={f.name} className="text-xs">
            {f.name}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

/** Creates a folder (`renaming` null) or renames one, inline; the API's refusal is said under it. */
export function FolderForm({ renaming, onDone }: { renaming: string | null; onDone: () => void }) {
  const queryClient = useQueryClient();
  const [name, setName] = useState(renaming ?? "");
  const clean = cleanFolder(name);
  const save = useMutation({
    mutationFn: () => (renaming === null ? setsApi.newFolder(clean) : setsApi.renameFolder(renaming, clean)),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: SETS_KEY });
      onDone();
    },
  });
  const ok = canSendFolder(name, renaming);
  return (
    <form
      className="space-y-1"
      onSubmit={(e) => {
        e.preventDefault();
        if (ok && !save.isPending) save.mutate();
      }}
    >
      <div className="flex items-center gap-1.5">
        <Input
          value={name}
          maxLength={FOLDER_CHARS}
          autoFocus
          aria-label={W.name}
          placeholder={W.name}
          aria-invalid={save.isError || undefined}
          onChange={(e) => {
            setName(e.target.value);
            save.reset();
          }}
          onKeyDown={(e) => e.key === "Escape" && onDone()}
          className="h-7 text-xs"
        />
        <Button type="submit" size="xs" disabled={!ok || save.isPending}>
          {save.isPending ? <LoaderCircle className="animate-spin" aria-hidden /> : renaming === null ? <FolderPlus aria-hidden /> : <Check aria-hidden />}
          {renaming === null ? W.create : W.save}
        </Button>
        <Button type="button" size="icon-xs" variant="ghost" aria-label={BENCH.sets.cancel} onClick={onDone}>
          <X aria-hidden />
        </Button>
      </div>
      {save.error ? (
        <p role="alert" className="text-[11px] text-bad">
          {W.refused(save.error.message)}
        </p>
      ) : (
        <p className="text-[11px] text-muted-foreground">{W.rules}</p>
      )}
    </form>
  );
}
