"use client";

import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { useCanAct } from "@/app/console/_components/can-act";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { llmApi, type AddProvider as AddProviderBody, type CatalogProvider, type EditProvider as EditBody } from "./api";
import {
  EMPTY_PROVIDER,
  envNameRefusal,
  GOOGLE_AI_STUDIO,
  parseCount,
  PROVIDER_ID_MAX,
  providerIdRefusal,
  type ProviderDraft,
} from "./catalog";
import { ErrorLine, FIELD, FormRow, SELECT, useRefreshCatalog, WriteButton } from "./parts";
import { COMMON, PROVIDER_FORM as W, PROVIDERS } from "./words";

/*
 * « Add a provider » (`POST /console/llm/providers`, ADR-121): an id, a label, its protocol and base URL, its privacy,
 * and its key (sealed at once, never sent back) or the `.env` name of one. Third-party by default, so its calls are
 * masked; self-hosted asks for an explicit confirmation (its calls are then not masked, rule 12). The key field is a
 * password field, cleared the moment the form is sent; the mutation holds no variables, so it never sits in a cache.
 *
 * « Edit » of a console provider (`PATCH …/providers/{id}`): its label, base URL, privacy and concurrency, the same
 * fields and rules; only what changed is sent, so a self-hosted provider renamed is not asked to confirm again.
 */

type KeyMode = "key" | "env" | "none";

/** A preset fills the form (« Google AI Studio »); the key is still the admin's to give. */
export type ProviderPreset = { name: string; draft: ProviderDraft };
export const DEFAULT_PRESETS: readonly ProviderPreset[] = [{ name: "Google AI Studio", draft: GOOGLE_AI_STUDIO }];

/** The concurrency field read: null when empty, the refusal when outside 1 to 32. */
function readSlots(text: string): { slots: number | null; why: string | null } {
  const slots = parseCount(text);
  const why = slots !== null && (Number.isNaN(slots) || slots < 1 || slots > 32) ? W.concurrencyRange : null;
  return { slots, why };
}

