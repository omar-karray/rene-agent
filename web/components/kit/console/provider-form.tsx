"use client";

import { useMutation } from "@tanstack/react-query";
import { Eye, EyeOff } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import { llmApi, type AddProvider as AddProviderBody, type CatalogProvider, type EditProvider as EditBody } from "./api";
import { baseUrlRefusal, DEFAULT_PRESETS, parseCount, PROVIDER_ID_MAX, type ProviderDraft, type ProviderPreset } from "./catalog";
import { Field, FieldSet, INPUT, SELECT } from "./fields";
import { ModalFrame, ModalShell } from "./modal";
import { useRefreshCatalog } from "./parts";
import { checkNewProvider, CUSTOM, NEW_PROVIDER, pickPreset, type KeyMode, type NewProvider } from "./views";
import { COMMON, KEY_MODAL, PROVIDER_FORM as W, PROVIDERS } from "./words";

/*
 * « Add a provider » and « Edit » (ADR-121), one `md` modal of the console's standard and one family of fields.
 *
 * Add (`POST /console/llm/providers`): first « Start from », a tile per preset (its name, its protocol, cloud or
 * self-hosted) and « Custom »; a tile fills the form. Then three groups: Identity (label, id), Connection (protocol,
 * base URL, key: typed and sealed at once, named in `.env`, or none), Privacy (cloud or self-hosted, its consequence in
 * one line; self-hosted asks the admin to confirm the server is theirs, rule 12). A field says what is wrong under it
 * once something is typed in it; « Add provider » waits, the footer's line naming what is still to fill. The key is a
 * password field with show/hide, cleared the moment the form is sent; the mutation holds no variables, so it never
 * sits in a cache. Concurrency is left to its default (1) and changed in Edit.
 *
 * Edit (`PATCH …/providers/{id}`): the same groups, the id and protocol fixed, the key replaced from the card's « ⋯ »;
 * label, base URL, concurrency and privacy, and only what changed is sent, so a self-hosted provider renamed is not
 * asked to confirm again. « Save provider » waits while nothing changed.
 */

/** The provider modal: « Add a provider » when `editing` is null, else « Edit » of that console provider. */
export function ProviderDialog({
  open,
  onOpenChange,
  editing,
  presets = DEFAULT_PRESETS,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  editing: CatalogProvider | null;
  presets?: readonly ProviderPreset[];
}) {
  const done = () => onOpenChange(false);
  return (
    <ModalShell open={open} onOpenChange={onOpenChange} size="md">
      {editing ? <EditProvider key={editing.id} provider={editing} onDone={done} /> : <AddProvider presets={presets} onDone={done} />}
    </ModalShell>
  );
}

/** « Add a provider »'s state; the modal opens on a fresh one each time (a closed modal unmounts its content). */
function AddProvider({ presets, onDone }: { presets: readonly ProviderPreset[]; onDone: () => void }) {
  const refresh = useRefreshCatalog();
  const [form, setForm] = useState<NewProvider>(NEW_PROVIDER);
  const [key, setKey] = useState("");
  const add = useMutation({
    mutationFn: () => {
      const { draft } = form;
      const body: AddProviderBody = {
        ...draft,
        label: draft.label.trim(),
        base_url: draft.base_url.trim(),
        self_hosted_confirmed: draft.privacy === "self_hosted" && form.confirmed,
        ...(form.keyMode === "key" && { key }),
        ...(form.keyMode === "env" && { key_env: form.keyEnv }),
      };
      setKey(""); // gone from the page as soon as it is sent
      return llmApi.addProvider(body);
    },
    onSuccess: onDone,
    onSettled: refresh,
  });
  return (
    <AddProviderForm
      presets={presets}
      form={form}
      onForm={setForm}
      keyValue={key}
      onKey={setKey}
      pending={add.isPending}
      error={add.error}
      onSubmit={() => add.mutate()}
      onCancel={onDone}
    />
  );
}

