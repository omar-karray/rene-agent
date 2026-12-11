"use client";

import { useMutation } from "@tanstack/react-query";
import { Eye, EyeOff } from "lucide-react";
import { useState, type FormEvent, type ReactNode } from "react";
import { useCanAct } from "@/app/console/_components/can-act";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import { llmApi, type AddProvider as AddProviderBody, type CatalogProvider, type EditProvider as EditBody } from "./api";
import { baseUrlRefusal, DEFAULT_PRESETS, parseCount, PROVIDER_ID_MAX, type ProviderDraft, type ProviderPreset } from "./catalog";
import { ErrorLine, FIELD, FIELD_WIDTH, FORM_GRID, FormRow, SELECT, useRefreshCatalog, WriteButton } from "./parts";
import { checkNewProvider, CUSTOM, NEW_PROVIDER, pickPreset, type KeyMode, type NewProvider } from "./views";
import { COMMON, PROVIDER_FORM as W, PROVIDERS } from "./words";

/*
 * « Add a provider » and « Edit » (ADR-121), one centred dialog and one family of fields.
 *
 * Add (`POST /console/llm/providers`): first « Start from », a tile per preset (its name, its protocol, cloud or
 * self-hosted) and « Custom »; a tile fills the form. Then three groups: Identity (label, id), Connection (protocol,
 * base URL, key: typed and sealed at once, named in `.env`, or none), Privacy (cloud or self-hosted, its consequence in
 * one line; self-hosted asks the admin to confirm the server is theirs, rule 12). A field says what is wrong once
 * something is typed in it; « Add provider » waits, its hint naming what is still to fill. The key is a password
 * field with show/hide, cleared the moment the form is sent; the mutation holds no variables, so it never sits in a
 * cache. Concurrency is left to its default (1) and changed in Edit.
 *
 * Edit (`PATCH …/providers/{id}`): the same groups, the id and protocol fixed, the key replaced from the card; label,
 * base URL, concurrency and privacy, and only what changed is sent, so a self-hosted provider renamed is not asked to
 * confirm again.
 */

/** The provider dialog: « Add a provider » when `editing` is null, else « Edit » of that console provider. */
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
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent closeLabel={COMMON.close} className="max-h-[calc(100dvh-4rem)] gap-0 overflow-hidden p-0 sm:max-w-[38rem]">
        {editing ? <EditProvider key={editing.id} provider={editing} onDone={done} /> : <AddProvider presets={presets} onDone={done} />}
      </DialogContent>
    </Dialog>
  );
}

