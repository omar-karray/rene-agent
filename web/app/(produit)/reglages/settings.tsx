"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight } from "lucide-react";
import { useLocale } from "@/components/locale";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError, api } from "@/lib/api";
import {
  OVERALL_TONE,
  shortModel,
  type ActiveLlm,
  type BackendHealth,
  type LlmHealth,
  type ProviderHealth,
  type StorageBackend,
  type Tone,
} from "@/lib/health";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES, formatLatency, type Locale } from "@/lib/i18n/locale";
import { cn } from "@/lib/utils";
import { ErrorNote } from "../_components/error-note";
import { StatusPill } from "../_components/status";
import { Num, PageHeader, SectionLabel } from "../_components/text";

const PROVIDERS: readonly ActiveLlm[] = ["local", "mistral", "replay"];
const BACKENDS: readonly StorageBackend[] = ["s3", "local"];
const PROVIDER_TONE: Record<ProviderHealth["status"], Tone> = {
  ok: "ok",
  unreachable: "bad",
  misconfigured: "bad",
  model_missing: "bad",
};
const BACKEND_TONE: Record<BackendHealth["status"], Tone> = { ok: "ok", unreachable: "bad", misconfigured: "bad" };

/**
 * Réglages (T7.4): the model and the storage backend, switched at runtime through `PUT /llm/active` and
 * `PUT /storage/active`, each option with its live health; then the overall health, linked to the status page.
 * The switches are the API's process state, not saved: `make demo-reset` puts both back to their defaults.
 */
export function Settings() {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  return (
    <div className="flex flex-col gap-8">
      <PageHeader title={t.screens.reglages.title} subtitle={t.screens.reglages.subtitle} />
      <ModelSection locale={locale} t={t} />
      <StorageSection locale={locale} t={t} />
      <HealthSection t={t} />
    </div>
  );
}

/** One switchable option: a radio, its name and description, and its live status on the right. */
function Option({
  id,
  value,
  name,
  text,
  status,
  children,
}: {
  id: string;
  value: string;
  name: string;
  text: string;
  status: ReactNode;
  children?: ReactNode;
}) {
  return (
    <label
      htmlFor={id}
      className={cn(
        "flex cursor-pointer items-start gap-3 rounded-lg border bg-background p-4 transition-colors",
        "hover:bg-muted/40 has-[[data-state=checked]]:border-foreground/60 has-[[data-state=checked]]:bg-muted/30",
        "has-[:disabled]:cursor-not-allowed",
      )}
    >
      <RadioGroupItem value={value} id={id} className="mt-0.5" aria-describedby={`${id}-text`} />
      <span className="flex min-w-0 flex-1 flex-col gap-1">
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

function ModelSection({ locale, t }: { locale: Locale; t: Dictionary }) {
  const s = t.settings.model;
  const queryClient = useQueryClient();
  const llm = useQuery({ queryKey: ["health", "llm"], queryFn: api.llmHealth, refetchInterval: 30_000 });
  const change = useMutation({
    mutationFn: api.setProvider,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["health", "llm"] });
      void queryClient.invalidateQueries({ queryKey: ["health"], exact: true });
    },
  });
  const locked = change.error instanceof ApiError && change.error.status === 409;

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
          value={llm.data.active}
          onValueChange={(value) => change.mutate(value as ActiveLlm)}
          disabled={change.isPending}
          aria-label={s.label}
          className="gap-2 md:grid-cols-3"
        >
          {PROVIDERS.map((id) => (
            <Option
              key={id}
              id={`model-${id}`}
              value={id}
              name={s.options[id].name}
              text={s.options[id].text}
              status={<ProviderStatus id={id} llm={llm.data} t={t} />}
            >
              <ProviderFacts id={id} llm={llm.data} locale={locale} t={t} />
            </Option>
          ))}
        </RadioGroup>
      )}
      <SwitchOutcome
        pending={change.isPending}
        done={change.isSuccess ? s.options[change.data.active].name : null}
        t={t}
      />
      {change.isError && (
        <ErrorNote error={change.error} byStatus={{ 409: t.settings.locked }} tone={locked ? "warn" : "bad"} />
      )}
    </section>
  );
}

function ProviderStatus({ id, llm, t }: { id: ActiveLlm; llm: LlmHealth; t: Dictionary }) {
  if (id === "replay") {
    return <StatusPill tone="replay" label={t.settings.model.recordings(llm.replay.recordings)} />;
  }
  const health = llm.providers.find((p) => p.provider === id);
  if (!health) return null;
  if (health.locked) return <StatusPill tone="warn" label={t.settings.model.lockedStatus} />;
  return <StatusPill tone={PROVIDER_TONE[health.status]} label={t.settings.model.status[health.status]} />;
}