/** « Add a provider »'s face: the tiles, the three groups, « Add provider ». Exported for the render test. */
export function AddProviderForm({
  presets,
  form,
  onForm,
  keyValue,
  onKey,
  pending,
  error,
  onSubmit,
  onCancel,
}: {
  presets: readonly ProviderPreset[];
  form: NewProvider;
  onForm: (form: NewProvider) => void;
  keyValue: string;
  onKey: (key: string) => void;
  pending: boolean;
  error: Error | null;
  onSubmit: () => void;
  onCancel: () => void;
}) {
  const { draft } = form;
  const check = checkNewProvider(form, keyValue !== "");
  const set = (change: Partial<ProviderDraft>) => onForm({ ...form, draft: { ...draft, ...change } });
  const blocked =
    check.missing.length > 0 ? W.toFill(check.missing.map((f) => W.field[f])) : check.ready ? null : W.fixFields;
  return (
    <ModalFrame
      title={W.addTitle}
      lead={W.addLead}
      onClose={onCancel}
      error={error}
      primary={{ label: W.add, pendingLabel: W.adding, pending, blocked, onSubmit }}
      bodyClassName="space-y-6"
    >
      <PresetTiles presets={presets} pick={form.pick} onPick={(pick) => onForm(pickPreset(form, pick, presets))} />
      <Group title={W.groups.identity}>
        <LabelField value={draft.label} onChange={(label) => set({ label })} />
        <Field label={W.id} hint={W.idHint(PROVIDER_ID_MAX)} error={check.id}>
          {(control) => (
            <Input
              {...control}
              name="id"
              value={draft.id}
              maxLength={PROVIDER_ID_MAX}
              onChange={(e) => set({ id: e.target.value.toLowerCase() })}
              placeholder="my-provider"
              className={cn(INPUT, "font-mono")}
            />
          )}
        </Field>
      </Group>
      <Group title={W.groups.connection}>
        <Field label={W.protocol}>
          {(control) => (
            <select
              {...control}
              name="protocol"
              className={SELECT}
              value={draft.protocol}
              onChange={(e) => set({ protocol: e.target.value as ProviderDraft["protocol"] })}
            >
              <option value="openai_compatible">{PROVIDERS.protocol.openai_compatible}</option>
              <option value="mistral">{PROVIDERS.protocol.mistral}</option>
            </select>
          )}
        </Field>
        <BaseUrlField value={draft.base_url} onChange={(base_url) => set({ base_url })} why={check.baseUrl} />
        <KeyFields
          mode={form.keyMode}
          onMode={(keyMode) => onForm({ ...form, keyMode })}
          keyValue={keyValue}
          onKey={onKey}
          keyEnv={form.keyEnv}
          onKeyEnv={(keyEnv) => onForm({ ...form, keyEnv })}
          envWhy={check.keyEnv}
        />
      </Group>
      <Group title={W.groups.privacy}>
        <PrivacyFields
          privacy={draft.privacy}
          confirmed={form.confirmed}
          asksConfirmation={draft.privacy === "self_hosted"}
          onPrivacy={(privacy) => onForm({ ...form, draft: { ...draft, privacy }, confirmed: false })}
          onConfirmed={(confirmed) => onForm({ ...form, confirmed })}
        />
      </Group>
    </ModalFrame>
  );
}

/** The concurrency field read: null when empty, the refusal when outside 1 to 32. */
function readSlots(text: string): { slots: number | null; why: string | null } {
  const slots = parseCount(text);
  const why = slots !== null && (Number.isNaN(slots) || slots < 1 || slots > 32) ? W.concurrencyRange : null;
  return { slots, why };
}

/**
 * A console provider's settings: what changed is sent, nothing else. Turning a cloud provider self-hosted asks the
 * same confirmation as adding one (its calls stop being masked).
 */
