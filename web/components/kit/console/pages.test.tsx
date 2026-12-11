/**
 * The kit's pages on fake data (the providers UI round): the catalog grouped by provider with its marks; the add panel's
 * served ids against the catalog; the assignment modal's models, greyed with the guard's reason or marked « never
 * verified »; a provider's card, read-only from `.env`. No network: the queries are seeded or never run. A closed
 * dialog or panel draws nothing on the server, so their bodies are rendered on their own.
 */
import assert from "node:assert/strict";
import { test } from "node:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { Dialog } from "@/components/ui/dialog";
import { TooltipProvider } from "@/components/ui/tooltip";
import { ServedPicker } from "./add-from-provider";
import { AssignmentChoice, type GraphChoices } from "./assignments";
import { GATEWAY, LOCAL, MODELS, SERVED } from "./fixtures";
import { CatalogTable } from "./models";
import { ProviderCard } from "./providers";
import { catalogGroups, type ProviderOption } from "./views";

const noop = () => {};
const resolved = async () => undefined;

function render(node: ReactNode, canAct = true): string {
  const client = new QueryClient();
  client.setQueryData(["me"], { canAct });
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

test("add from provider: what is in the catalog is ticked, greyed, first and says so; « Add » counts the new ones", () => {
  const html = render(
    <ServedPicker served={SERVED.served} query="" picked={new Set(["zeta-9b"])} onQuery={noop} onToggle={noop} onToggleAll={noop} />,
  );
  assert.match(html, /3 served · 1 in the catalog · 2 new/);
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

test("a provider's card: an `.env` one is read-only with the reason; a console one has its actions behind « ⋯ »", () => {
  const env = render(<ProviderCard provider={LOCAL} extras={{}} onEdit={noop} onDelete={noop} />);
  assert.match(env, /From \.env: edited there, then restart the API/);
  assert.doesNotMatch(env, /Actions of local/);
  assert.match(env, /self-hosted/);
  const console = render(<ProviderCard provider={GATEWAY} extras={{}} onEdit={noop} onDelete={noop} />);
  assert.match(console, /aria-label="Actions of gx"/);
  assert.match(console, /Test connection/);
  assert.doesNotMatch(console, /From \.env/);
});