export function AddProvider({ presets = DEFAULT_PRESETS }: { presets?: readonly ProviderPreset[] }) {
  const canAct = useCanAct();
  const refresh = useRefreshCatalog();
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState<ProviderDraft>(EMPTY_PROVIDER);
  const [confirmed, setConfirmed] = useState(false);
  const [keyMode, setKeyMode] = useState<KeyMode>("key");
  const [key, setKey] = useState("");
  const [keyEnv, setKeyEnv] = useState("");
  const [concurrency, setConcurrency] = useState("1");

  const idWhy = draft.id ? providerIdRefusal(draft.id) : null;
  const envWhy = keyMode === "env" ? envNameRefusal(keyEnv) : null;
  const { slots, why: slotsWhy } = readSlots(concurrency);
  const ready =
    providerIdRefusal(draft.id) === null &&
    draft.label.trim() !== "" &&
    draft.base_url.trim() !== "" &&
    (draft.privacy === "third_party" || confirmed) &&
    envWhy === null &&
    slotsWhy === null &&
    (keyMode !== "env" || keyEnv !== "");

  const reset = () => {
    setDraft(EMPTY_PROVIDER);
    setConfirmed(false);
    setKeyMode("key");
    setKey("");
    setKeyEnv("");
    setConcurrency("1");
  };

  const add = useMutation({
    mutationFn: () => {
      const body: AddProviderBody = {
        ...draft,
        label: draft.label.trim(),
        base_url: draft.base_url.trim(),
        self_hosted_confirmed: draft.privacy === "self_hosted" && confirmed,
        ...(slots !== null && { concurrency: slots }),
        ...(keyMode === "key" && key !== "" && { key }),
        ...(keyMode === "env" && { key_env: keyEnv }),
      };
      setKey(""); // gone from the page as soon as it is sent
      return llmApi.addProvider(body);
    },
    onSuccess: () => {
      reset();
      setOpen(false);
    },
    onSettled: refresh,
  });

  const set = (change: Partial<ProviderDraft>) => setDraft((d) => ({ ...d, ...change }));

  if (!open) {
    return (
      <WriteButton canAct={canAct} onClick={() => setOpen(true)}>
        {W.addTitle}
      </WriteButton>
    );
  }
  return (
    <section className="space-y-3 rounded-xl border bg-background p-4" aria-label={W.addTitle}>
      <header className="flex flex-wrap items-center gap-2">
        <h2 className="font-medium">{W.addTitle}</h2>
        {presets.map((preset) => (
          <Button key={preset.name} size="xs" variant="outline" type="button" onClick={() => setDraft(preset.draft)}>
            {preset.name}
          </Button>
        ))}
        {presets.length > 0 && <span className="text-xs text-muted-foreground">{W.presetHint}</span>}
      </header>
      <form
        className="grid gap-x-3 gap-y-2 text-xs md:grid-cols-[8rem_1fr]"
        onSubmit={(e) => {
          e.preventDefault();
          if (ready) add.mutate();
        }}
      >
        <FormRow label={W.id} hint={idWhy ?? W.idHint(PROVIDER_ID_MAX)} bad={!!idWhy}>
          <Input
            value={draft.id}
            maxLength={PROVIDER_ID_MAX}
            onChange={(e) => set({ id: e.target.value.toLowerCase() })}
            placeholder="google-ai-studio"
            className={`${FIELD} max-w-64 font-mono`}
            aria-invalid={!!idWhy}
          />
        </FormRow>
        <LabelRow value={draft.label} onChange={(label) => set({ label })} />
        <FormRow label={W.protocol}>
          <select
            className={SELECT}
            value={draft.protocol}
            onChange={(e) => set({ protocol: e.target.value as ProviderDraft["protocol"] })}
          >
            <option value="openai_compatible">{PROVIDERS.protocol.openai_compatible}</option>
            <option value="mistral">{PROVIDERS.protocol.mistral}</option>
          </select>
        </FormRow>
        <BaseUrlRow value={draft.base_url} onChange={(base_url) => set({ base_url })} />
        <PrivacyRow
          privacy={draft.privacy}
          confirmed={confirmed}
          asksConfirmation={draft.privacy === "self_hosted"}
          onPrivacy={(privacy) => {
            set({ privacy });
            setConfirmed(false);
          }}
          onConfirmed={setConfirmed}
        />
        <FormRow label={W.key} hint={envWhy ?? undefined} bad={!!envWhy}>
          <div className="flex flex-col gap-1">
            <select className={`${SELECT} w-fit`} value={keyMode} onChange={(e) => setKeyMode(e.target.value as KeyMode)}>
              <option value="key">{W.keyModes.key}</option>
              <option value="env">{W.keyModes.env}</option>
              <option value="none">{W.keyModes.none}</option>
            </select>
            {keyMode === "key" && (
              <Input
                type="password"
                autoComplete="off"
                spellCheck={false}
                aria-label={W.key}
                value={key}
                onChange={(e) => setKey(e.target.value)}
                placeholder={W.key}
                className={`${FIELD} max-w-64`}
              />
            )}
            {keyMode === "env" && (
              <Input
                value={keyEnv}
                onChange={(e) => setKeyEnv(e.target.value.toUpperCase())}
                placeholder="GOOGLE_AI_STUDIO_KEY"
                className={`${FIELD} max-w-64 font-mono`}
                aria-invalid={!!envWhy}
              />
            )}
          </div>
        </FormRow>
        <ConcurrencyRow value={concurrency} why={slotsWhy} onChange={setConcurrency} />
        <div className="flex flex-wrap items-center gap-2 md:col-start-2">
          <WriteButton canAct={canAct} type="submit" variant="default" disabled={!ready || add.isPending}>
            {add.isPending ? W.adding : W.add}
          </WriteButton>
          <Button
            size="sm"
            variant="ghost"
            type="button"
            onClick={() => {
              reset();
              setOpen(false);
            }}
          >
            {COMMON.cancel}
          </Button>
        </div>
        <div className="md:col-start-2">
          <ErrorLine error={add.error} />
        </div>
      </form>
    </section>
  );
}

/**
 * A console provider's settings, edited in its card: what changed is sent, nothing else. Turning a third-party
 * provider self-hosted asks the same confirmation as adding one (its calls stop being masked).
 */