/** « Add a provider »'s state; the dialog opens on a fresh one each time (a closed dialog unmounts its content). */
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
  const missing = check.missing.length > 0 ? W.toFill(check.missing.map((f) => W.field[f])) : undefined;
  return (
    <DialogForm
      title={W.addTitle}
      lead={W.addLead}
      onSubmit={() => check.ready && onSubmit()}
      error={error}
      submit={{ label: pending ? W.adding : W.add, ready: check.ready && !pending, hint: missing }}
      onCancel={onCancel}
    >
      <PresetTiles presets={presets} pick={form.pick} onPick={(pick) => onForm(pickPreset(form, pick, presets))} />
      <Group title={W.groups.identity}>
        <LabelRow value={draft.label} onChange={(label) => set({ label })} />
        <FormRow label={W.id} hint={check.id ?? W.idHint(PROVIDER_ID_MAX)} bad={!!check.id}>
          <Input
            name="id"
            value={draft.id}
            maxLength={PROVIDER_ID_MAX}
            onChange={(e) => set({ id: e.target.value.toLowerCase() })}
            placeholder="my-provider"
            className={cn(FIELD, FIELD_WIDTH, "font-mono")}
            aria-invalid={!!check.id}
          />
        </FormRow>
      </Group>
      <Group title={W.groups.connection}>
        <FormRow label={W.protocol}>
          <select
            name="protocol"
            className={cn(SELECT, FIELD_WIDTH)}
            value={draft.protocol}
            onChange={(e) => set({ protocol: e.target.value as ProviderDraft["protocol"] })}
          >
            <option value="openai_compatible">{PROVIDERS.protocol.openai_compatible}</option>
            <option value="mistral">{PROVIDERS.protocol.mistral}</option>
          </select>
        </FormRow>
        <BaseUrlRow value={draft.base_url} onChange={(base_url) => set({ base_url })} why={check.baseUrl} />
        <KeyRow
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
        <PrivacyRow
          privacy={draft.privacy}
          confirmed={form.confirmed}
          asksConfirmation={draft.privacy === "self_hosted"}
          onPrivacy={(privacy) => onForm({ ...form, draft: { ...draft, privacy }, confirmed: false })}
          onConfirmed={(confirmed) => onForm({ ...form, confirmed })}
        />
      </Group>
    </DialogForm>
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
  const ready = changed && missing.length === 0 && !urlWhy && !slotsWhy;

  const save = useMutation({
    mutationFn: () => llmApi.editProvider(p.id, changes),
    onSuccess: onDone,
    onSettled: refresh,
  });

  return (
    <DialogForm
      title={W.editTitle(p.id)}
      lead={W.editLead}
      onSubmit={() => ready && save.mutate()}
      error={save.error}
      submit={{
        label: save.isPending ? COMMON.saving : COMMON.save,
        ready: ready && !save.isPending,
        hint: missing.length > 0 ? W.toFill(missing) : changed ? undefined : W.nothingChanged,
      }}
      onCancel={onDone}
    >
      <Group title={W.groups.identity}>
        <LabelRow value={label} onChange={setLabel} />
        <FormRow label={W.id} hint={W.fixed}>
          <span className="block pt-1.5 font-mono">{p.id}</span>
        </FormRow>
      </Group>
      <Group title={W.groups.connection}>
        <FormRow label={W.protocol} hint={W.fixed}>
          <span className="block pt-1.5">{PROVIDERS.protocol[p.protocol]}</span>
        </FormRow>
        <BaseUrlRow value={baseUrl} onChange={setBaseUrl} why={urlWhy} />
        <FormRow label={W.concurrency} hint={slotsWhy ?? W.concurrencyHint} bad={!!slotsWhy}>
          <Input
            inputMode="numeric"
            value={concurrency}
            onChange={(e) => setConcurrency(e.target.value)}
            className={cn(FIELD, "w-16")}
            aria-invalid={!!slotsWhy}
          />
        </FormRow>
      </Group>
      <Group title={W.groups.privacy}>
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
      </Group>
    </DialogForm>
  );
}

// ── the dialog's pieces ─────────────────────────────────────────────────────────────────────────────

/** The dialog's frame: a header, a body that scrolls when tall, a footer that stays (the error, Cancel, the submit). */
function DialogForm({
  title,
  lead,
  onSubmit,
  error,
  submit,
  onCancel,
  children,
}: {
  title: string;
  lead: string;
  onSubmit: () => void;
  error: Error | null;
  /** The submit's label, whether it can go, and what it waits for (its hint, never the browser's tooltip). */
  submit: { label: string; ready: boolean; hint?: string };
  onCancel: () => void;
  children: ReactNode;
}) {
  const canAct = useCanAct();
  return (
    <form
      className="flex min-h-0 flex-col"
      aria-label={title}
      onSubmit={(e: FormEvent) => {
        e.preventDefault();
        onSubmit();
      }}
    >
      <DialogHeader className="border-b px-5 pt-5 pb-3">
        <DialogTitle>{title}</DialogTitle>
        <DialogDescription>{lead}</DialogDescription>
      </DialogHeader>
      <div className="min-h-0 flex-1 space-y-5 overflow-y-auto px-5 py-4 text-xs">{children}</div>
      <DialogFooter className="items-center border-t px-5 py-3">
        <div className="mr-auto min-w-0">
          <ErrorLine error={error} />
        </div>
        <Button size="sm" variant="ghost" type="button" onClick={onCancel}>
          {COMMON.cancel}
        </Button>
        <WriteButton canAct={canAct} type="submit" variant="default" disabled={!submit.ready} title={submit.hint}>
          {submit.label}
        </WriteButton>
      </DialogFooter>
    </form>
  );
}

