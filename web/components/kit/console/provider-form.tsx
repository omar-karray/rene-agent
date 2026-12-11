"use client";

import { useMutation } from "@tanstack/react-query";
import { Eye, EyeOff } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import { llmApi, type AddProvider as AddProviderBody, type CatalogProvider, type EditProvider as EditBody } from "./api";
import { baseUrlRefusal, DEFAULT_PRESETS, parseCount, PROVIDER_ID_MAX, type ProviderDraft, type ProviderPreset } from "./catalog";
import { CheckRow, Field, FieldSet, FormSection, INPUT, RadioCard, RadioCards, SELECT, Segmented } from "./fields";
import { ModalFrame, ModalShell } from "./modal";
import { TestLine, useRefreshCatalog } from "./parts";
import { checkNewProvider, idNote, NEW_PROVIDER, OWN_SERVER, pickPreset, type KeyMode, type NewProvider } from "./views";
import { COMMON, KEY_MODAL, PROVIDER_FORM as W, PROVIDERS } from "./words";

/*
 * « Add a provider » and « Edit » (ADR-121), one `md` modal of the console's standard and one family of fields.
 *
 * Add (`POST /console/llm/providers`, design: « Handoff · Add provider »): first a radio card per preset (its name, its
 * protocol, cloud or self-hosted) and « Your own server »; nothing is chosen when it opens. A preset fills the form;
 * « Your own server » makes it self-hosted. Then name and id on one row (the id's note says the prefix it gives its
 * models), Connection (protocol and base URL on one row; the key typed and sealed at once, named in `.env`, or none,
 * its mode beside its label; the test line), Privacy (cloud or self-hosted beside its title, its consequence in one
 * line; self-hosted asks one tick, rule 12). A field says what is wrong under it once something is typed in it;
 * « Add provider » waits, the footer naming what is still to fill. The key is a password field with show/hide,
 * cleared the moment the form is sent; the mutation holds no variables, so it never sits in a cache. Concurrency is
 * left to its default (1) and changed in Edit. The API tests a saved provider only, so the test line says the test
 * comes from its card once added.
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
  const note = idNote(draft.id, check.id);
  return (
    <ModalFrame
      title={W.addTitle}
      lead={W.addLead}
      onClose={onCancel}
      error={error}
      primary={{ label: W.add, pendingLabel: W.adding, pending, blocked, onSubmit }}
      bodyClassName="space-y-6"
    >
      <StartingPoints presets={presets} pick={form.pick} onPick={(pick) => onForm(pickPreset(form, pick, presets))} />
      <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_12.5rem]">
        <LabelField value={draft.label} onChange={(label) => set({ label })} />
        <Field
          label={W.id}
          hint={note.kind === "prefix" ? W.idPrefix(note.id) : W.idHint(PROVIDER_ID_MAX)}
          error={note.kind === "refusal" ? note.why : null}
        >
          {(control) => (
            <Input
              {...control}
              name="id"
              value={draft.id}
              maxLength={PROVIDER_ID_MAX}
              onChange={(e) => set({ id: e.target.value.toLowerCase() })}
              placeholder={W.idPlaceholder}
              className={cn(INPUT, "font-mono")}
            />
          )}
        </Field>
      </div>
      <FormSection title={W.groups.connection}>
        <div className="grid gap-3 sm:grid-cols-[11rem_minmax(0,1fr)]">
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
          <BaseUrlField value={draft.base_url} onChange={(base_url) => set({ base_url })} why={check.baseUrl} hint={null} />
        </div>
        <KeyFields
          mode={form.keyMode}
          onMode={(keyMode) => onForm({ ...form, keyMode })}
          keyValue={keyValue}
          onKey={onKey}
          keyEnv={form.keyEnv}
          onKeyEnv={(keyEnv) => onForm({ ...form, keyEnv })}
          envWhy={check.keyEnv}
        />
        <TestLine reading={{ kind: "idle" }} note={W.testAfterAdd} />
      </FormSection>
      <FormSection
        title={W.groups.privacy}
        className="space-y-2"
        aside={
          <PrivacyChoice
            privacy={draft.privacy}
            onPrivacy={(privacy) => onForm({ ...form, draft: { ...draft, privacy }, confirmed: false })}
          />
        }
      >
        <p className="text-xs text-muted-foreground">{W.privacyLine[draft.privacy]}</p>
        {draft.privacy === "self_hosted" && (
          <SelfHostedConfirm confirmed={form.confirmed} onConfirmed={(confirmed) => onForm({ ...form, confirmed })} />
        )}
      </FormSection>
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

/** The starting points: a radio card per preset (its name; its protocol, cloud or self-hosted), then « Your own server ». */
function StartingPoints({
  presets,
  pick,
  onPick,
}: {
  presets: readonly ProviderPreset[];
  pick: string | null;
  onPick: (pick: string) => void;
}) {
  const cards = [
    ...presets.map((p) => ({
      key: p.name,
      name: p.name,
      line: W.presetLine(PROVIDERS.protocol[p.draft.protocol], p.draft.privacy === "self_hosted"),
    })),
    { key: OWN_SERVER, name: W.ownServer, line: W.ownServerLine },
  ];
  return (
    <RadioCards label={W.startFrom}>
      {cards.map((c) => (
        <RadioCard
          key={c.key || "own"}
          data-preset={c.key || "own"}
          selected={c.key === pick}
          onSelect={() => onPick(c.key)}
          name={c.name}
          line={c.line}
        />
      ))}
    </RadioCards>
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
          placeholder={W.labelPlaceholder}
          className={INPUT}
        />
      )}
    </Field>
  );
}