export function EditProvider({ provider: p, onDone }: { provider: CatalogProvider; onDone: () => void }) {
  const canAct = useCanAct();
  const refresh = useRefreshCatalog();
  const [label, setLabel] = useState(p.label);
  const [baseUrl, setBaseUrl] = useState(p.base_url ?? "");
  const [privacy, setPrivacy] = useState(p.privacy);
  const [confirmed, setConfirmed] = useState(false);
  const [concurrency, setConcurrency] = useState(String(p.concurrency));
  const { slots, why: slotsWhy } = readSlots(concurrency);
  const becomesSelfHosted = privacy === "self_hosted" && p.privacy !== "self_hosted";

  const changes: EditBody = {
    ...(label.trim() !== p.label && { label: label.trim() }),
    ...(baseUrl.trim() !== (p.base_url ?? "") && { base_url: baseUrl.trim() }),
    ...(privacy !== p.privacy && { privacy, self_hosted_confirmed: becomesSelfHosted && confirmed }),
    ...(slots !== null && slots !== p.concurrency && { concurrency: slots }),
  };
  const ready =
    Object.keys(changes).length > 0 &&
    label.trim() !== "" &&
    baseUrl.trim() !== "" &&
    slots !== null &&
    slotsWhy === null &&
    (!becomesSelfHosted || confirmed);

  const save = useMutation({
    mutationFn: () => llmApi.editProvider(p.id, changes),
    onSuccess: onDone,
    onSettled: refresh,
  });

  return (
    <form
      className="grid w-full gap-x-3 gap-y-2 text-xs md:grid-cols-[8rem_1fr]"
      aria-label={W.editTitle(p.id)}
      onSubmit={(e) => {
        e.preventDefault();
        if (ready) save.mutate();
      }}
    >
      <LabelRow value={label} onChange={setLabel} />
      <BaseUrlRow value={baseUrl} onChange={setBaseUrl} />
      <PrivacyRow
        privacy={privacy}
        confirmed={confirmed}
        asksConfirmation={becomesSelfHosted}
        onPrivacy={(next) => {
          setPrivacy(next);
          setConfirmed(false);
        }}
        onConfirmed={setConfirmed}
      />
      <ConcurrencyRow value={concurrency} why={slotsWhy} onChange={setConcurrency} />
      <div className="flex flex-wrap items-center gap-2 md:col-start-2">
        <WriteButton canAct={canAct} type="submit" variant="default" disabled={!ready || save.isPending}>
          {save.isPending ? COMMON.saving : COMMON.save}
        </WriteButton>
        <Button size="sm" variant="ghost" type="button" onClick={onDone}>
          {COMMON.cancel}
        </Button>
      </div>
      <div className="md:col-start-2">
        <ErrorLine error={save.error} />
      </div>
    </form>
  );
}

function LabelRow({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  return (
    <FormRow label={W.label}>
      <Input
        value={value}
        maxLength={80}
        onChange={(e) => onChange(e.target.value)}
        placeholder="Google AI Studio"
        className={`${FIELD} max-w-64`}
      />
    </FormRow>
  );
}

function BaseUrlRow({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  return (
    <FormRow label={W.baseUrl} hint={W.baseUrlHint}>
      <Input
        value={value}
        maxLength={300}
        onChange={(e) => onChange(e.target.value)}
        placeholder="https://…/v1"
        className={`${FIELD} font-mono`}
      />
    </FormRow>
  );
}

/** Third-party or self-hosted; self-hosted asks the admin to confirm the server is theirs (rule 12). */
function PrivacyRow({
  privacy,
  confirmed,
  asksConfirmation,
  onPrivacy,
  onConfirmed,
}: {
  privacy: ProviderDraft["privacy"];
  confirmed: boolean;
  asksConfirmation: boolean;
  onPrivacy: (privacy: ProviderDraft["privacy"]) => void;
  onConfirmed: (confirmed: boolean) => void;
}) {
  return (
    <FormRow label={W.privacy}>
      <div className="flex flex-col gap-1">
        <select
          className={`${SELECT} w-fit`}
          value={privacy}
          onChange={(e) => onPrivacy(e.target.value as ProviderDraft["privacy"])}
        >
          <option value="third_party">{W.thirdParty}</option>
          <option value="self_hosted">{W.selfHosted}</option>
        </select>
        {asksConfirmation && (
          <label className="flex items-start gap-1.5">
            <input
              type="checkbox"
              className="mt-0.5 accent-foreground"
              checked={confirmed}
              onChange={(e) => onConfirmed(e.target.checked)}
            />
            <span>{W.confirmSelfHosted}</span>
          </label>
        )}
      </div>
    </FormRow>
  );
}

function ConcurrencyRow({
  value,
  why,
  onChange,
}: {
  value: string;
  why: string | null;
  onChange: (value: string) => void;
}) {
  return (
    <FormRow label={W.concurrency} hint={why ?? W.concurrencyHint} bad={!!why}>
      <Input inputMode="numeric" value={value} onChange={(e) => onChange(e.target.value)} className={`${FIELD} w-16`} />
    </FormRow>
  );
}