/** A group of the form: its name, then its rows on the kit's form grid. */
function Group({ title, children }: { title: string; children: ReactNode }) {
  return (
    <fieldset className="space-y-2.5">
      <legend className="mb-2.5 text-[11px] font-medium tracking-wide text-muted-foreground uppercase">{title}</legend>
      <div className={FORM_GRID}>{children}</div>
    </fieldset>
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
                "flex flex-col items-start gap-0.5 rounded-lg border px-3 py-2 text-left transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring/50",
                on ? "border-foreground/60 bg-muted/50" : "hover:bg-muted/30",
              )}
            >
              <span className="text-xs font-medium">{t.name}</span>
              <span className="text-[11px] text-muted-foreground">{t.line}</span>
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
    <div className="inline-flex rounded-md border p-0.5" role="radiogroup" aria-label={label}>
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          role="radio"
          aria-checked={o.value === value}
          onClick={() => onChange(o.value)}
          className={cn(
            "h-6 rounded-[5px] px-2.5 text-xs outline-none focus-visible:ring-2 focus-visible:ring-ring/50",
            o.value === value ? "bg-muted font-medium text-foreground" : "text-muted-foreground hover:text-foreground",
          )}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

function LabelRow({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  return (
    <FormRow label={W.label}>
      <Input
        name="label"
        value={value}
        maxLength={80}
        onChange={(e) => onChange(e.target.value)}
        placeholder="My provider"
        className={cn(FIELD, FIELD_WIDTH)}
      />
    </FormRow>
  );
}

function BaseUrlRow({ value, why, onChange }: { value: string; why: string | null; onChange: (value: string) => void }) {
  return (
    <FormRow label={W.baseUrl} hint={why ?? W.baseUrlHint} bad={!!why}>
      <Input
        name="base_url"
        value={value}
        maxLength={300}
        onChange={(e) => onChange(e.target.value)}
        placeholder="https://…/v1"
        className={cn(FIELD, FIELD_WIDTH, "font-mono")}
        aria-invalid={!!why}
      />
    </FormRow>
  );
}

const KEY_MODES: readonly KeyMode[] = ["key", "env", "none"];

/** The key: typed (a password field with show/hide), named in `.env`, or none; one line says what each means. */
function KeyRow({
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
    <FormRow label={W.key} hint={envWhy ?? W.keyLine[mode]} bad={!!envWhy}>
      <div className="flex flex-col gap-1.5">
        <Segmented
          label={W.keyModeLabel}
          value={mode}
          options={KEY_MODES.map((m) => ({ value: m, label: W.keyModes[m] }))}
          onChange={onMode}
        />
        {mode === "key" && (
          <div className={cn("relative", FIELD_WIDTH)}>
            <Input
              name="key"
              type={shown ? "text" : "password"}
              autoComplete="off"
              spellCheck={false}
              aria-label={W.key}
              value={keyValue}
              onChange={(e) => onKey(e.target.value)}
              className={cn(FIELD, "pr-8 font-mono")}
            />
            <Button
              type="button"
              size="icon-xs"
              variant="ghost"
              aria-label={shown ? W.hideKey : W.showKey}
              aria-pressed={shown}
              onClick={() => setShown((s) => !s)}
              className="absolute top-1/2 right-1 -translate-y-1/2 text-muted-foreground"
            >
              {shown ? <EyeOff aria-hidden /> : <Eye aria-hidden />}
            </Button>
          </div>
        )}
        {mode === "env" && (
          <Input
            name="key_env"
            value={keyEnv}
            onChange={(e) => onKeyEnv(e.target.value.toUpperCase())}
            placeholder="MY_PROVIDER_KEY"
            className={cn(FIELD, FIELD_WIDTH, "font-mono")}
            aria-invalid={!!envWhy}
          />
        )}
      </div>
    </FormRow>
  );
}

const PRIVACIES: readonly ProviderDraft["privacy"][] = ["third_party", "self_hosted"];

/** Cloud or self-hosted, its consequence in one line; self-hosted asks the admin to confirm the server is theirs. */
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
    <FormRow label={W.privacy} hint={W.privacyLine[privacy]}>
      <div className="flex flex-col gap-1.5">
        <Segmented
          label={W.privacy}
          value={privacy}
          options={PRIVACIES.map((p) => ({ value: p, label: W.privacyOptions[p] }))}
          onChange={onPrivacy}
        />
        {asksConfirmation && (
          <label className="flex max-w-80 items-start gap-1.5 rounded-md border border-warn-line bg-warn-subtle px-2 py-1.5">
            <input
              type="checkbox"
              name="self_hosted_confirmed"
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
