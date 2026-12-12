"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronDown, Sparkles } from "lucide-react";
import { ReneMark } from "@/components/kit/rene-mark";
import { Fragment } from "react";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { actionTitle } from "@/lib/account";
import { shortModel } from "@/lib/health";
import { blockedReason } from "@/components/kit/console/catalog";
import { cn } from "@/lib/utils";
import { useCanAct } from "./can-act";
import {
  api,
  type EvalScore,
  type GraphModel,
  type ModelChoice,
  type ModelProvider,
  type ModelsView,
  type ProviderChoice,
} from "../_lib/api";

/*
 * One model per graph (ADR-062, TC.14): a graph's model chip, violet like every model mark, with a dropdown to choose
 * its provider and model for the next run (the environment default, the self-hosted server, or one of Mistral's allowed models;
 * a provider's « default model » follows its .env), and under it the latest kept eval score of that graph per
 * provider and model, to choose on numbers. A provider that cannot run (Mistral without its key) is shown, disabled,
 * with the API's reason. Read-only numbers: the evals compute them, this only reads. The same chip sits on Runs →
 * Graphs, in the runner and on Settings → Assignments: one API, so they always agree.
 */

/** A provider's name until the API says where it runs (an API older than TC.21); a console provider: its id. */
const FALLBACK_LABEL: Record<ModelProvider, string> = { local: "Self-hosted", mistral: "Mistral" };
const fallbackLabel = (provider: string) => FALLBACK_LABEL[provider as ModelProvider] ?? provider;

/** Where a provider runs, as the API names it (« Mac mini »: `LOCAL_LLM_LABEL`, TC.21), never written here. */
export function providerLabel(view: ModelsView, provider: string): string {
  return view.providers.find((p) => p.provider === provider)?.label || fallbackLabel(provider);
}
const DEFAULT = "default"; // the dropdown's value for « no choice here: the environment default »

/** `GET /console/models`, shared by the graph cards, the runner and Settings → Assignments (one cache entry). */
export function useModels() {
  return useQuery({ queryKey: ["console", "models"], queryFn: api.models, refetchInterval: 30_000 });
}

/** A dropdown value: `mistral:` for a provider's default model, `mistral:mistral-small-2603` for another one. */
const valueOf = (provider: string, model: string | null) => `${provider}:${model ?? ""}`;

/** A provider id never holds a colon (1 to 16 lowercase letters, digits, dashes): the first one splits. */
function choiceOf(value: string): ModelChoice | null {
  if (value === DEFAULT) return null;
  const cut = value.indexOf(":");
  return { provider: value.slice(0, cut), model: value.slice(cut + 1) || null };
}

/** The model a graph's next run calls: the one chosen here, else its provider's default. */
export function graphModel(graph: GraphModel, view: ModelsView): string {
  return graph.model ?? view.providers.find((p) => p.provider === graph.provider)?.model ?? "";
}

const percent = (value: number) => `${(value * 100).toFixed(1)} %`;

function scoreTitle(s: EvalScore): string {
  return [s.model, s.n !== null ? `n = ${s.n}` : null, s.date.slice(0, 10), s.prompt, `evals/${s.source}`]
    .filter(Boolean)
    .join(" · ");
}

/**
 * « reading: kind accuracy · Mac mini 95.0 % · Mistral medium-2604 96.0 % small-2603 93.5 % »; nothing for a graph no
 * eval covers. A score names its model when its provider lists several, or has several scores (TC.14).
 */
export function ScoreLines({ graph, view }: { graph: GraphModel; view: ModelsView }) {
  if (graph.metrics.length === 0) return null;
  return (
    <ul className="space-y-0.5 text-[11px] text-muted-foreground" aria-label={`Latest eval scores of ${graph.graph}`}>
      {graph.metrics.map((metric) => (
        <li key={metric} className="flex flex-wrap gap-x-2">
          <span>{metric}</span>
          {view.providers.map((p) => {
            const scores = graph.scores.filter((s) => s.metric === metric && s.provider === p.provider);
            const named = p.models.length > 1 || scores.length > 1;
            return (
              <span key={p.provider} className="inline-flex flex-wrap gap-x-1.5">
                · {p.label || fallbackLabel(p.provider)}
                {scores.length === 0
                  ? " not measured"
                  : scores.map((s) => (
                      <span key={s.model ?? ""} title={scoreTitle(s)}>
                        {named && s.model && <span className="font-mono">{modelShort(s.model, p.provider)} </span>}
                        <span className="font-mono text-foreground tabular-nums">{percent(s.value)}</span>
                      </span>
                    ))}
              </span>
            );
          })}
        </li>
      ))}
    </ul>
  );
}

/** `mistral-small-2603` → `small-2603` beside « Mistral »: the provider's name is already written. */
function modelShort(model: string, provider: string): string {
  const short = shortModel(model);
  return provider === "mistral" ? short.replace(/^mistral-/, "") : short;
}

/**
 * A provider's models. Every option is listed; one the graph cannot take (`GraphModel.blocked`: never verified,
 * failed its needs, disabled, ADR-121) is greyed, cannot be chosen, and says why under it (a disabled item takes no
 * hover, so the reason is written, and kept as its title too).
 */