function ProviderFacts({ id, llm, locale, t }: { id: ActiveLlm; llm: LlmHealth; locale: Locale; t: Dictionary }) {
  const health = id === "replay" ? undefined : llm.providers.find((p) => p.provider === id);
  if (!health) return null;
  return (
    <span className="flex flex-wrap gap-x-3 gap-y-0.5 text-xs text-muted-foreground">
      <Num className="text-foreground">{shortModel(health.model)}</Num>
      {health.latency_ms !== null && (
        <span>
          {t.settings.model.latency} <Num>{formatLatency(health.latency_ms, locale)}</Num>
        </span>
      )}
      {health.status !== "ok" && health.detail && <span lang="fr">{health.detail}</span>}
    </span>
  );
}

function StorageSection({ locale, t }: { locale: Locale; t: Dictionary }) {
  const s = t.settings.storage;
  const queryClient = useQueryClient();
  const storage = useQuery({ queryKey: ["health", "storage"], queryFn: api.storageHealth, refetchInterval: 30_000 });
  const change = useMutation({
    mutationFn: api.setStorage,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["health", "storage"] });
      void queryClient.invalidateQueries({ queryKey: ["health"], exact: true });
    },
  });

  return (
    <section aria-labelledby="settings-storage" className="flex flex-col gap-3">
      <div className="flex flex-col gap-0.5">
        <SectionLabel id="settings-storage">{s.title}</SectionLabel>
        <p className="text-sm text-muted-foreground">{s.hint}</p>
      </div>
      {storage.isPending ? (
        <Skeleton className="h-32 w-full rounded-xl" />
      ) : storage.isError ? (
        <ErrorNote error={storage.error} />
      ) : (
        <RadioGroup
          value={storage.data.active}
          onValueChange={(value) => change.mutate(value as StorageBackend)}
          disabled={change.isPending}
          aria-label={s.label}
          className="gap-2 md:grid-cols-2"
        >
          {BACKENDS.map((id) => {
            const health = storage.data.backends.find((b) => b.backend === id);
            return (
              <Option
                key={id}
                id={`storage-${id}`}
                value={id}
                name={s.options[id].name}
                text={s.options[id].text}
                status={health && <StatusPill tone={BACKEND_TONE[health.status]} label={s.status[health.status]} />}
              >
                {health && (
                  <span className="flex flex-wrap gap-x-3 gap-y-0.5 text-xs text-muted-foreground">
                    <Num className="break-all text-foreground">{health.location}</Num>
                    {health.latency_ms !== null && <Num>{formatLatency(health.latency_ms, locale)}</Num>}
                    {health.error && <span lang="en">{health.error}</span>}
                  </span>
                )}
              </Option>
            );
          })}
        </RadioGroup>
      )}
      <SwitchOutcome
        pending={change.isPending}
        done={change.isSuccess ? s.options[change.data.active].name : null}
        t={t}
      />
      {change.isError && <ErrorNote error={change.error} />}
    </section>
  );
}

/** What the last switch did, announced to screen readers. */
function SwitchOutcome({ pending, done, t }: { pending: boolean; done: string | null; t: Dictionary }) {
  return (
    <p aria-live="polite" className="min-h-5 text-sm text-muted-foreground">
      {pending ? t.settings.switching : done ? t.settings.switched(done) : null}
    </p>
  );
}

function HealthSection({ t }: { t: Dictionary }) {
  const health = useQuery({ queryKey: ["health"], queryFn: api.health, refetchInterval: 15_000 });
  return (
    <section aria-labelledby="settings-health" className="flex flex-col gap-3">
      <SectionLabel id="settings-health">{t.settings.health.title}</SectionLabel>
      {health.isPending ? (
        <Skeleton className="h-20 w-full rounded-xl" />
      ) : health.isError ? (
        <ErrorNote error={health.error} />
      ) : (
        <div className="flex flex-col gap-3 rounded-xl border bg-background p-5 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex flex-col gap-1">
            <StatusPill
              tone={OVERALL_TONE[health.data.status]}
              label={t.health.overall[health.data.status].label}
              className="w-fit"
            />
            <p className="text-sm text-muted-foreground">{t.health.overall[health.data.status].description}</p>
          </div>
          <Link
            href="/etat"
            className="inline-flex items-center gap-1 text-sm font-medium underline-offset-4 hover:underline"
          >
            {t.settings.health.seeAll}
            <ArrowRight className="size-4" aria-hidden />
          </Link>
        </div>
      )}
    </section>
  );
}
