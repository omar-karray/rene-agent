/**
 * The kit's pages on fake data (the providers UI rounds): the catalog grouped by provider with its marks; the add panel's
 * served ids against the catalog, and opened from a card on its provider; the assignment modal's models, greyed with
 * the guard's reason or marked « never verified »; a provider's card, folded to its status line or open, read-only from
 * `.env`, its connection's counts and « Add models… »; « Add a provider »'s tiles, filled fields and held « Add ». No
 * network: the queries are seeded or never run. A closed dialog or panel draws nothing on the server, so their bodies
 * are rendered on their own.
 */
import assert from "node:assert/strict";
import { test } from "node:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { Dialog } from "@/components/ui/dialog";
import { TooltipProvider } from "@/components/ui/tooltip";
import { AddFromProviderBody, ServedPicker, useAddFromProvider } from "./add-from-provider";
import type { Connection } from "./api";
import { AssignmentChoice, type GraphChoices } from "./assignments";
import { DEFAULT_PRESETS } from "./catalog";
import { GATEWAY, LOCAL, MODELS, SERVED } from "./fixtures";
import { CatalogTable } from "./models";
import { LLM_KEYS } from "./parts";
import { AddProviderForm } from "./provider-form";
import { ProviderCard } from "./providers";
import { catalogGroups, NEW_PROVIDER, pickPreset, type NewProvider, type ProviderOption } from "./views";

const noop = () => {};
const resolved = async () => undefined;

/** Server markup of `node`; `seed` fills the query cache first (what « Test connection » would have read). */
function render(node: ReactNode, canAct = true, seed: [readonly unknown[], unknown][] = []): string {
  const client = new QueryClient();
  client.setQueryData(["me"], { canAct });
  for (const [key, data] of seed) client.setQueryData(key, data);
  return renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <TooltipProvider>{node}</TooltipProvider>
    </QueryClientProvider>,
  );
}

/** The markup between `data-<attr>="value"` and the next element carrying the same attribute (one row). */
function slice(html: string, attr: string, value: string): string {
  const start = html.indexOf(`data-${attr}="${value}"`);
  assert.ok(start >= 0, `no ${attr} ${value}`);
  const next = html.indexOf(`data-${attr}="`, start + 1);
  return html.slice(start, next < 0 ? undefined : next);
}

test("the catalog: grouped by provider in the providers' order, each header with its privacy and key state", () => {
  const html = render(<CatalogTable groups={catalogGroups(MODELS, [LOCAL, GATEWAY])} onEdit={noop} onDelete={noop} />);
  assert.ok(html.indexOf('data-group="local"') < html.indexOf('data-group="gx"'));
  const local = slice(html, "group", "local");
  assert.match(local, /self-hosted/);
  assert.match(local, /no key/);
  const gx = slice(html, "group", "gx");
  assert.match(gx, /Gateway X/);
  assert.match(gx, /masked/);
  assert.match(gx, /key set/);
  assert.match(gx, /3 models/);
});

test("the catalog's rows: capabilities as chips, the verification in a word with its reason, actions behind « ⋯ »", () => {
  const html = render(<CatalogTable groups={catalogGroups(MODELS, [LOCAL, GATEWAY])} onEdit={noop} onDelete={noop} />);
  const verified = slice(html, "model", "gx/beta-7b");
  assert.match(verified, />tools</);
  assert.match(verified, />JSON</);
  assert.match(verified, /verified 2026-12-11/);
  assert.match(verified, /0\.1 USD/);
  assert.match(verified, /aria-label="Actions of gx\/beta-7b"/);
  const failed = slice(html, "model", "gx/gamma-2b");
  assert.match(failed, /data-chip="bad"/);
  assert.match(failed, /data-hint="Did not pass a tool call, the tool loop on 2026-12-10"/);
  assert.match(slice(html, "model", "local/alpha-local"), /never verified/);
  assert.match(slice(html, "model", "gx/delta-1b"), />off</);
});

test("add from provider: what is in the catalog is ticked, greyed, first and says so; « Select all » counts the new ones", () => {
  const html = render(
    <ServedPicker served={SERVED.served} query="" picked={new Set(["zeta-9b"])} onQuery={noop} onToggle={noop} onToggleAll={noop} />,
  );
  assert.match(html, /Select all new \(2\)/);
  const rows = [...html.matchAll(/<li data-in-catalog="true"|<li>/g)].map((m) => m[0]);
  assert.equal(rows[0], '<li data-in-catalog="true"');
  const inCatalog = html.slice(html.indexOf("data-in-catalog"), html.indexOf("</li>"));
  assert.match(inCatalog, /checked=""/);
  assert.match(inCatalog, /disabled=""/);
  assert.match(inCatalog, /In the catalog/);
  const zeta = html.slice(html.indexOf("zeta-9b") - 300, html.indexOf("zeta-9b"));
  assert.match(zeta, /checked=""/);
  assert.doesNotMatch(zeta, /disabled=""/);
});

