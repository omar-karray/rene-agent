"use client";

import { useRef, useState, type ReactNode } from "react";
import { Input } from "@/components/ui/input";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useT } from "@/components/locale";
import type { NeedKind } from "@/lib/changes";
import { searchRequests, type RouteDraft } from "@/lib/analysis-steps";
import type { Route } from "@/lib/guided";
import { formatKey } from "@/lib/keys";
import { cn } from "@/lib/utils";
import { AiText } from "../ai";
import { RefChips } from "../chat/refs";
import { PanelChip } from "../object-chip";
import { useRequests, useThemes } from "../catalog";

/*
 * Where one need goes (the two-step analysis, ADR-127, board 4 pick A and board 6), one choice of four: the suggested
 * route on top (René's request, « peut rejoindre » and his why, in his violet; on the panel, code's, and « reste dans
 * REQ-n » for a need already in it; or « Déjà possible » with the documentation it cites, for a need it answers), another
 * request (searched by key or words: the need's kind first, with its evidence count), a new request (a feature or a bug,
 * its title: René's draft or the PO's), or nowhere for now (« Plus tard » | « Sans suite »); a theme for a new request,
 * optional. On the panel, the nearest other request comes second (`near`). The same picker on René's routes card and
 * in the panel; controlled: the card sends each choice at once (a turn of the thread), the panel keeps it until
 * « Ranger ».
 */

/** The route a saved `Route` is, as the picker holds it. */
export function draftOf(route: Route): RouteDraft {
  return {
    to: route.to,
    ...(route.request !== null ? { request: route.request } : {}),
    ...(route.kind !== null ? { kind: route.kind } : {}),
    ...(route.title !== null ? { title: route.title } : {}),
    ...(route.theme !== null ? { theme: route.theme } : {}),
  };
}

export type { RouteDraft };

type Option = "rene" | "near" | "another" | "new" | "nowhere";