function EditProvider({ provider: p, onDone }: { provider: CatalogProvider; onDone: () => void }) {
  const refresh = useRefreshCatalog();
  const [label, setLabel] = useState(p.label);
  const [baseUrl, setBaseUrl] = useState(p.base_url ?? "");
  const [privacy, setPrivacy] = useState(p.privacy);
  const [confirmed, setConfirmed] = useState(false);
  const [concurrency, setConcurrency] = useState(String(p.concurrency));
  const { slots, why: slotsWhy } = readSlots(concurrency);
  const urlWhy = baseUrl.trim() === "" ? null : baseUrlRefusal(baseUrl);
  const becomesSelfHosted = privacy === "self_hosted" && p.privacy !== "self_hosted";

  const changes: EditBody = {
    ...(label.trim() !== p.label && { label: label.trim() }),
    ...(baseUrl.trim() !== (p.base_url ?? "") && { base_url: baseUrl.trim() }),
    ...(privacy !== p.privacy && { privacy, self_hosted_confirmed: becomesSelfHosted && confirmed }),
    ...(slots !== null && slots !== p.concurrency && { concurrency: slots }),
  };
  const missing = [
    label.trim() === "" && W.field.label,
    baseUrl.trim() === "" && W.field.baseUrl,
    slots === null && W.field.concurrency,
    becomesSelfHosted && !confirmed && W.field.confirm,
  ].filter((f): f is string => !!f);
  const changed = Object.keys(changes).length > 0;
  const blocked =
    missing.length > 0 ? W.toFill(missing) : urlWhy || slotsWhy ? W.fixFields : changed ? null : W.nothingChanged;

  const save = useMutation({
    mutationFn: () => llmApi.editProvider(p.id, changes),
    onSuccess: onDone,
    onSettled: refresh,
  });

  return (
    <ModalFrame
      title={W.editTitle(p.id)}
      lead={W.editLead}
      onClose={onDone}
      error={save.error}
      primary={{ label: W.save, pendingLabel: COMMON.saving, pending: save.isPending, blocked, onSubmit: () => save.mutate() }}
      bodyClassName="space-y-6"
    >
      <Group title={W.groups.identity}>
        <LabelField value={label} onChange={setLabel} />
        <Fixed label={W.id} mono>
          {p.id}
        </Fixed>
      </Group>
      <Group title={W.groups.connection}>
        <Fixed label={W.protocol}>{PROVIDERS.protocol[p.protocol]}</Fixed>
        <BaseUrlField value={baseUrl} onChange={setBaseUrl} why={urlWhy} />
        <Field label={W.concurrency} hint={W.concurrencyHint} error={slotsWhy}>
          {(control) => (
            <Input
              {...control}
              inputMode="numeric"
              value={concurrency}
              onChange={(e) => setConcurrency(e.target.value)}
              className={cn(INPUT, "w-20")}
            />
          )}
        </Field>
      </Group>
      <Group title={W.groups.privacy}>
        <PrivacyFields
          privacy={privacy}
          confirmed={confirmed}
          asksConfirmation={becomesSelfHosted}
          onPrivacy={(next) => {
            setPrivacy(next);
            setConfirmed(false);
          }}
          onConfirmed={setConfirmed}
        />
      </Group>
    </ModalFrame>
  );
}

// ── the form's pieces ───────────────────────────────────────────────────────────────────────────────

/** A group of the form: its name, then its fields, one under the other. */
function Group({ title, children }: { title: string; children: ReactNode }) {
  return (
    <fieldset className="space-y-4">
      <legend className="mb-3 text-[11px] font-medium tracking-wide text-muted-foreground uppercase">{title}</legend>
      {children}
    </fieldset>
  );
}

/** A value set when the provider was added: its label above, the value, « Set when it was added. » muted. */
function Fixed({ label, mono = false, children }: { label: string; mono?: boolean; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-1.5">
      <span className="text-xs font-medium">{label}</span>
      <span className={cn("text-sm", mono && "font-mono")}>{children}</span>
      <span className="text-xs text-muted-foreground">{W.fixed}</span>
    </div>
  );
}

/** « Start from »: a tile per preset (its name; its protocol, cloud or self-hosted), then « Custom ». */
function PresetTiles({
  presets,
  pick,
  onPick,
}: {
  presets: readonly ProviderPreset[];
  pick: string;
  onPick: (pick: string) => void;
}) {
  const tiles = [
    ...presets.map((p) => ({
      key: p.name,
      name: p.name,
      line: W.presetLine(PROVIDERS.protocol[p.draft.protocol], p.draft.privacy === "self_hosted"),
    })),
    { key: CUSTOM, name: W.custom, line: W.customLine },
  ];
  return (
    <div className="space-y-2">
      <p className="text-[11px] font-medium tracking-wide text-muted-foreground uppercase">{W.startFrom}</p>
      <div className="grid gap-2 sm:grid-cols-3" role="group" aria-label={W.startFrom}>
        {tiles.map((t) => {
          const on = t.key === pick;
          return (
            <button
              key={t.key || "custom"}
              type="button"
              aria-pressed={on}
              data-preset={t.key || "custom"}
              onClick={() => onPick(t.key)}
              className={cn(
                "flex flex-col items-start gap-0.5 rounded-lg border px-3 py-2 text-left transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring/25",
                on ? "border-foreground/50 bg-muted" : "hover:border-ring/50 hover:bg-muted/50",
              )}
            >
              <span className="text-sm font-medium">{t.name}</span>
              <span className="text-xs text-muted-foreground">{t.line}</span>
            </button>
          );
        })}
      </div>
    </div>
  );
}