function BaseUrlField({
  value,
  why,
  onChange,
  hint = W.baseUrlHint,
}: {
  value: string;
  why: string | null;
  onChange: (value: string) => void;
  /** Edit keeps the hint; Add drops it (its placeholder says https://…/v1). */
  hint?: string | null;
}) {
  return (
    <Field label={W.baseUrl} hint={hint} error={why}>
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

/** The key: pasted (a password field with show/hide), named in `.env`, or none; its mode beside its label, one line
 * under it saying what the mode means. */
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
  const modes = (
    <Segmented
      label={W.keyModeLabel}
      value={mode}
      options={KEY_MODES.map((m) => ({ value: m, label: W.keyModes[m] }))}
      onChange={onMode}
    />
  );
  if (mode === "none")
    return (
      <div className="flex flex-col gap-1.5">
        <div className="flex items-center justify-between gap-3">
          <span className="text-xs font-medium">{W.key}</span>
          {modes}
        </div>
        <p className="text-xs text-muted-foreground">{W.keyLine.none}</p>
      </div>
    );
  if (mode === "env")
    return (
      <Field label={W.key} aside={modes} hint={W.keyLine.env} error={envWhy}>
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
    );
  return (
    <Field label={W.key} aside={modes} hint={W.keyLine.key}>
      {(control) => (
        <div className="relative">
          <Input
            {...control}
            name="key"
            type={shown ? "text" : "password"}
            autoComplete="off"
            spellCheck={false}
            value={keyValue}
            onChange={(e) => onKey(e.target.value)}
            placeholder={W.keyPlaceholder}
            className={cn(INPUT, "pr-9 font-mono placeholder:font-sans")}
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
  );
}

const PRIVACIES: readonly ProviderDraft["privacy"][] = ["third_party", "self_hosted"];

/** Cloud or self-hosted, side by side. */
function PrivacyChoice({
  privacy,
  onPrivacy,
}: {
  privacy: ProviderDraft["privacy"];
  onPrivacy: (privacy: ProviderDraft["privacy"]) => void;
}) {
  return (
    <Segmented
      label={W.privacy}
      value={privacy}
      options={PRIVACIES.map((p) => ({ value: p, label: W.privacyOptions[p] }))}
      onChange={onPrivacy}
    />
  );
}

/** Self-hosted's one tick: the admin confirms the server is theirs (its calls are not masked, rule 12). */
function SelfHostedConfirm({ confirmed, onConfirmed }: { confirmed: boolean; onConfirmed: (confirmed: boolean) => void }) {
  return (
    <CheckRow checked={confirmed} onChange={() => onConfirmed(!confirmed)} data-confirm>
      {W.confirmSelfHosted}
    </CheckRow>
  );
}

/** Edit's privacy: the choice, its consequence in one line; turning self-hosted asks the same tick as Add. */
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
      <PrivacyChoice privacy={privacy} onPrivacy={onPrivacy} />
      {asksConfirmation && <SelfHostedConfirm confirmed={confirmed} onConfirmed={onConfirmed} />}
    </FieldSet>
  );
}
