"use client";

import type { ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { useLocale } from "@/components/locale";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";
import { choiceValue, parseChoiceValue } from "@/lib/chat-choice";
import { setChatModel, useChatModel } from "@/lib/chat-model";
import {
  allowedModels,
  chatModel,
  hostName,
  modelName,
  usableChoice,
  type ChatModel,
  type LlmHealth,
  type ProviderHealth,
  type Tone,
} from "@/lib/health";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES } from "@/lib/i18n/locale";
import { cn } from "@/lib/utils";
import { ErrorNote } from "../_components/error-note";
import { StatusPill } from "../_components/status";
import { PageHeader, SectionLabel } from "../_components/text";
import { SystemStatus } from "../etat/system-health";

const PROVIDERS: readonly ChatModel[] = ["local", "mistral"];
const DEFAULT = "default"; // the console's choice for the chat: no choice kept by this browser
const PROVIDER_TONE: Record<ProviderHealth["status"], Tone> = {
  ok: "ok",
  unreachable: "bad",
  misconfigured: "bad",
  model_missing: "bad",
};

/**
 * Réglages: what a PO sets and checks, nothing more. René's chat model for this browser (ADR-062: the analysis, the
 * prioritization and the stories follow the console), then the state of the services René depends on (`SystemStatus`,
 * which was the /etat page). The demo switches (recorded answers, storage) are the console's.
 */
export function Settings() {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  return (
    <div className="flex flex-col gap-8">
      <PageHeader title={t.screens.reglages.title} subtitle={t.screens.reglages.subtitle} />
      <ModelSection t={t} />
      <SystemStatus locale={locale} t={t} />
    </div>
  );
}

/** One option: a radio, its name and its one-line promise, its live state on the right. */
function Option({
  id,
  value,
  name,
  text,
  status,
  children,
  disabled = false,
}: {
  id: string;
  value: string;
  name: string;
  text: string;
  status: ReactNode;
  children?: ReactNode;
  disabled?: boolean;
}) {
  return (
    <label
      htmlFor={id}
      className={cn(
        "flex cursor-pointer items-start gap-3 rounded-lg border bg-background px-4 py-3 transition-colors",
        "hover:bg-muted/40 has-[[data-state=checked]]:border-foreground/60 has-[[data-state=checked]]:bg-muted/30",
        "has-[:disabled]:cursor-not-allowed",
      )}
    >
      <RadioGroupItem
        value={value}
        id={id}
        disabled={disabled}
        className="mt-0.5"
        aria-describedby={`${id}-text`}
      />
      <span className="flex min-w-0 flex-1 flex-col gap-0.5">
        <span className="flex flex-wrap items-center justify-between gap-2">
          <span className="font-medium">{name}</span>
          {status}
        </span>
        <span id={`${id}-text`} className="text-sm text-muted-foreground">
          {text}
        </span>
        {children}
      </span>
    </label>
  );
}

/**
 * René's chat model, for this browser (`chat-model.ts`, ADR-062): the console's choice (« Par défaut »), the
 * self-hosted server, or one of Mistral's allowed models, each with its live state, in plain words (no model ids, no
 * latencies: those are the console's). The same value as the composer's chip. The batches follow the console.
 */
function ModelSection({ t }: { t: Dictionary }) {
  const s = t.settings.model;
  const llm = useQuery({ queryKey: ["health", "llm"], queryFn: api.llmHealth, refetchInterval: 30_000 });
  const choice = useChatModel();
  const options = llm.data
    ? PROVIDERS.flatMap((id) => {
        const health = llm.data.providers.find((p) => p.provider === id);
        const models = health ? allowedModels(health) : [];
        return models.map((model) => ({ id, model, several: models.length > 1 }));
      })
    : [];
  const usable = llm.data ? usableChoice(llm.data, choice) : null;
  const answering = llm.data ? chatModel(llm.data, choice) : null;
  const defaultModel = llm.data?.chat_default_model;
  // the self-hosted option is named after where it runs, as the API says (TC.21); Mistral's name is fixed
  const optionName = (id: ChatModel) =>
    id === "local"
      ? s.options.local.name(llm.data ? hostName(llm.data, "local", t) : t.ai.hosts.local)
      : s.options.mistral.name;

  return (
    <section aria-labelledby="settings-model" className="flex flex-col gap-3">
      <div className="flex flex-col gap-0.5">
        <SectionLabel id="settings-model">{s.title}</SectionLabel>
        <p className="text-sm text-muted-foreground">{s.hint}</p>
      </div>
      {llm.isPending ? (
        <Skeleton className="h-48 w-full rounded-xl" />
      ) : llm.isError ? (
        <ErrorNote error={llm.error} />
      ) : (
        <RadioGroup
          value={usable && answering ? choiceValue(usable.provider, answering) : DEFAULT}
          onValueChange={(value) => setChatModel(parseChoiceValue(value))}
          disabled={llm.data.replay.on}
          aria-label={s.label}
          className="gap-2 md:grid-cols-2"
        >
          <Option
            id="model-default"
            value={DEFAULT}
            name={s.options.default.name(
              llm.data.chat_default === "local"
                ? hostName(llm.data, "local", t)
                : defaultModel
                  ? `${s.options.mistral.name} · ${modelName(defaultModel, t)}`
                  : s.options.mistral.name,
            )}
            text={s.options.default.text}
            status={<ProviderStatus id={llm.data.chat_default} llm={llm.data} t={t} />}
          />
          {options.map(({ id, model, several }) => (
            <Option
              key={choiceValue(id, model)}
              id={`model-${id}-${model.replace(/[^\w-]/g, "-")}`}
              value={choiceValue(id, model)}
              name={several ? `${optionName(id)} · ${modelName(model, t)}` : optionName(id)}
              text={s.options[id].text}
              status={<ProviderStatus id={id} llm={llm.data} t={t} />}
              disabled={llm.data.providers.find((p) => p.provider === id)?.refusal != null}
            >
              <NoKey id={id} llm={llm.data} t={t} />
            </Option>
          ))}
        </RadioGroup>
      )}
    </section>
  );
}

function ProviderStatus({ id, llm, t }: { id: ChatModel; llm: LlmHealth; t: Dictionary }) {
  const health = llm.providers.find((p) => p.provider === id);
  if (!health) return null;
  if (health.locked) return <StatusPill tone="warn" label={t.settings.model.lockedStatus} />;
  return <StatusPill tone={PROVIDER_TONE[health.status]} label={t.settings.model.status[health.status]} />;
}

/** Under an option the PO cannot pick: why (no API key on this server). */
function NoKey({ id, llm, t }: { id: ChatModel; llm: LlmHealth; t: Dictionary }) {
  const health = llm.providers.find((p) => p.provider === id);
  if (!health || health.refusal === null || health.locked) return null;
  return <span className="text-xs text-muted-foreground">{t.settings.model.noKey}</span>;
}
