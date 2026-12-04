"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronDown, Loader2, Sparkles } from "lucide-react";
import { useLocale } from "@/components/locale";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { api } from "@/lib/api";
import { tokenUsage, type ChatEntry } from "@/lib/assistant";
import { modelFamily, type ActiveLlm, type LlmHealth } from "@/lib/health";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES, formatNumber, formatPercent, formatTokens, type Locale } from "@/lib/i18n/locale";

/*
 * The controls in the bottom row of René's composer, as in Claude Code: on the left, the model that answers (violet:
 * it is the one that writes), a menu to switch it; on the right, beside the send button, the last answer's tokens as
 * the provider reported them, with the detail and the conversation's total on hover. No tokens before a model's
 * answer, nor after a fallback (code wrote it), nor when the provider reported no usage: never an estimate.
 */

const PROVIDERS: readonly ActiveLlm[] = ["local", "mistral", "replay"];

/** The providers' health, shared with the header badge and Réglages (one cache entry, refreshed every 30 s). */
export function useLlmHealth() {
  return useQuery({ queryKey: ["health", "llm"], queryFn: api.llmHealth, refetchInterval: 30_000 });
}

/** The model chip and its menu; nothing until the health is known. */
export function ModelControl() {
  const t = DICTIONARIES[useLocale()];
  const llm = useLlmHealth();
  return llm.data ? <ModelMenu llm={llm.data} t={t} /> : null;
}

/** The last answer's tokens; nothing when there are none to show. */
export function TokenControl({ entries }: { entries: readonly ChatEntry[] }) {
  const locale = useLocale();
  return <TokenMeter entries={entries} locale={locale} t={DICTIONARIES[locale]} />;
}

/** Why a provider cannot chat, or null: replay holds fixed answers; a cloud one waits for pseudonymization (TT.1). */
function refusal(id: ActiveLlm, llm: LlmHealth, t: Dictionary): string | null {
  if (id === "replay") return t.chat.bar.replay;
  return llm.providers.find((p) => p.provider === id)?.locked ? t.chat.bar.locked : null;
}

/**
 * « gemma-4 · Local »: opens the providers, the active one checked with its full model id. Choosing one switches the
 * whole product's model (`PUT /llm/active`, the switch Réglages uses), as the menu says.
 */
function ModelMenu({ llm, t }: { llm: LlmHealth; t: Dictionary }) {
  const b = t.chat.bar;
  const queryClient = useQueryClient();
  const change = useMutation({
    mutationFn: api.setProvider,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["health", "llm"] });
      void queryClient.invalidateQueries({ queryKey: ["health"], exact: true });
    },
  });
  const active = llm.active;
  const model = active === "replay" ? null : (llm.providers.find((p) => p.provider === active)?.model ?? null);
  const name = t.badge.providers[active];
  const label = model ? `${modelFamily(model)} · ${name}` : name;
  return (
    <div className="flex min-w-0 items-center gap-2">
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <button
            type="button"
            aria-label={b.model(label)}
            title={model ?? undefined}
            className="inline-flex h-5 min-w-0 items-center gap-1 rounded-full bg-ai-muted pr-1 pl-1.5 text-[11px] leading-none font-medium text-ai ring-1 ring-ai/15 transition-colors outline-none ring-inset hover:bg-ai/10 focus-visible:ring-2 focus-visible:ring-ai/60 data-[state=open]:bg-ai/10"
          >
            {change.isPending ? (
              <Loader2 className="size-3 shrink-0 animate-spin" aria-hidden />
            ) : (
              <Sparkles className="size-3 shrink-0" aria-hidden />
            )}
            <span className="truncate">{change.isPending ? b.switching : label}</span>
            <ChevronDown className="size-3 shrink-0 opacity-70" aria-hidden />
          </button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="start" side="top" className="w-72">
          <DropdownMenuLabel>{b.menuTitle}</DropdownMenuLabel>
          <DropdownMenuRadioGroup
            value={active}
            onValueChange={(value) => value !== active && change.mutate(value as ActiveLlm)}
          >
            {PROVIDERS.map((id) => {
              const why = refusal(id, llm, t);
              const health = llm.providers.find((p) => p.provider === id);
              const problem = health && health.status !== "ok" && !health.locked ? t.badge.problems[health.status] : null;
              return (
                <DropdownMenuRadioItem key={id} value={id} disabled={why !== null || change.isPending} className="items-start">
                  <span className="flex min-w-0 flex-col gap-0.5">
                    <span>{t.ai.providers[id]}</span>
                    {health && <span className="truncate font-mono text-[11px] text-muted-foreground">{health.model}</span>}
                    {(why ?? problem) && (
                      <span className={problem && !why ? "text-[11px] text-warn" : "text-[11px] text-muted-foreground"}>
                        {why ?? problem}
                      </span>
                    )}
                  </span>
                </DropdownMenuRadioItem>
              );
            })}
          </DropdownMenuRadioGroup>
          <DropdownMenuSeparator />
          <p className="px-2 py-1.5 text-[11px] leading-snug text-muted-foreground">{b.scope}</p>
        </DropdownMenuContent>
      </DropdownMenu>
      {change.isError && (
        <span role="status" className="truncate text-[11px] text-warn" title={change.error.message}>
          {b.switchFailed}
        </span>
      )}
    </div>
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
