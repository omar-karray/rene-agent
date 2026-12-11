"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FolderPlus, LoaderCircle } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { BENCH } from "../dictionary";
import { SETS_KEY, setsApi, type Folder } from "./api";

/*
 * The sets' folders (owner, 2026-12-11): one level under the sets directory, named by the PO. The list's groups
 * (`sets-card.tsx`), the folder a set goes to (Edit set, the generator, the import, a conversation: `FolderSelect`),
 * and the small dialog that creates or renames one (`FolderDialog`). The API checks the name and says what it refuses.
 */

const W = BENCH.sets.folders;
const NONE = "__none__"; // a Radix Select item cannot hold the empty string
export const FOLDERS_KEY = [...SETS_KEY, "folders"] as const;
/** A folder's name as the API takes it (`files.FOLDER`). */
export const FOLDER_NAME = /^[A-Za-z0-9][A-Za-z0-9 _-]{0,39}$/;

export function useFolders() {
  return useQuery({ queryKey: FOLDERS_KEY, queryFn: setsApi.folders });
}

export function FolderSelect({
  folders,
  value,
  onChange,
  disabled,
  id,
}: {
  folders: Folder[];
  value: string | null;
  onChange: (folder: string | null) => void;
  disabled?: boolean;
  id?: string;
}) {
  return (
    <Select value={value ?? NONE} onValueChange={(v) => onChange(v === NONE ? null : v)} disabled={disabled}>
      <SelectTrigger id={id} size="sm" aria-label={W.pick} className="min-w-40 text-xs">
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

/** Creates a folder (`renaming` null) or renames one. */
export function FolderDialog({
  open,
  onOpenChange,
  renaming,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  renaming: string | null;
}) {
  const queryClient = useQueryClient();
  const [name, setName] = useState(renaming ?? "");
  const clean = name.trim().replace(/\s+/g, " ");
  const save = useMutation({
    mutationFn: () => (renaming === null ? setsApi.newFolder(clean) : setsApi.renameFolder(renaming, clean)),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: SETS_KEY });
      onOpenChange(false);
    },
  });
  const ok = FOLDER_NAME.test(clean) && clean !== renaming;
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent closeLabel={BENCH.sets.close} className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{renaming === null ? W.newTitle : W.renameTitle(renaming)}</DialogTitle>
          <DialogDescription>{W.description}</DialogDescription>
        </DialogHeader>
        <form
          className="space-y-3"
          onSubmit={(e) => {
            e.preventDefault();
            if (ok && !save.isPending) save.mutate();
          }}
        >
          <Input
            value={name}
            maxLength={40}
            autoFocus
            aria-label={W.name}
            aria-invalid={save.isError || undefined}
            onChange={(e) => {
              setName(e.target.value);
              save.reset();
            }}
          />
          {save.error && (
            <p role="alert" className="text-xs text-bad">
              {save.error.message}
            </p>
          )}
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
              {BENCH.sets.cancel}
            </Button>
            <Button type="submit" disabled={!ok || save.isPending}>
              {save.isPending ? <LoaderCircle className="animate-spin" aria-hidden /> : <FolderPlus aria-hidden />}
              {renaming === null ? W.create : W.save}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