export function RoutePicker({
  kind,
  statement,
  suggested = null,
  why = null,
  value,
  onChange,
  disabled = false,
  id,
  current = null,
  near = null,
  cited = [],
  byCode = false,
}: {
  /** The need's own kind: the requests of it come first, and a new request starts as it. */
  kind: NeedKind;
  /** The need's sentence: a new request's first title when there is no other. */
  statement: string;
  /** René's route, when he proposed one (the routes card); none: the PO routes alone (the panel's « à traiter »). */
  suggested?: Route | null;
  /** René's one sentence on why, under his request. */
  why?: string | null;
  value: RouteDraft | null;
  onChange: (route: RouteDraft) => void;
  disabled?: boolean;
  /** For the labels: unique per picker on the page. */
  id: string;
  /** The request the need is in now (the panel): the suggested route to it reads « reste dans ». */
  current?: number | null;
  /** The nearest other request (the panel), offered beside the suggested route. */
  near?: number | null;
  /** The documentation sections an `answered` route cites (`wiki:<id>`). */
  cited?: readonly number[];
  /** The suggested route is code's (the panel), not René's: a new request's title is the need's own words. */
  byCode?: boolean;
}) {
  const t = useT();
  const w = t.chat.guided.stage;
  const requests = useRequests();
  const themes = useThemes(value?.to === "new");
  const reneRequest = suggested?.to === "request" ? suggested.request : null;
  const answered = suggested?.to === "answered" ? suggested : null;
  const nearRequest = near !== null && near !== reneRequest ? near : null;
  const shown: Option | "" =
    value === null
      ? ""
      : value.to === "request"
        ? value.request === reneRequest
          ? "rene"
          : value.request === nearRequest
            ? "near"
            : "another"
        : value.to === "answered"
          ? "rene"
          : value.to === "new"
            ? "new"
            : "nowhere";
  // « Une autre demande » is open before a request is picked: the search waits for one.
  const [searching, setSearching] = useState(false);
  const option: Option | "" = searching ? "another" : shown;
  const [words, setWords] = useState("");
  // The title as typed, until it is sent (blur or Enter); else the route's own.
  const [typing, setTyping] = useState<string | null>(null);
  const title = typing ?? value?.title ?? suggested?.title ?? statement;
  const dropTyping = useRef(false);

  const pick = (next: Option) => {
    setSearching(next === "another");
    if (next === "rene" && reneRequest !== null) onChange({ to: "request", request: reneRequest });
    else if (next === "rene" && answered) onChange({ to: "answered" });
    else if (next === "near" && nearRequest !== null) onChange({ to: "request", request: nearRequest });
    else if (next === "new") {
      const rene = suggested?.to === "new" ? suggested : null;
      onChange({
        to: "new",
        kind: value?.kind ?? rene?.kind ?? kind,
        title: value?.title ?? rene?.title ?? statement,
        theme: value?.theme,
      });
    } else if (next === "nowhere") onChange({ to: suggested?.to === "excluded" ? "excluded" : "later" });
  };
  const found = searchRequests(
    (requests.data ?? []).filter((r) => r.id !== reneRequest && r.id !== nearRequest),
    kind,
    words,
  );
  const radio = (o: Option, label: ReactNode) => (
    <label htmlFor={`${id}-${o}`} className={cn("flex cursor-pointer items-start gap-2 text-xs", disabled && "cursor-default")}>
      <RadioGroupItem value={o} id={`${id}-${o}`} className="mt-px" disabled={disabled} />
      <span className="min-w-0">{label}</span>
    </label>
  );
  const isNew = value?.to === "new";
  const newKind = isNew ? (value.kind ?? kind) : kind;
  return (
    <div className="flex min-w-0 flex-col gap-2">
      <RadioGroup
        value={option}
        onValueChange={(v) => pick(v as Option)}
        aria-label={w.destination}
        className="min-w-0 gap-2 [&>*]:min-w-0"
      >
        {answered && (
          <div className="flex flex-col gap-1">
            {radio("rene", w.answered[answered.resolution ?? "exists"])}
            <div className="flex min-w-0 flex-col gap-1 pl-6">
              {why && (
                <AiText lang="fr" className="text-xs break-words">
                  {why}
                </AiText>
              )}
              {cited.length > 0 && <RefChips refs={cited.map((c) => ({ type: "wiki" as const, id: c }))} />}
              <span className="text-[11px] text-muted-foreground">{w.answeredHint}</span>
            </div>
          </div>
        )}
        {reneRequest !== null && (
          <div className="flex flex-col gap-1">
            {radio("rene", reneRequest === current ? w.stays : w.canJoin)}
            <div className="flex min-w-0 flex-col gap-1 pl-6">
              <PanelChip type="request" id={reneRequest} className="max-w-full min-w-0 self-start" />
              {why && (
                <AiText lang="fr" className="text-xs break-words">
                  {why}
                </AiText>
              )}
            </div>
          </div>
        )}
        {nearRequest !== null && (
          <div className="flex flex-col gap-1">
            {radio("near", w.canJoin)}
            <PanelChip type="request" id={nearRequest} className="ml-6 max-w-full min-w-0 self-start" />
          </div>
        )}
        <div className="flex flex-col gap-1.5">
          {radio("another", `${w.another} (${w.anotherHint})`)}
          {option === "another" && (
            <div className="flex min-w-0 flex-col gap-1 pl-6">
              <Input
                lang="fr"
                autoFocus={searching}
                value={words}
                placeholder={w.anotherHint}
                aria-label={w.another}
                disabled={disabled}
                onChange={(e) => setWords(e.target.value)}
                className="h-7 text-xs"
              />
              <ul className="flex flex-col overflow-hidden rounded-md border">
                {found.length === 0 && <li className="px-2 py-1.5 text-xs text-muted-foreground">{w.noMatch}</li>}
                {found.map((r) => {
                  const on = value?.to === "request" && value.request === r.id;
                  return (
                    <li key={r.id}>
                      <button
                        type="button"
                        disabled={disabled}
                        aria-pressed={on}
                        onClick={() => {
                          setSearching(false);
                          onChange({ to: "request", request: r.id });
                        }}
                        className={cn(
                          "flex w-full flex-col items-start gap-0.5 px-2 py-1.5 text-left text-xs outline-none hover:bg-muted focus-visible:bg-muted",
                          on && "bg-muted",
                        )}
                      >
                        <span className="flex w-full min-w-0 gap-1.5" lang="fr">
                          <span className="shrink-0 font-mono text-[11px] text-muted-foreground">{formatKey("request", r.id)}</span>
                          <span className="truncate">{r.title}</span>
                        </span>
                        <span className="text-[11px] text-muted-foreground">
                          {t.catalogue[r.kind]} · {w.evidence(r.evidence_count)}
                        </span>
                      </button>
                    </li>
                  );
                })}
              </ul>
            </div>
          )}
          {option !== "another" && shown === "another" && value?.request !== undefined && (
            <PanelChip type="request" id={value.request} className="ml-6 max-w-full min-w-0 self-start" />
          )}
        </div>
        <div className="flex flex-col gap-1.5">
          {radio("new", w.newOne)}
          {isNew && (
            <div className="flex flex-col gap-1.5 pl-6">
              <div className="flex items-center gap-2 text-[11px] text-muted-foreground">
                {w.kindLabel}
                <Segmented
                  value={newKind}
                  options={(["feature", "bug"] as const).map((k) => ({ value: k, label: t.catalogue[k] }))}
                  disabled={disabled}
                  onChange={(k) => onChange({ ...value, kind: k })}
                />
              </div>
              <label className="flex flex-col gap-0.5 text-[11px] text-muted-foreground">
                {w.titleBy(!byCode && suggested?.to === "new" && value.title === suggested.title)}
                <Input
                  lang="fr"
                  value={title}
                  disabled={disabled}
                  onChange={(e) => setTyping(e.target.value)}
                  onBlur={() => {
                    const dropped = dropTyping.current;
                    dropTyping.current = false;
                    setTyping(null);
                    if (!dropped && title.trim() && title !== value.title) onChange({ ...value, title: title.trim() });
                  }}
                  onKeyDown={(e) => {
                    dropTyping.current = e.key === "Escape";
                    if (e.key === "Enter" || e.key === "Escape") e.currentTarget.blur();
                  }}
                  className="h-7 text-xs text-foreground"
                />
              </label>
            </div>
          )}
        </div>
        <div className="flex flex-col gap-1.5">
          {radio("nowhere", w.nowhere)}
          {value !== null && (value.to === "later" || value.to === "excluded") && (
            <div className="pl-6">
              <Segmented
                value={value.to}
                options={[
                  { value: "later" as const, label: w.later },
                  { value: "excluded" as const, label: t.changes.po.release.excluded },
                ]}
                disabled={disabled}
                onChange={(to) => onChange({ to })}
              />
            </div>
          )}
        </div>
      </RadioGroup>
      {isNew && (
        <div className="flex items-center gap-2 border-t pt-2 text-[11px] text-muted-foreground">
          <span className="shrink-0">{w.theme}</span>
          <Select
            value={value.theme === undefined ? "none" : String(value.theme)}
            onValueChange={(v) => onChange({ ...value, theme: v === "none" ? undefined : Number(v) })}
            disabled={disabled}
          >
            <SelectTrigger size="sm" className="h-7 min-w-0 flex-1 text-xs" aria-label={w.theme}>
              <SelectValue />
            </SelectTrigger>
            <SelectContent className="max-h-72">
              <SelectItem value="none" className="text-xs">
                {w.themeNone}
              </SelectItem>
              {(themes.data ?? []).map((th) => (
                <SelectItem key={th.id} value={String(th.id)} className="text-xs" lang="fr">
                  {formatKey("theme", th.id)} · {th.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      )}
    </div>
  );
}

/** Two small toggles, one on (a new request's kind; « Plus tard » | « Sans suite »). */
function Segmented<V extends string>({
  value,
  options,
  disabled,
  onChange,
}: {
  value: V;
  options: readonly { value: V; label: string }[];
  disabled: boolean;
  onChange: (value: V) => void;
}) {
  return (
    <span className="inline-flex gap-1">
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          aria-pressed={o.value === value}
          disabled={disabled}
          onClick={() => o.value !== value && onChange(o.value)}
          className={cn(
            "rounded-md border px-2 py-0.5 text-xs outline-none focus-visible:ring-2 focus-visible:ring-ring/50",
            o.value === value
              ? "border-foreground/40 bg-muted text-foreground"
              : "border-transparent text-muted-foreground hover:text-foreground",
          )}
        >
          {o.label}
        </button>
      ))}
    </span>
  );
}
