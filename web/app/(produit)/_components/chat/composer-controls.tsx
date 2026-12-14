"use client";

import { useQuery } from "@tanstack/react-query";
import { ChevronDown } from "lucide-react";
import { ReneMark } from "@/components/kit/rene-mark";
import { useLocale } from "@/components/locale";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { api } from "@/lib/api";
import { tokenUsage, type ChatEntry } from "@/lib/assistant";
import { parseChoiceValue } from "@/lib/chat-choice";
import { setChatModel, useChatModel } from "@/lib/chat-model";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES, formatNumber, formatPercent, formatTokens, type Locale } from "@/lib/i18n/locale";
import { DEFAULT_VALUE, modelMenu, type ModelMenuView } from "@/lib/model-menu";
import { COMPACT_WORDS } from "./skill-icons";

/*
 * The controls in the bottom row of René's composer, as in Claude Code: on the left, the model that answers (violet:
 * it is the one that writes), a menu to switch it; on the right, beside the send button, the last answer's tokens as
 * the provider reported them, with the detail and the conversation's total on hover. No tokens before a model's
 * answer, nor after a fallback (code wrote it), nor when the provider reported no usage: never an estimate.
 */

/** The providers' health, shared with the header badge and Réglages (one cache entry, refreshed every 30 s). */
export function useLlmHealth() {
  return useQuery({ queryKey: ["health", "llm"], queryFn: api.llmHealth, refetchInterval: 30_000 });
}

/** The last answer's tokens; nothing when there are none to show. */
export function TokenControl({ entries }: { entries: readonly ChatEntry[] }) {
  const locale = useLocale();
  return <TokenMeter entries={entries} locale={locale} t={DICTIONARIES[locale]} />;
}

export type ModelChipModel = { view: ModelMenuView; choose: (value: string) => void };

/**
 * The model chip's state: the providers' health and the PO's choice for this browser (`chat-model.ts`, ADR-062, TC.14);
 * the rules are `lib/model-menu.ts`. Null until the health is first known. While a turn runs the choices wait, as the
 * skill chip's do. A choice changes nothing else: the batches follow the console, as the menu says.
 */
export function useModelChip(running: boolean, t: Dictionary): ModelChipModel | null {
  const llm = useLlmHealth();
  const choice = useChatModel();
  const view = modelMenu(
    { health: llm.data ?? (llm.isError ? "failed" : "loading"), choice, running },
    t.chat.modelMenu,
    { hosts: t.ai.hosts, chips: t.badge.providers, problems: t.badge.problems },
  );
  if (view === null) return null;
  return {
    view,
    choose: (next) => {
      if (view.locked === null && next !== view.value) setChatModel(parseChoiceValue(next));
    },
  };
}

/**
 * « gemma-4 · Local ▾ »: the model that answers, violet (it writes). Its menu is the skill menu's sibling: same anchor
 * above the chip, surface, type and spacing; « Par défaut » (the console's choice), then the models grouped by where
 * they run, each with its name, its id and its host; a provider that cannot answer is closed with its reason; the hint.
 */