test("add from provider: a search that keeps nothing says so", () => {
  const html = render(<ServedPicker served={SERVED.served} query="nothing" picked={new Set()} onQuery={noop} onToggle={noop} onToggleAll={noop} />);
  assert.match(html, /No served id matches the search/);
});

const GX: ProviderOption = { provider: "gx", label: "Gateway X", model: "beta-7b", models: ["beta-7b", "gamma-2b"], refusal: null };
const BOX: ProviderOption = { provider: "local", label: "Box", model: "alpha-local", models: ["alpha-local"], refusal: null };
const GRAPH = { graph: "assistant", tools: true, json_schema: true, blocked: { "gx/gamma-2b": "gx/gamma-2b did not pass a tool call at its last verification (needs tools and JSON)" } };

function modal(choices: GraphChoices): string {
  return render(
    <Dialog open>
      <AssignmentChoice name="Chat" graph={GRAPH} choices={choices} catalog={MODELS} onSave={resolved} onDone={noop} />
    </Dialog>,
  );
}

test("the assignment modal: a model the graph cannot take is greyed with the guard's reason", () => {
  const html = modal({ providers: [BOX, GX], current: { provider: "gx", model: null }, defaultLabel: "Box" });
  assert.match(html, /Model of Chat/);
  assert.match(html, /Environment default/);
  const gamma = slice(html, "model", "gamma-2b");
  assert.match(gamma, /data-blocked="true"/);
  assert.match(gamma, /disabled=""/);
  assert.match(gamma, /did not pass a tool call at its last verification/);
  const beta = slice(html, "model", "beta-7b");
  assert.doesNotMatch(beta, /data-blocked/);
  assert.match(beta, /default model/);
  assert.match(beta, /aria-checked="true"/);
  assert.match(html, /Nothing changes: this is what it runs on now/);
});

test("the assignment modal: an `.env` model never verified that the guard lets through is selectable and marked", () => {
  const html = modal({ providers: [BOX, GX], current: { provider: "local", model: null }, defaultLabel: "Box" });
  const row = slice(html, "model", "alpha-local");
  const alpha = row.slice(0, row.indexOf("</li>"));
  assert.doesNotMatch(alpha, /data-blocked/);
  assert.doesNotMatch(alpha, /disabled=""/);
  assert.match(alpha, /never verified/);
});

function card(provider = GATEWAY, open = false, seed: [readonly unknown[], unknown][] = []): string {
  return render(
    <ProviderCard
      provider={provider}
      extras={{}}
      open={open}
      onToggle={noop}
      onEdit={noop}
      onDelete={noop}
      onAddModels={noop}
    />,
    true,
    seed,
  );
}

const tested = (connection: Connection): [readonly unknown[], unknown][] => [[LLM_KEYS.connection(connection.provider), connection]];

test("a provider's card: an `.env` one is read-only with the reason; a console one has its actions behind « ⋯ »", () => {
  const env = card(LOCAL, true);
  assert.match(env, /From \.env: edited there, then restart the API/);
  assert.doesNotMatch(env, /Actions of local/);
  assert.match(env, /self-hosted/);
  const console = card(GATEWAY, true);
  assert.match(console, /aria-label="Actions of gx"/);
  assert.match(console, /Test connection/);
  assert.match(console, /Base URL/);
  assert.doesNotMatch(console, /From \.env/);
});

test("a folded card: one line with its marks and status, « ⋯ » kept, the facts and « Test connection » hidden", () => {
  const html = card(GATEWAY, false);
  assert.match(html, /aria-expanded="false"/);
  assert.match(html, /Gateway X/);
  assert.match(html, />gx</);
  assert.match(html, /OpenAI-compatible/);
  assert.match(html, /masked/);
  assert.match(html, /data-status="ok"/);
  assert.match(html, /enabled · key set/);
  assert.match(html, /aria-label="Actions of gx"/);
  assert.doesNotMatch(html, /data-facts/);
  assert.doesNotMatch(html, /Base URL/);
  assert.doesNotMatch(html, /Test connection/);
  // a self-hosted one without a key says so; a disabled one is off
  assert.match(card(LOCAL, false), /enabled · no key/);
  assert.match(card({ ...GATEWAY, enabled: false }, false), /data-status="off"[^>]*>.*disabled · key set/);
});