function ProviderItems({ provider, blocked }: { provider: ProviderChoice; blocked: GraphModel["blocked"] }) {
  const models = provider.models.length > 0 ? provider.models : [provider.model].filter(Boolean);
  return (
    <>
      <DropdownMenuLabel className="pb-0 text-xs text-muted-foreground">
        {provider.label || fallbackLabel(provider.provider)}
        {provider.refusal && <span className="block font-normal">{provider.refusal}</span>}
      </DropdownMenuLabel>
      {models.map((model) => {
        const isDefault = model === provider.model;
        const why = blockedReason(blocked, provider.provider, model);
        return (
          <DropdownMenuRadioItem
            key={model}
            value={valueOf(provider.provider, isDefault ? null : model)}
            disabled={provider.refusal !== null || why !== null}
            title={why ?? undefined}
          >
            <span className="flex min-w-0 flex-col gap-0.5">
              <span className="truncate font-mono text-xs">{model}</span>
              {isDefault && <span className="text-[11px] text-muted-foreground">default model (.env)</span>}
              {why && <span className="text-[11px] text-muted-foreground">{why}</span>}
            </span>
          </DropdownMenuRadioItem>
        );
      })}
    </>
  );
}

export function ModelPicker({ graph, view, className }: { graph: GraphModel; view: ModelsView; className?: string }) {
  const queryClient = useQueryClient();
  const canAct = useCanAct();
  const change = useMutation({
    mutationFn: (choice: ModelChoice | null) => api.setModel(graph.graph, choice),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["console", "models"] }),
  });
  const model = graphModel(graph, view);
  const label = `${providerLabel(view, graph.provider)} · ${shortModel(model) || "not configured"}`;
  const defaultModel = view.providers.find((p) => p.provider === graph.provider)?.model;
  // A row naming its provider's default model reads as « default model »: the same choice.
  const chosen = graph.model === defaultModel ? null : graph.model;
  // A generator on one provider (`only`): its models alone, in the generators' amber; its default is that
  // provider's default model, so no « environment default » line beside it.
  const only = graph.only ?? null;
  const providers = only ? [only] : view.providers;
  const value =
    graph.source === "default" ? (only ? valueOf(only.provider, null) : DEFAULT) : valueOf(graph.provider, chosen);
  return (
    <div className={cn("flex min-w-0 flex-col gap-1", className)}>
      <div className="flex min-w-0 flex-wrap items-center gap-2">
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <button
              type="button"
              aria-label={`Model of ${graph.graph}: ${label}. Change it`}
              title={actionTitle(canAct, model)}
              disabled={change.isPending || !canAct}
              className={cn(
                "inline-flex h-5 max-w-full min-w-0 items-center gap-1 rounded-full pr-1 pl-1.5 text-[11px] leading-none font-medium ring-1 transition-colors outline-none ring-inset focus-visible:ring-2",
                only
                  ? "bg-gen-muted text-gen ring-gen/20 hover:bg-gen/10 focus-visible:ring-gen/60 data-[state=open]:bg-gen/10"
                  : "bg-ai-muted text-ai ring-ai/15 hover:bg-ai/10 focus-visible:ring-ai/60 data-[state=open]:bg-ai/10",
              )}
            >
              {/* a generator is outside René: its amber chip keeps the generators' spark (components/generated.tsx) */}
              {only ? <Sparkles className="size-3 shrink-0" aria-hidden /> : <ReneMark size={12} tone="current" />}
              <span className="truncate">{label}</span>
              <ChevronDown className="size-3 shrink-0 opacity-70" aria-hidden />
            </button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="start" className="w-80">
            <DropdownMenuLabel>
              Model of <span className="font-mono">{graph.graph}</span>
            </DropdownMenuLabel>
            <DropdownMenuRadioGroup value={value} onValueChange={(next) => change.mutate(choiceOf(next))}>
              {!only && (
                <DropdownMenuRadioItem value={DEFAULT}>
                  <span className="flex flex-col gap-0.5">
                    <span>Environment default ({providerLabel(view, view.default)})</span>
                    <span className="text-[11px] text-muted-foreground">LLM_PROVIDER in .env</span>
                  </span>
                </DropdownMenuRadioItem>
              )}
              {providers.map((p, i) => (
                <Fragment key={p.provider}>
                  {(i > 0 || !only) && <DropdownMenuSeparator />}
                  <ProviderItems provider={p} blocked={graph.blocked} />
                </Fragment>
              ))}
            </DropdownMenuRadioGroup>
            <DropdownMenuSeparator />
            <p className="px-2 py-1.5 text-[11px] leading-snug text-muted-foreground">
              {only
                ? "Applies to the next generation. Mistral only, the lab's models (MISTRAL_LAB_MODELS) beside the product's."
                : "Applies to the next run; a run in progress keeps its model. Every Mistral model goes through the PII masking."}
              {graph.graph === "assistant" && " The PO's own choice in the app overrides this default for them."}
            </p>
          </DropdownMenuContent>
        </DropdownMenu>
        <span className="text-[11px] text-muted-foreground">{graph.source === "default" ? "default" : "set here"}</span>
      </div>
      <ScoreLines graph={graph} view={view} />
      {change.error && <p className="text-xs text-bad">{change.error.message}</p>}
    </div>
  );
}
