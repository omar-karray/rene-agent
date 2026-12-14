"use client";

import { useMemo, useState } from "react";
import { Ban, GitMerge, MoreHorizontal, Plus } from "lucide-react";
import { useT } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import type { ChangeView } from "@/lib/changes";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatKey, parseKey } from "@/lib/keys";
import { useThemeDetail } from "@/lib/objects";
import { createThemeBody, mergeThemeBody, ready } from "@/lib/po-edits";
import { useRequests, useThemes } from "../catalog";
import { useFeedbackSheet } from "../feedback-sheet";
import { ChangeDialog } from "./change-dialog";
import { DESTRUCTIVE_ITEM, problemOf, problemText } from "./need-edit";

/*
 * A theme's edits (R5, LT.1): « Fusionner avec un autre thème… » and « Supprimer le thème… » in the theme panel's
 * header « ⋯ », and « Nouveau thème » in Analyse's header (the one place outside a panel: there is no theme to open
 * yet). A theme merged away opens the one kept in the panel; a theme deleted leaves the panel's « C'est fait » line
 * with « Annuler ». Only an empty theme deletes: the API's refusal says so in the dialog.
 */

type ThemeDialog = "merge" | "delete";

/** The theme panel's header « ⋯ ». Read from the same query as the panel's body. */
export function ThemeActions({ id }: { id: number }) {
  const t = useT();
  const w = t.changes.po;
  const theme = useThemeDetail(id);
  const [open, setOpen] = useState<ThemeDialog | null>(null);
  if (!theme.data) return null;
  const key = formatKey("theme", id);
  const close = (next: boolean) => !next && setOpen(null);
  return (
    <>
      <DropdownMenu modal={false}>
        <Tooltip>
          <TooltipTrigger asChild>
            <DropdownMenuTrigger asChild>
              <Button variant="ghost" size="icon-sm" className="shrink-0" aria-label={w.theme.more(key)}>
                <MoreHorizontal aria-hidden />
              </Button>
            </DropdownMenuTrigger>
          </TooltipTrigger>
          <TooltipContent>{t.objects.panel.moreActions}</TooltipContent>
        </Tooltip>
        <DropdownMenuContent align="end">
          <DropdownMenuItem onSelect={() => setOpen("merge")}>
            <GitMerge aria-hidden />
            {w.menu.mergeTheme}
          </DropdownMenuItem>
          <DropdownMenuSeparator />
          <DropdownMenuItem className={DESTRUCTIVE_ITEM} onSelect={() => setOpen("delete")}>
            <Ban aria-hidden />
            {w.menu.deleteTheme}
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
      {open === "merge" && <MergeThemeDialog id={id} onOpenChange={close} t={t} />}
      {open === "delete" && (
        <ChangeDialog
          operation="delete_theme"
          subject={key}
          args={{ operation: "delete_theme", theme: id }}
          onOpenChange={close}
          t={t}
        />
      )}
    </>
  );
}

/** The theme a change kept, by its key (« TH-7 »): the one a merge left. */
function keptTheme(view: ChangeView): number | null {
  const key = parseKey(view.detail.destination?.key);
  return key?.type === "theme" ? key.id : null;
}