test("a folded card: the last « Test connection » of the session shows in its status line", () => {
  const html = card(GATEWAY, false, tested({ ...SERVED, status: "unreachable", latency_ms: null, detail: "ConnectError", served: [] }));
  assert.match(html, /data-status="down"/);
  assert.match(html, /enabled · key set · last test: unreachable/);
});

test("a card's connection: status, latency, the three counts and « Add models… », never a list of ids", () => {
  const html = card(GATEWAY, true, tested(SERVED));
  assert.match(html, /data-connection="ok"/);
  assert.match(html, /42 ms/);
  assert.match(html, /3 served · 1 in the catalog · 2 new/);
  assert.match(html, /Add models…/);
  assert.match(html, /data-hint="Choose which of the new ids join the catalog"/);
  assert.doesNotMatch(html, /zeta-9b|eta-3b|beta-7b/);
  assert.doesNotMatch(html, /<details/);
  // nothing new: the counts, no « Add models… »
  const known = { ...SERVED, served: SERVED.served.map((s) => ({ ...s, in_catalog: true })) };
  const none = card(GATEWAY, true, tested(known));
  assert.match(none, /3 served · 3 in the catalog · 0 new/);
  assert.doesNotMatch(none, /Add models…/);
});

/** The panel's body as « Add models… » opens it: on `gx`, the card's connection already in the cache. */
function OpenedOnGateway() {
  return <AddFromProviderBody state={useAddFromProvider(true, "gx")} />;
}

test("add from provider opened from a card: that provider chosen, its served ids listed with checkboxes", () => {
  const html = render(<OpenedOnGateway />, true, [[LLM_KEYS.providers, [LOCAL, GATEWAY]], ...tested(SERVED)]);
  assert.match(html, /<option value="gx" selected="">/);
  assert.match(html, /3 served · 1 in the catalog · 2 new/);
  for (const id of ["zeta-9b", "eta-3b", "beta-7b"]) assert.match(html, new RegExp(`type="checkbox"[^>]*/?>(<!-- -->)?<span[^>]*>${id}</span>`));
  assert.match(html, /Select all new \(2\)/);
});

function addDialog(form: NewProvider, key = ""): string {
  return render(
    <Dialog open>
      <AddProviderForm
        presets={DEFAULT_PRESETS}
        form={form}
        onForm={noop}
        keyValue={key}
        onKey={noop}
        pending={false}
        error={null}
        onSubmit={noop}
        onCancel={noop}
      />
    </Dialog>,
  );
}

const submit = (html: string) => html.match(/<button[^>]*type="submit"[^>]*>/)?.[0] ?? "";

test("add a provider: the presets as tiles then « Custom »; Add waits, saying what is still to fill", () => {
  const html = addDialog(NEW_PROVIDER);
  assert.match(html, /Add a provider/);
  assert.match(html, /data-preset="Google AI Studio"[^>]*>.*Google AI Studio.*OpenAI-compatible · cloud/);
  assert.match(html, /aria-pressed="true"[^>]*data-preset="custom"/);
  assert.ok(html.indexOf('data-preset="Google AI Studio"') < html.indexOf('data-preset="custom"'));
  for (const group of ["Identity", "Connection", "Privacy"]) assert.match(html, new RegExp(`<legend[^>]*>${group}</legend>`));
  assert.match(html, /type="password"/);
  assert.match(html, /aria-label="Show the key"/);
  assert.match(submit(html), /disabled=""/);
  assert.match(html, /data-hint="To fill: label, id, base URL, key"/);
});

test("add a provider: a preset picked fills the fields; Add goes once the key is given", () => {
  const google = pickPreset(NEW_PROVIDER, "Google AI Studio", DEFAULT_PRESETS);
  const html = addDialog(google);
  assert.match(html, /aria-pressed="true"[^>]*data-preset="Google AI Studio"/);
  assert.match(html, /name="label" value="Google AI Studio"/);
  assert.match(html, /name="id" value="google-ai-studio"/);
  assert.match(html, /name="base_url" value="https:\/\/generativelanguage\.googleapis\.com\/v1beta\/openai"/);
  assert.match(html, /A third party runs it: every call is pseudonymised/);
  assert.match(submit(html), /disabled=""/);
  assert.match(html, /data-hint="To fill: key"/);
  assert.doesNotMatch(submit(addDialog(google, "typed-key")), /disabled=""/);
  // self-hosted asks the confirmation, and Add waits for it
  const selfHosted = { ...google, keyMode: "none" as const, draft: { ...google.draft, privacy: "self_hosted" as const } };
  const asks = addDialog(selfHosted);
  assert.match(asks, /I confirm this server is ours/);
  assert.match(asks, /data-hint="To fill: the self-hosted confirmation"/);
  assert.doesNotMatch(submit(addDialog({ ...selfHosted, confirmed: true })), /disabled=""/);
});