export function ModelChip({
  chip,
  t,
  open,
  onOpenChange,
}: {
  chip: ModelChipModel;
  t: Dictionary;
  /** The menu held open from outside (the limit notice's « Changer de modèle », rev 3); uncontrolled without it. */
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
}) {
  const w = t.chat.modelMenu;
  const { view } = chip;
  const closed = view.locked !== null;
  return (
    <DropdownMenu open={open} onOpenChange={onOpenChange}>
      <DropdownMenuTrigger asChild>
        <button
          type="button"
          aria-label={view.ariaLabel}
          title={view.title ?? view.label}
          className="inline-flex h-5 min-w-0 items-center gap-1 rounded-full bg-ai-muted pr-1 pl-1.5 text-[11px] leading-5 font-medium text-ai ring-1 ring-ai/15 transition-colors outline-none ring-inset hover:bg-ai/10 focus-visible:ring-2 focus-visible:ring-ai/60 data-[state=open]:bg-ai/10"
        >
          <ReneMark size={12} tone="current" />
          {/* Narrow, the model's name stays; where it runs goes (owner, 2026-12-12). */}
          <span className="truncate">
            {view.name}
            {view.where && <span className={COMPACT_WORDS}> · {view.where}</span>}
          </span>
          <ChevronDown className="size-3 shrink-0 opacity-70" aria-hidden />
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start" side="top" className="w-80">
        <DropdownMenuLabel>{w.menuTitle}</DropdownMenuLabel>
        {closed && (
          <p role="status" className="px-2 pb-1.5 text-[11px] leading-snug text-muted-foreground">
            {view.locked}
          </p>
        )}
        {view.listLine ? (
          <p role="status" className="px-2 py-1.5 text-xs text-muted-foreground">
            {view.listLine}
          </p>
        ) : (
          <DropdownMenuRadioGroup value={view.value} onValueChange={chip.choose}>
            {view.byDefault && (
              <DropdownMenuRadioItem value={DEFAULT_VALUE} disabled={view.byDefault.disabled} className="items-start">
                <span className="flex min-w-0 flex-col gap-0.5">
                  <span className="font-medium">{w.byDefault}</span>
                  <span className="text-[11px] leading-snug text-muted-foreground">{view.byDefault.line}</span>
                </span>
              </DropdownMenuRadioItem>
            )}
            {view.groups.map((group) => (
              <DropdownMenuGroup key={group.place} aria-label={group.heading}>
                <DropdownMenuLabel className="pt-2 pb-0.5 text-[11px] font-normal" aria-hidden>
                  {group.heading}
                </DropdownMenuLabel>
                {group.options.map((o) => (
                  <DropdownMenuRadioItem key={o.value} value={o.value} disabled={o.disabled} className="items-start">
                    <span className="flex min-w-0 flex-col gap-0.5">
                      <span className="flex min-w-0 items-baseline gap-2">
                        <span className="shrink-0 font-medium">{o.name}</span>
                        <span className="truncate font-mono text-[11px] text-muted-foreground">{o.id}</span>
                      </span>
                      <span className="text-[11px] leading-snug text-muted-foreground">{o.line}</span>
                    </span>
                  </DropdownMenuRadioItem>
                ))}
              </DropdownMenuGroup>
            ))}
          </DropdownMenuRadioGroup>
        )}
        <DropdownMenuSeparator />
        <p className="px-2 py-1.5 text-[11px] leading-snug text-muted-foreground">{view.hint}</p>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

/** « 1,8 k jetons », with a ring for how full the context got when (and only when) the API knows the window. */
function TokenMeter({ entries, locale, t }: { entries: readonly ChatEntry[]; locale: Locale; t: Dictionary }) {
  const usage = tokenUsage(entries);
  if (!usage) return null;
  const b = t.chat.bar;
  const { last, total, answers } = usage;
  const short = formatTokens(last.input_tokens + last.output_tokens, locale);
  const whole = (n: number) => formatNumber(n, locale, 0);
  const { context_tokens: used, context_window: size } = last;
  const context = used !== null && size ? { used, size, share: Math.min(1, used / size) } : null;
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <button
          type="button"
          aria-label={b.tokensLabel(short)}
          className="inline-flex h-6 shrink-0 items-center gap-1.5 rounded-md px-1.5 text-[11px] text-muted-foreground tabular-nums transition-colors outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring/50"
        >
          {context && <ContextRing share={context.share} />}
          {b.tokens(short)}
        </button>
      </TooltipTrigger>
      <TooltipContent side="top" align="end" sideOffset={4}>
        <div className="flex flex-col gap-0.5 tabular-nums">
          <p className="font-medium">{b.last}</p>
          <p>
            {b.inOut(whole(last.input_tokens), whole(last.output_tokens))} · {b.calls(last.calls)}
          </p>
          {context && (
            <p>{b.context(whole(context.used), whole(context.size), formatPercent(context.share, locale))}</p>
          )}
          <p className="mt-1.5 font-medium">{b.total}</p>
          <p>{b.totalValue(formatTokens(total, locale), answers)}</p>
          <p className="mt-1.5 opacity-70">{b.reported}</p>
        </div>
      </TooltipContent>
    </Tooltip>
  );
}

function ContextRing({ share }: { share: number }) {
  const radius = 5;
  const length = 2 * Math.PI * radius;
  return (
    <svg viewBox="0 0 14 14" className="size-3.5 -rotate-90" aria-hidden>
      <circle cx="7" cy="7" r={radius} fill="none" strokeWidth="2" className="stroke-foreground/15" />
      <circle
        cx="7"
        cy="7"
        r={radius}
        fill="none"
        strokeWidth="2"
        strokeLinecap="round"
        strokeDasharray={length}
        strokeDashoffset={length * (1 - share)}
        className="stroke-current"
      />
    </svg>
  );
}