function MergeThemeDialog({ id, onOpenChange, t }: { id: number; onOpenChange: (open: boolean) => void; t: Dictionary }) {
  const w = t.changes.po.theme;
  const themes = useThemes();
  const sheet = useFeedbackSheet();
  const [other, setOther] = useState<number | null>(null);
  const [keep, setKeep] = useState<"this" | "other">("this");
  const here = formatKey("theme", id);
  const choices = (themes.data ?? []).filter((th) => th.id !== id);
  return (
    <ChangeDialog
      operation="merge_theme"
      subject={here}
      args={mergeThemeBody(id, other, keep)}
      onOpenChange={onOpenChange}
      // This theme merged away: the panel, open already, shows the one kept, which now holds its requests; it never
      // closes by itself (ADR-127, rule 4: only the PO's click opens or closes a panel).
      onApplied={(view) => {
        const kept = keptTheme(view);
        if (kept !== null && kept !== id) sheet?.open({ kind: "theme", id: kept });
      }}
      t={t}
    >
      <label className="flex flex-col gap-1 text-xs text-muted-foreground">
        {w.other}
        <Select value={other === null ? "" : String(other)} onValueChange={(v) => setOther(Number(v))}>
          <SelectTrigger className="w-full text-sm text-foreground">
            <SelectValue placeholder={t.changes.edit.pick} />
          </SelectTrigger>
          <SelectContent className="max-h-72">
            {choices.map((th) => (
              <SelectItem key={th.id} value={String(th.id)} lang="fr">
                {`${formatKey("theme", th.id)} · ${th.label}`}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </label>
      {other !== null && (
        <fieldset className="flex flex-col gap-1.5">
          <legend className="mb-1 text-xs text-muted-foreground">{w.keep}</legend>
          <RadioGroup value={keep} onValueChange={(v) => setKeep(v as "this" | "other")} className="gap-1.5">
            {(["this", "other"] as const).map((side) => (
              <label key={side} htmlFor={`theme-keep-${side}`} className="flex cursor-pointer items-center gap-2 text-sm">
                <RadioGroupItem value={side} id={`theme-keep-${side}`} />
                {w.keepThis(formatKey("theme", side === "this" ? id : other))}
              </label>
            ))}
          </RadioGroup>
        </fieldset>
      )}
    </ChangeDialog>
  );
}

/**
 * « Nouveau thème », Analyse's header action: the dialog, then the new theme shows in the list, no panel opened by
 * itself (ADR-127). The page holds the « C'est fait » line (a `DoneScope` around it, under its header), with « Annuler ».
 */
export function CreateTheme() {
  const t = useT();
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button variant="outline" size="sm" onClick={() => setOpen(true)}>
        <Plus aria-hidden />
        {t.changes.po.create.button}
      </Button>
      {open && <CreateThemeDialog onOpenChange={setOpen} t={t} />}
    </>
  );
}

function CreateThemeDialog({ onOpenChange, t }: { onOpenChange: (open: boolean) => void; t: Dictionary }) {
  const c = t.changes.po.create;
  const requests = useRequests();
  const [label, setLabel] = useState("");
  const [summary, setSummary] = useState("");
  const [filter, setFilter] = useState("");
  const [chosen, setChosen] = useState<number[]>([]);
  const [touched, setTouched] = useState(false);
  const body = createThemeBody(label, chosen, summary);
  const shown = useMemo(() => {
    const words = filter.trim().toLowerCase();
    return (requests.data ?? []).filter(
      (r) => !words || r.title.toLowerCase().includes(words) || formatKey("request", r.id).toLowerCase().includes(words),
    );
  }, [requests.data, filter]);
  const toggle = (id: number, on: boolean) => {
    setChosen((was) => (on ? [...was, id] : was.filter((x) => x !== id)));
    setTouched(true);
  };
  return (
    <ChangeDialog
      operation="create_theme"
      subject=""
      args={ready(body)}
      problem={touched ? problemText(problemOf(body), t) : null}
      onOpenChange={onOpenChange}
      // No panel opens by itself (ADR-127, rule 4): the new theme shows in the list and in « C'est fait ».
      t={t}
    >
      <label className="flex flex-col gap-1 text-xs text-muted-foreground">
        {c.label}
        <Input
          autoFocus
          lang="fr"
          value={label}
          onChange={(e) => {
            setLabel(e.target.value);
            setTouched(true);
          }}
          className="text-sm text-foreground"
        />
      </label>
      <fieldset className="flex min-w-0 flex-col gap-1.5">
        <legend className="mb-1 flex w-full items-baseline justify-between gap-2 text-xs text-muted-foreground">
          <span>{c.requests}</span>
          <span className="tabular-nums">{c.chosen(chosen.length)}</span>
        </legend>
        <Input
          type="search"
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          placeholder={c.search}
          aria-label={c.search}
          className="h-8 text-sm"
        />
        <ul className="scroll-thin flex max-h-56 flex-col overflow-y-auto rounded-md border p-1">
          {shown.length === 0 ? (
            <li className="px-2 py-1.5 text-sm text-muted-foreground">{c.none}</li>
          ) : (
            shown.map((r) => {
              const id = `create-theme-${r.id}`;
              return (
                <li key={r.id}>
                  <label htmlFor={id} className="flex cursor-pointer items-start gap-2 rounded px-2 py-1.5 text-sm hover:bg-muted/60">
                    <Checkbox
                      id={id}
                      checked={chosen.includes(r.id)}
                      onCheckedChange={(on) => toggle(r.id, on === true)}
                      className="mt-0.5"
                    />
                    <span className="font-mono text-xs text-muted-foreground tabular-nums">{formatKey("request", r.id)}</span>
                    <span className="min-w-0 flex-1" lang="fr">
                      {r.title}
                    </span>
                    <span className="shrink-0 font-mono text-[11px] text-muted-foreground">
                      {r.theme_id === null ? c.outside : formatKey("theme", r.theme_id)}
                    </span>
                  </label>
                </li>
              );
            })
          )}
        </ul>
      </fieldset>
      <label className="flex flex-col gap-1 text-xs text-muted-foreground">
        {c.summary}
        <Textarea lang="fr" rows={2} value={summary} onChange={(e) => setSummary(e.target.value)} className="min-h-0 text-sm text-foreground md:text-sm" />
      </label>
    </ChangeDialog>
  );
}
