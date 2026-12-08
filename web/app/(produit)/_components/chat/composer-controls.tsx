"use client";

import { useQuery } from "@tanstack/react-query";
import { ChevronDown, Sparkles } from "lucide-react";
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
import { choiceValue, parseChoiceValue } from "@/lib/chat-choice";
import { setChatModel, useChatModel } from "@/lib/chat-model";
import {
  allowedModels,
  chatModel,
  chatProvider,
  hostName,
  modelFamily,
  modelName,
  usableChoice,
  type ChatModel,
  type LlmHealth,
  type ProviderHealth,
} from "@/lib/health";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES, formatNumber, formatPercent, formatTokens, type Locale } from "@/lib/i18n/locale";

/*
 * The controls in the bottom row of René's composer, as in Claude Code: on the left, the model that answers (violet:
 * it is the one that writes), a menu to switch it; on the right, beside the send button, the last answer's tokens as
 * the provider reported them, with the detail and the conversation's total on hover. No tokens before a model's
 * answer, nor after a fallback (code wrote it), nor when the provider reported no usage: never an estimate.
 */

const PROVIDERS: readonly ChatModel[] = ["local", "mistral"];
const DEFAULT = "default"; // the menu's value for « the console's choice » (no choice kept by this browser)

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

/** Why the chat cannot use a provider, or null: a cloud one without its key or PII masker (ADR-058). */
function refusal(health: ProviderHealth | undefined, t: Dictionary): string | null {
  if (!health) return null;
  if (health.locked) return t.chat.bar.locked;
  return health.refusal === null ? null : t.chat.bar.noKey;
}

/** « Mac mini », « Mistral · small »: where a model runs, and which one when its provider lists several (TC.14). */
function modelLabel(llm: LlmHealth, provider: ChatModel, model: string, t: Dictionary): string {
  const health = llm.providers.find((p) => p.provider === provider);
  const several = health !== undefined && allowedModels(health).length > 1;
  const host = hostName(llm, provider, t);
  return several ? `${host} · ${modelName(model, t)}` : host;
}

/**
 * « gemma-4 · Local »: the model the chat answers on (`chatProvider`, `chatModel`), and a menu to choose it for this
 * browser: the console's choice (« Par défaut »), the self-hosted server, or one of Mistral's allowed models (`chat-model.ts`,
 * ADR-062, TC.14). It never changes the batches, as the menu says. While replay is on the chip says so and the
 * choices wait.
 */
function ModelMenu({ llm, t }: { llm: LlmHealth; t: Dictionary }) {
  const b = t.chat.bar;
  const choice = useChatModel();
  const active = chatProvider(llm, choice);
  const replay = active === "replay";
  const model = chatModel(llm, choice);
  const name = t.badge.providers[active];
  const label = model ? `${modelFamily(model)} · ${name}` : name;
  const usable = usableChoice(llm, choice);
  // The item of the model that answers: a choice without a model is shown on the model it resolves to.
  const value = usable && model ? choiceValue(usable.provider, model) : DEFAULT;
  const byDefault = llm.chat_default_model
    ? modelLabel(llm, llm.chat_default, llm.chat_default_model, t)
    : t.badge.providers[llm.chat_default];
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
            <Sparkles className="size-3 shrink-0" aria-hidden />
            <span className="truncate">{label}</span>
            <ChevronDown className="size-3 shrink-0 opacity-70" aria-hidden />
          </button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="start" side="top" className="w-72">
          <DropdownMenuLabel>{b.menuTitle}</DropdownMenuLabel>
          {replay && <p className="px-2 pb-1.5 text-[11px] leading-snug text-muted-foreground">{b.replay}</p>}
          <DropdownMenuRadioGroup
            value={value}
            onValueChange={(next) => setChatModel(parseChoiceValue(next))}
          >
            <DropdownMenuRadioItem value={DEFAULT} disabled={replay} className="items-start">
              <span className="flex min-w-0 flex-col gap-0.5">
                <span>{b.byDefault(byDefault)}</span>
                <span className="text-[11px] text-muted-foreground">{b.byDefaultHint}</span>
              </span>
            </DropdownMenuRadioItem>
            {PROVIDERS.flatMap((id) => {
              const health = llm.providers.find((p) => p.provider === id);
              if (!health) return [];
              const why = refusal(health, t);
              const problem = health.status !== "ok" && why === null ? t.badge.problems[health.status] : null;
              return allowedModels(health).map((option) => (
                <DropdownMenuRadioItem
                  key={choiceValue(id, option)}
                  value={choiceValue(id, option)}
                  disabled={replay || why !== null}
                  className="items-start"
                >
                  <span className="flex min-w-0 flex-col gap-0.5">
                    <span>{modelLabel(llm, id, option, t)}</span>
                    <span className="truncate font-mono text-[11px] text-muted-foreground">{option}</span>
                    {(why ?? problem) && (
                      <span className={problem ? "text-[11px] text-warn" : "text-[11px] text-muted-foreground"}>
                        {why ?? problem}
                      </span>
                    )}
                  </span>
                </DropdownMenuRadioItem>
              ));
            })}
          </DropdownMenuRadioGroup>
          <DropdownMenuSeparator />
          <p className="px-2 py-1.5 text-[11px] leading-snug text-muted-foreground">{b.scope}</p>
        </DropdownMenuContent>
      </DropdownMenu>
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
