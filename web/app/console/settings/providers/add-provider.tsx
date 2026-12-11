"use client";

import { useMutation } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  EMPTY_PROVIDER,
  envNameRefusal,
  GOOGLE_AI_STUDIO,
  parseCount,
  PROVIDER_ID_MAX,
  providerIdRefusal,
  type ProviderDraft,
} from "@/lib/llm-catalog";
import { llmApi, type AddProvider as AddProviderBody } from "../../_lib/api";
import { useCanAct } from "../../_components/can-act";
import { ErrorLine, FIELD, SELECT, useRefreshCatalog, WriteButton } from "../_parts/llm";

/*
 * « Add a provider » (`POST /console/llm/providers`, ADR-121): an id, a label, its protocol and base URL, its privacy,
 * and its key (sealed at once, never sent back) or the `.env` name of one. Third-party by default, so its calls are
 * masked; self-hosted asks for an explicit confirmation (its calls are then not masked, rule 12). The key field is a
 * password field, cleared the moment the form is sent; the mutation holds no variables, so it never sits in a cache.
 */

type KeyMode = "key" | "env" | "none";

export function AddProvider() {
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
  const slots = parseCount(concurrency);
  const slotsWhy = slots !== null && (Number.isNaN(slots) || slots < 1 || slots > 32) ? "1 to 32" : null;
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
        Add a provider
      </WriteButton>
    );
  }
  return (
    <section className="space-y-3 rounded-xl border bg-background p-4" aria-label="Add a provider">
      <header className="flex flex-wrap items-center gap-2">
        <h2 className="font-medium">Add a provider</h2>
        <Button size="xs" variant="outline" type="button" onClick={() => setDraft(GOOGLE_AI_STUDIO)}>
          Google AI Studio
        </Button>
        <span className="text-xs text-muted-foreground">fills the form; add its key</span>
      </header>
      <form
        className="grid gap-x-3 gap-y-2 text-xs md:grid-cols-[8rem_1fr]"
        onSubmit={(e) => {
          e.preventDefault();
          if (ready) add.mutate();
        }}
      >
        <Row label="Id" hint={idWhy ?? `lowercase, up to ${PROVIDER_ID_MAX} characters; it names its models (id/model)`} bad={!!idWhy}>
          <Input
            value={draft.id}
            maxLength={PROVIDER_ID_MAX}
            onChange={(e) => set({ id: e.target.value.toLowerCase() })}
            placeholder="google-ai-studio"
            className={`${FIELD} max-w-64 font-mono`}
            aria-invalid={!!idWhy}
          />
        </Row>
        <Row label="Label">
          <Input
            value={draft.label}
            maxLength={80}
            onChange={(e) => set({ label: e.target.value })}
            placeholder="Google AI Studio"
            className={`${FIELD} max-w-64`}
          />
        </Row>
        <Row label="Protocol">
          <select
            className={SELECT}
            value={draft.protocol}
            onChange={(e) => set({ protocol: e.target.value as ProviderDraft["protocol"] })}
          >
            <option value="openai_compatible">OpenAI-compatible</option>
            <option value="mistral">Mistral API</option>
          </select>
        </Row>
        <Row label="Base URL" hint="without a key in it: the key goes below">
          <Input
            value={draft.base_url}
            maxLength={300}
            onChange={(e) => set({ base_url: e.target.value })}
            placeholder="https://…/v1"
            className={`${FIELD} font-mono`}
          />
        </Row>
        <Row label="Privacy">
          <div className="flex flex-col gap-1">
            <select
              className={`${SELECT} w-fit`}
              value={draft.privacy}
              onChange={(e) => {
                set({ privacy: e.target.value as ProviderDraft["privacy"] });
                setConfirmed(false);
              }}
            >
              <option value="third_party">Third-party: every call masked</option>
              <option value="self_hosted">Self-hosted: a server we run</option>
            </select>
            {draft.privacy === "self_hosted" && (
              <label className="flex items-start gap-1.5">
                <input
                  type="checkbox"
                  className="mt-0.5 accent-foreground"
                  checked={confirmed}
                  onChange={(e) => setConfirmed(e.target.checked)}
                />
                <span>
                  I confirm this server is ours: the text never leaves it, so its calls are not masked (rule 12).
                </span>
              </label>
            )}
          </div>
        </Row>
        <Row label="Key" hint={envWhy ?? undefined} bad={!!envWhy}>
          <div className="flex flex-col gap-1">
            <select className={`${SELECT} w-fit`} value={keyMode} onChange={(e) => setKeyMode(e.target.value as KeyMode)}>
              <option value="key">Type it here (sealed)</option>
              <option value="env">Name it in .env</option>
              <option value="none">None (a server without a key)</option>
            </select>
            {keyMode === "key" && (
              <Input
                type="password"
                autoComplete="off"
                spellCheck={false}
                aria-label="Key"
                value={key}
                onChange={(e) => setKey(e.target.value)}
                placeholder="Key"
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
        </Row>
        <Row label="Concurrency" hint={slotsWhy ?? "calls at a time"} bad={!!slotsWhy}>
          <Input
            inputMode="numeric"
            value={concurrency}
            onChange={(e) => setConcurrency(e.target.value)}
            className={`${FIELD} w-16`}
          />
        </Row>
        <div className="flex flex-wrap items-center gap-2 md:col-start-2">
          <WriteButton canAct={canAct} type="submit" variant="default" disabled={!ready || add.isPending}>
            {add.isPending ? "Adding…" : "Add provider"}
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
            Cancel
          </Button>
        </div>
        <div className="md:col-start-2">
          <ErrorLine error={add.error} />
        </div>
      </form>
    </section>
  );
}

function Row({ label, hint, bad, children }: { label: string; hint?: string; bad?: boolean; children: ReactNode }) {
  return (
    <>
      <span className="pt-1.5 text-muted-foreground">{label}</span>
      <div className="min-w-0 space-y-0.5">
        {children}
        {hint && <p className={bad ? "text-[11px] text-bad" : "text-[11px] text-muted-foreground"}>{hint}</p>}
      </div>
    </>
  );
}