/** A few options side by side, one chosen (the key's mode, the privacy). */
function Segmented<T extends string>({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: T;
  options: readonly { value: T; label: string }[];
  onChange: (value: T) => void;
}) {
  return (
    <div className="inline-flex w-fit rounded-lg border p-0.5" role="radiogroup" aria-label={label}>
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          role="radio"
          aria-checked={o.value === value}
          onClick={() => onChange(o.value)}
          className={cn(
            "h-7 rounded-md px-3 text-sm transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring/25",
            o.value === value ? "bg-muted font-medium text-foreground" : "text-muted-foreground hover:text-foreground",
          )}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

function LabelField({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  return (
    <Field label={W.label}>
      {(control) => (
        <Input
          {...control}
          name="label"
          value={value}
          maxLength={80}
          onChange={(e) => onChange(e.target.value)}
          placeholder="My provider"
          className={INPUT}
        />
      )}
    </Field>
  );
}

function BaseUrlField({ value, why, onChange }: { value: string; why: string | null; onChange: (value: string) => void }) {
  return (
    <Field label={W.baseUrl} hint={W.baseUrlHint} error={why}>
      {(control) => (
        <Input
          {...control}
          name="base_url"
          value={value}
          maxLength={300}
          onChange={(e) => onChange(e.target.value)}
          placeholder="https://…/v1"
          className={cn(INPUT, "font-mono")}
        />
      )}
    </Field>
  );
}

const KEY_MODES: readonly KeyMode[] = ["key", "env", "none"];

/** The key: typed (a password field with show/hide), named in `.env`, or none; one line says what each means. */
function KeyFields({
  mode,
  onMode,
  keyValue,
  onKey,
  keyEnv,
  onKeyEnv,
  envWhy,
}: {
  mode: KeyMode;
  onMode: (mode: KeyMode) => void;
  keyValue: string;
  onKey: (key: string) => void;
  keyEnv: string;
  onKeyEnv: (name: string) => void;
  envWhy: string | null;
}) {
  const [shown, setShown] = useState(false);
  return (
    <FieldSet label={W.key} hint={mode === "none" ? W.keyLine.none : undefined}>
      <Segmented
        label={W.keyModeLabel}
        value={mode}
        options={KEY_MODES.map((m) => ({ value: m, label: W.keyModes[m] }))}
        onChange={onMode}
      />
      {mode === "key" && (
        <Field label={W.keyModes.key} hint={W.keyLine.key} className="[&>label]:sr-only">
          {(control) => (
            <div className="relative">
              <Input
                {...control}
                name="key"
                type={shown ? "text" : "password"}
                autoComplete="off"
                spellCheck={false}
                aria-label={W.key}
                value={keyValue}
                onChange={(e) => onKey(e.target.value)}
                className={cn(INPUT, "pr-9 font-mono")}
              />
              <Button
                type="button"
                size="icon-xs"
                variant="ghost"
                aria-label={shown ? KEY_MODAL.hide : KEY_MODAL.show}
                aria-pressed={shown}
                onClick={() => setShown((s) => !s)}
                className="absolute top-1/2 right-1.5 -translate-y-1/2 text-muted-foreground"
              >
                {shown ? <EyeOff aria-hidden /> : <Eye aria-hidden />}
              </Button>
            </div>
          )}
        </Field>
      )}
      {mode === "env" && (
        <Field label={W.keyModes.env} hint={W.keyLine.env} error={envWhy} className="[&>label]:sr-only">
          {(control) => (
            <Input
              {...control}
              name="key_env"
              value={keyEnv}
              onChange={(e) => onKeyEnv(e.target.value.toUpperCase())}
              placeholder="MY_PROVIDER_KEY"
              className={cn(INPUT, "font-mono")}
            />
          )}
        </Field>
      )}
    </FieldSet>
  );
}

const PRIVACIES: readonly ProviderDraft["privacy"][] = ["third_party", "self_hosted"];

/** Cloud or self-hosted, its consequence in one line; self-hosted asks the admin to confirm the server is theirs. */
function PrivacyFields({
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
    <FieldSet label={W.privacy} hint={W.privacyLine[privacy]}>
      <Segmented
        label={W.privacy}
        value={privacy}
        options={PRIVACIES.map((p) => ({ value: p, label: W.privacyOptions[p] }))}
        onChange={onPrivacy}
      />
      {asksConfirmation && (
        <label className="flex cursor-pointer items-start gap-2.5 rounded-lg border border-warn-line bg-warn-subtle px-3 py-2 text-sm transition-colors has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-ring/25">
          <input
            type="checkbox"
            name="self_hosted_confirmed"
            className="mt-0.5 size-3.5 shrink-0 accent-foreground"
            checked={confirmed}
            onChange={(e) => onConfirmed(e.target.checked)}
          />
          <span>{W.confirmSelfHosted}</span>
        </label>
      )}
    </FieldSet>
  );
}
