/**
 * The kit's pages on fake data (the providers UI rounds): the console's modal standard; the Providers page in two
 * sections, a card folded to its line or unfolded to its facts; the Models page filtered on the URL's provider, each
 * row with where it is used and whether it is served; the « Add models » modal on a provider, its catalog ids ticked
 * and greyed, its primary counting; the assignment picker's current model; « Add a provider »'s tiles and held primary;
 * a model whose window is unknown (its row's line, the assignments' warning) and the editor's window source and quirks.
 * No network: the queries are seeded or never run. A closed modal draws nothing on the server, so the frames are
 * rendered on their own inside an open `Dialog`.
 */
import assert from "node:assert/strict";
import { test } from "node:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AppRouterContext } from "next/dist/shared/lib/app-router-context.shared-runtime";
import { PathnameContext, SearchParamsContext } from "next/dist/shared/lib/hooks-client-context.shared-runtime";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { Dialog } from "@/components/ui/dialog";
import { TooltipProvider } from "@/components/ui/tooltip";
import { AddModelsFrame, ServedPicker, useAddModels } from "./add-models";
import type { CatalogProvider, Connection } from "./api";
import { AssignmentPicker, AssignmentTable, type GraphChoices } from "./assignments";
import { DEFAULT_PRESETS } from "./catalog";
import { GATEWAY, LOCAL, MODELS, SERVED } from "./fixtures";
import { ModalFrame } from "./modal";
import { ModelEditor } from "./model-editor";
import { ModelsPage, ModelTable } from "./models";
import { LLM_KEYS, TestLine } from "./parts";
import { AddProviderForm } from "./provider-form";
import { ProviderCard, ProvidersPage } from "./providers";
import { NEW_PROVIDER, OWN_SERVER, pickPreset, servedState, type NewProvider, type ProviderOption } from "./views";
import { DEFAULT_HOST_WORDS } from "./words";

const noop = () => {};
const resolved = async () => undefined;

/** Server markup of `node`; `seed` fills the query cache first (what « Test » would have read). */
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

const primaries = (html: string) => html.match(/<button[^>]*data-primary="true"[^>]*>/g) ?? [];
/** The one primary's opening tag ("" when none). */
const primaryTag = (html: string) => primaries(html)[0] ?? "";
const primary = (html: string) => {
  const start = html.indexOf('data-primary="true"');
  return html.slice(html.lastIndexOf("<button", start), html.indexOf("</button>", start));
};
const tested = (connection: Connection): [readonly unknown[], unknown][] => [[LLM_KEYS.connection(connection.provider), connection]];

// ── the modal standard ──────────────────────────────────────────────────────────────────────────────

test("the modal standard: a title, a lead, one primary on the right after a quiet « Cancel », the reason it waits as a line", () => {
  const frame = (blocked: string | null, pending = false) =>
    render(
      <Dialog open>
        <ModalFrame
          title="Add models"
          lead="One line."
          onClose={noop}
          primary={{ label: "Add 2 models", pendingLabel: "Adding…", pending, blocked, onSubmit: noop }}
        >
          <input name="x" />
        </ModalFrame>
      </Dialog>,
    );
  const ready = frame(null);
  assert.match(ready, /Add models/);
  assert.match(ready, /One line\./);
  assert.equal(primaries(ready).length, 1);
  assert.match(primaryTag(ready), /type="submit"/);
  assert.doesNotMatch(primaryTag(ready), /disabled=""/);
  const footer = ready.slice(ready.indexOf("data-modal-footer"));
  assert.ok(footer.indexOf(">Cancel<") < footer.indexOf("data-primary"), "Cancel sits before the primary");
  assert.match(primary(ready), /Add 2 models/);
  const waits = frame("Tick a model, or type an id, to add it");
  assert.match(primaryTag(waits), /disabled=""/);
  assert.match(waits, /data-blocked="true">Tick a model, or type an id, to add it</);
  assert.match(primary(frame(null, true)), /Adding…/);
});

test("the modal standard: a reader sees the primary greyed with why", () => {
  const html = render(
    <Dialog open>
      <ModalFrame title="T" onClose={noop} primary={{ label: "Save provider", onSubmit: noop }}>
        {null}
      </ModalFrame>
    </Dialog>,
    false,
  );
  assert.match(primaryTag(html), /disabled=""/);
  assert.match(html, /data-blocked="true">[^<]*admin/i);
});

// ── the Providers page ──────────────────────────────────────────────────────────────────────────────

test("the providers page: Inference then Embeddings, the host's cards in the second", () => {
  const html = render(
    <ProvidersPage embeddings={<p data-embeddings-card>In process</p>} />,
    true,
    [[LLM_KEYS.providers, [LOCAL, GATEWAY]]],
  );
  const inference = html.indexOf('data-section="inference"');
  const embeddings = html.indexOf('data-section="embeddings"');
  assert.ok(inference >= 0 && embeddings > inference);
  assert.ok(html.indexOf('data-provider="gx"') > inference && html.indexOf('data-provider="gx"') < embeddings);
  assert.ok(html.indexOf("data-embeddings-card") > embeddings);
  // without the host's embeddings, no second section
  assert.doesNotMatch(render(<ProvidersPage />, true, [[LLM_KEYS.providers, [GATEWAY]]]), /data-section="embeddings"/);
});

function card(provider: CatalogProvider = GATEWAY, open = false, seed: [readonly unknown[], unknown][] = [], defaultModel?: string | null) {
  return render(
    <ProviderCard
      provider={provider}
      extras={{ defaultModel }}
      open={open}
      onToggle={noop}
      onEdit={noop}
      onKey={noop}
      onDelete={noop}
      onAddModels={noop}
    />,
    true,
    seed,
  );
}

test("a folded card: its name, id, state, default model and actions; the facts hidden", () => {
  const html = card(GATEWAY, false, [], "beta-7b");
  assert.match(html, /aria-expanded="false"/);
  assert.match(html, /Gateway X/);
  assert.match(html, />gx</);
  assert.match(html, /data-state="idle"[^>]*>.*checking… · key set/); // read on open: checking until it answers
  assert.match(html, /data-default-model="true"><span[^>]*>default model<\/span><span[^>]*>beta-7b</);
  assert.match(html, />Testing…</); // the read on open runs; « Test » once it answered
  assert.match(card(GATEWAY, false, tested(SERVED)), />Test</);
  assert.match(html, />Add models…</);
  assert.match(html, /aria-label="Actions of gx"/);
  assert.doesNotMatch(html, /data-facts/);
  assert.doesNotMatch(html, /Base URL/);
  // no default model set: it says so; the host saying nothing: nothing shown
  assert.match(card(GATEWAY, false, [], null), /no default model/);
  assert.doesNotMatch(card(GATEWAY, false), /default model/);
});

test("a folded card: « Add models… » without any test; on a disabled provider, greyed with why", () => {
  const html = card(GATEWAY, false);
  const add = html.slice(html.lastIndexOf("<button", html.indexOf(">Add models…<")), html.indexOf(">Add models…<"));
  assert.doesNotMatch(add, /disabled=""/);
  const off = card({ ...GATEWAY, enabled: false }, false);
  assert.match(off, /data-state="off"[^>]*>.*disabled · key set/);
  assert.match(off, /data-hint="Enable the provider to add its models"/);
  const offAdd = off.slice(off.lastIndexOf("<button", off.indexOf(">Add models…<")), off.indexOf(">Add models…<"));
  assert.match(offAdd, /disabled=""/);
});

test("a folded card: its connection read sets its state and latency; an `.env` provider says « Set in .env »", () => {
  assert.match(card(GATEWAY, false, tested(SERVED)), /data-state="ok"[^>]*>.*connected · 42 ms · key set/);
  const down = card(GATEWAY, false, tested({ ...SERVED, status: "unreachable", latency_ms: null, detail: "ConnectError", served: [] }));
  assert.match(down, /data-state="down"[^>]*>.*failing/);
  assert.match(down, /data-hint="ConnectError"/);
  const env = card(LOCAL, false);
  assert.match(env, /Set in \.env/);
  assert.doesNotMatch(env, /Actions of local/);
  assert.match(env, /data-state="idle"[^>]*>.*checking…</); // a self-hosted server without a key: no key word
});

test("an unfolded card: its facts, its last test's counts, a link to its models, never a list of ids", () => {
  const html = card(GATEWAY, true, tested(SERVED), "beta-7b");
  const facts = html.slice(html.indexOf("data-facts"));
  for (const term of ["Protocol", "Privacy", "Base URL", "Key", "Concurrency", "Last read", "Catalog"]) assert.match(facts, new RegExp(`>${term}<`));
  assert.match(facts, /ok · 42 ms · 3 served · 1 in the catalog · 2 new/);
  assert.match(facts, /href="\/console\/settings\/models\?provider=gx"[^>]*>3 models in the catalog</);
  assert.doesNotMatch(facts, /zeta-9b|eta-3b|beta-7b/);
  assert.match(card(GATEWAY, true), /Reading the models it serves…/);
  assert.match(card({ ...GATEWAY, enabled: false }, true), /Not read: the provider is disabled\./);
});

// ── the Models page ─────────────────────────────────────────────────────────────────────────────────

/** The Models page as Next would render it at `?provider=…`: the router's contexts, the catalog seeded. */
function modelsPage(search: string, usedBy: (id: string) => readonly string[] = () => []) {
  const router = { push: noop, replace: noop, refresh: noop, back: noop, forward: noop, prefetch: noop } as never;
  return render(
    <AppRouterContext.Provider value={router}>
      <PathnameContext.Provider value="/console/settings/models">
        <SearchParamsContext.Provider value={new URLSearchParams(search) as never}>
          <ModelsPage usedBy={usedBy} embeddings={[{ id: "embed-small", provider: "In process", details: ["fastembed"] }]} />
        </SearchParamsContext.Provider>
      </PathnameContext.Provider>
    </AppRouterContext.Provider>,
    true,
    [
      [LLM_KEYS.models, MODELS],
      [LLM_KEYS.providers, [LOCAL, GATEWAY]],
    ],
  );
}

test("the Models page: filtered on the URL's provider, Inference then a read-only Embeddings section", () => {
  const local = modelsPage("provider=local");
  assert.match(local, /<option value="local" selected="">/);
  assert.match(local, /data-model="local\/alpha-local"/);
  assert.doesNotMatch(local, /data-model="gx\//);
  assert.match(local, /1 of 4 models/);
  const all = modelsPage("");
  assert.equal(all.match(/data-model="/g)?.length, 4);
  assert.ok(all.indexOf('data-section="inference"') < all.indexOf('data-section="embeddings"'));
  assert.match(slice(all, "embedding", "embed-small"), /In process[\s\S]*fastembed[\s\S]*Set in \.env/);
  assert.equal(primaries(all).length, 0); // the page's « Add models » is a button, the modals are closed
  assert.match(all, /Add models</);
});

test("the Models page's rows: id and its parameters, provider and served now, scope, capabilities, verification, used by, actions", () => {
  const models = [{ ...MODELS[0], context: 32768, params: { temperature: 0.2 } }, ...MODELS.slice(1)];
  const html = render(
    <ModelTable
      models={models}
      usedBy={(id) => (id === "gx/beta-7b" ? ["Chat", "Stories"] : [])}
      served={(m) => (m.provider_id === "local" ? null : servedState(m.served_id, SERVED))}
      onEdit={noop}
      onRemove={noop}
    />,
  );
  const heads = [...html.matchAll(/<th class="[^"]*">([^<]*)</g)].map((m) => m[1]);
  assert.deepEqual(heads.slice(0, 6), ["Model", "Provider", "Scope", "Capabilities", "Verification", "Used by"]);
  const beta = slice(html, "model", "gx/beta-7b");
  assert.match(beta, />beta-7b</);
  assert.match(beta, /data-params="true">temp 0\.2 · ctx 32k</);
  assert.match(beta, /data-provider="true">Gateway X<[\s\S]*data-served="served"[\s\S]*serves it now/);
  assert.match(beta, /data-scope="true">product</);
  assert.match(beta, /data-capabilities="true">tools · JSON</);
  assert.match(beta, /data-verification="passed"[\s\S]*verified 2026-12-11/);
  assert.match(beta, /data-used-by[^>]*>Chat, Stories</);
  assert.doesNotMatch(beta, /data-chip/); // no chip on a healthy row: dots and words
  assert.doesNotMatch(beta, /data-verify/); // passed: verified again from its page
  // Edit and Remove sit in the row's hidden group, shown on hover and focus
  assert.match(beta, /data-row-actions="true">[\s\S]*>Edit<[\s\S]*>Remove</);
  assert.match(beta, /opacity-0[^"]*group-hover\/row:opacity-100[^"]*group-focus-within\/row:opacity-100[^"]*" data-row-actions/);
  const gamma = slice(html, "model", "gx/gamma-2b");
  assert.match(gamma, /not assigned/);
  assert.match(gamma, /data-params="true"><span title="Nothing set on this model[^>]*>provider defaults</);
  assert.match(gamma, /data-served="not_served"[\s\S]*does not serve it/);
  assert.match(gamma, /data-capabilities="true">none declared</);
  assert.match(gamma, /data-hint="Did not pass a tool call, the tool loop on 2026-12-10"/);
  assert.match(gamma, /failed 2026-12-10[\s\S]*missed a tool call, the tool loop/);
  assert.match(gamma, /data-verify="true"[^>]*>Verify</); // the next step, visible at rest
  const delta = slice(html, "model", "gx/delta-1b");
  assert.match(delta, />disabled</);
  assert.match(delta, /data-verification="never"[\s\S]*not verified/);
  const alpha = slice(html, "model", "local/alpha-local");
  assert.match(alpha, /data-served="unknown"[^>]*>[\s\S]*not read/); // Box was not read
  assert.match(alpha, /data-params="true"><span[^>]*>Alpha · </);
});

test("the Models page's table: a filter that keeps none says so, with « Clear filters »; the toolbar's « Clear » only when filtered", () => {
  const none = render(<ModelTable models={[]} usedBy={() => []} served={() => null} onEdit={noop} onRemove={noop} onClear={noop} />);
  assert.match(none, /data-no-match[\s\S]*No model matches these filters\.[\s\S]*>Clear filters</);
  assert.doesNotMatch(none, /data-model=/);
  assert.doesNotMatch(modelsPage(""), /data-clear/);
  const filtered = modelsPage("provider=gx");
  assert.match(filtered, /data-clear="true"[^>]*>Clear</);
  assert.match(filtered, /<select aria-label="Verification state"[\s\S]*>All states<[\s\S]*>Verified<[\s\S]*>Not verified<[\s\S]*>Failed</);
});

test("the Models page, empty and loading: an empty catalog keeps « Add models » only; a loading one shows the head and quiet rows", () => {
  const router = { push: noop, replace: noop, refresh: noop, back: noop, forward: noop, prefetch: noop } as never;
  const page = (seed: [readonly unknown[], unknown][]) =>
    render(
      <AppRouterContext.Provider value={router}>
        <PathnameContext.Provider value="/console/settings/models">
          <SearchParamsContext.Provider value={new URLSearchParams("") as never}>
            <ModelsPage />
          </SearchParamsContext.Provider>
        </PathnameContext.Provider>
      </AppRouterContext.Provider>,
      true,
      seed as never,
    );
  const empty = page([
    [LLM_KEYS.models, []],
    [LLM_KEYS.providers, [LOCAL, GATEWAY]],
  ]);
  assert.match(empty, /data-empty[\s\S]*No model in the catalog yet\.[\s\S]*« Add models » lists what a provider serves, or takes the ids you type\./);
  assert.match(empty, /Add models</);
  assert.doesNotMatch(empty, /Search models|<select/);
  const loading = page([[LLM_KEYS.providers, [LOCAL, GATEWAY]]]);
  assert.equal(loading.match(/data-loading/g)?.length, 3);
  assert.match(loading, />Capabilities</);
  assert.match(loading, /Search models/); // the filters stay while it loads
});

// ── « Add models » ──────────────────────────────────────────────────────────────────────────────────

test("add models: what is in the catalog is ticked, greyed, first and says so; « Select all » counts the new ones", () => {
  const html = render(
    <ServedPicker served={SERVED.served} query="" picked={new Set(["zeta-9b"])} onQuery={noop} onToggle={noop} onToggleAll={noop} />,
  );
  assert.match(html, /Select all new \(2\)/);
  const rows = [...html.matchAll(/<li data-in-catalog="true"|<li>/g)].map((m) => m[0]);
  assert.equal(rows[0], '<li data-in-catalog="true"');
  const inCatalog = html.slice(html.indexOf("data-in-catalog"), html.indexOf("</li>"));
  assert.match(inCatalog, /checked=""/);
  assert.match(inCatalog, /disabled=""/);
  assert.match(inCatalog, /in the catalog/);
  const zeta = html.slice(html.indexOf("zeta-9b") - 400, html.indexOf("zeta-9b"));
  assert.match(zeta, /checked=""/);
  assert.doesNotMatch(zeta, /disabled=""/);
  assert.match(
    render(<ServedPicker served={SERVED.served} query="nothing" picked={new Set()} onQuery={noop} onToggle={noop} onToggleAll={noop} />),
    /No served model matches the search/,
  );
});

/** The modal as « Add models… » on `gx` opens it, the card's « Test » already in the cache; `picked` ticks ids. */
function AddOn({ provider, picked = [] }: { provider: string; picked?: string[] }) {
  const s = useAddModels(provider, noop);
  return (
    <Dialog open>
      <AddModelsFrame state={{ ...s, picked: new Set(picked), ids: picked }} words={DEFAULT_HOST_WORDS} onClose={noop} />
    </Dialog>
  );
}

const ADD_SEED: [readonly unknown[], unknown][] = [
  [LLM_KEYS.providers, [LOCAL, GATEWAY, { ...GATEWAY, id: "off", label: "Off", enabled: false }]],
  [LLM_KEYS.models, MODELS],
  ...tested(SERVED),
];

test("add models opened on a provider: it is selected in the enabled list, its served ids listed against the catalog", () => {
  const html = render(<AddOn provider="gx" />, true, ADD_SEED);
  assert.match(html, /role="radio" aria-checked="true" data-provider="gx"/);
  assert.match(html, /role="radio" aria-checked="false" data-provider="local"/);
  assert.doesNotMatch(html, /data-provider="off"/); // the enabled providers only
  assert.match(html, /3 served · 1 in the catalog · 2 new/);
  for (const id of ["zeta-9b", "eta-3b", "beta-7b"]) assert.match(html, new RegExp(`>${id}</span>`));
  assert.match(html, /From the provider/);
  assert.match(html, /Type it/);
});

test("add models: its one primary counts what is ticked, and waits at none with the reason as a line", () => {
  const none = render(<AddOn provider="gx" />, true, ADD_SEED);
  assert.equal(primaries(none).length, 1);
  assert.match(primary(none), /Add models/);
  assert.match(primaryTag(none), /disabled=""/);
  assert.match(none, /data-blocked="true">Tick a model, or type an id, to add it</);
  const two = render(<AddOn provider="gx" picked={["zeta-9b", "eta-3b"]} />, true, ADD_SEED);
  assert.match(primary(two), /Add 2 models/);
  assert.doesNotMatch(primaryTag(two), /disabled=""/);
  assert.match(primary(render(<AddOn provider="gx" picked={["zeta-9b"]} />, true, ADD_SEED)), />Add 1 model$/);
});

test("add models: a provider that cannot list its models opens on « Type it »", () => {
  const seed: [readonly unknown[], unknown][] = [
    [LLM_KEYS.providers, [GATEWAY]],
    [LLM_KEYS.models, MODELS],
    ...tested({ ...SERVED, status: "refused", detail: "401", served: [] }),
  ];
  const html = render(<AddOn provider="gx" />, true, seed);
  assert.match(html, /aria-selected="true"[^>]*>Type it/);
  assert.match(html, /It cannot list its models now \(401\)/);
  assert.match(html, /Model ids/);
  assert.match(html, /Model file/);
});

// ── the assignment picker ───────────────────────────────────────────────────────────────────────────

const GX: ProviderOption = { provider: "gx", label: "Gateway X", model: "beta-7b", models: ["beta-7b", "gamma-2b"], refusal: null };
const BOX: ProviderOption = { provider: "local", label: "Box", model: "alpha-local", models: ["alpha-local"], refusal: null };
const GRAPH = { graph: "assistant", tools: true, json_schema: true, blocked: { "gx/gamma-2b": "gx/gamma-2b did not pass a tool call at its last verification (needs tools and JSON)" } };

function picker(choices: GraphChoices): string {
  return render(
    <Dialog open>
      <AssignmentPicker
        words={{ name: "Chat", does: "Answers in the app." }}
        graph={GRAPH}
        choices={choices}
        catalog={MODELS}
        served={(provider, model) => (provider === "gx" ? servedState(model, SERVED) : null)}
        onSave={resolved}
        onDone={noop}
      />
    </Dialog>,
  );
}

test("the assignment picker: the step and what it does, « current » on its model, « Use this model » waiting on it", () => {
  const html = picker({ providers: [BOX, GX], current: { provider: "gx", model: null }, defaultLabel: "Box" });
  assert.match(html, /Model of Chat/);
  assert.match(html, /Answers in the app\. A change applies to its next run/);
  const beta = slice(html, "model", "beta-7b");
  assert.match(html, /aria-checked="true"[^>]*data-model="beta-7b"/);
  assert.match(beta, /data-current="true"/);
  assert.match(beta, />current</);
  assert.match(beta, />Gateway X</);
  assert.match(beta, /data-served="served"/);
  assert.equal(primaries(html).length, 1);
  assert.match(primary(html), /Use this model/);
  assert.match(primaryTag(html), /disabled=""/);
  assert.match(html, /data-blocked="true">It runs on this model now</);
  assert.ok(html.indexOf('data-model="default"') < html.indexOf('data-model="alpha-local"'), "the environment default first");
});

test("the assignment picker: a model the guard refuses is greyed with why, last; an `.env` model never verified is selectable and marked", () => {
  const html = picker({ providers: [BOX, GX], current: { provider: "gx", model: null }, defaultLabel: "Box" });
  const gamma = slice(html, "model", "gamma-2b");
  assert.match(gamma, /data-blocked="true"/);
  assert.match(gamma, /disabled=""/);
  assert.match(gamma, /did not pass a tool call at its last verification/);
  assert.ok(html.indexOf('data-model="gamma-2b"') > html.indexOf('data-model="beta-7b"'));
  const alpha = slice(html, "model", "alpha-local");
  assert.doesNotMatch(alpha, /data-blocked/);
  assert.doesNotMatch(alpha, /disabled=""/);
  assert.match(alpha, /never verified/);
});

// ── « Add a provider » ──────────────────────────────────────────────────────────────────────────────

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

test("add a provider: radio cards, none chosen; name and id; « Add provider » waits, saying what is still to fill", () => {
  const html = addDialog(NEW_PROVIDER);
  assert.match(html, /Add a provider/);
  assert.match(html, /Pick a starting point, then check that it answers\./);
  assert.match(html, /role="radiogroup" aria-label="Start from"/);
  assert.match(html, /role="radio" aria-checked="false"[^>]*data-preset="Google AI Studio"[^>]*>.*Google AI Studio.*OpenAI-compatible · cloud/);
  assert.match(html, /role="radio" aria-checked="false"[^>]*data-preset="own"[^>]*>.*Your own server.*Any OpenAI-compatible server/);
  assert.ok(html.indexOf('data-preset="Google AI Studio"') < html.indexOf('data-preset="own"'));
  for (const section of ["Connection", "Privacy"]) assert.match(html, new RegExp(`<h3[^>]*>${section}</h3>`));
  assert.match(html, /<label[^>]*>Name<\/label>/); // labels above their field
  assert.match(html, /Lowercase, up to 16 characters\./);
  assert.match(html, /type="password"/);
  assert.match(html, /placeholder="Paste the key"/);
  assert.match(html, /aria-label="Show the key"/);
  assert.match(html, /aria-label="How the key is given"/);
  assert.match(html, /data-test-line="idle".*Not tested yet · once added, « Test » on its card reads \/models/);
  assert.match(html, /Cloud: every call is pseudonymised on the way out\./);
  assert.doesNotMatch(html, /This server is ours/);
  assert.equal(primaries(html).length, 1);
  assert.match(primary(html), /Add provider/);
  assert.match(primaryTag(html), /disabled=""/);
  assert.match(html, /data-blocked="true">To fill: name, id, base URL, key</);
});

test("add a provider: a preset fills the fields; « Add provider » goes once the key is given; a wrong id says so", () => {
  const google = pickPreset(NEW_PROVIDER, "Google AI Studio", DEFAULT_PRESETS);
  const html = addDialog(google);
  assert.match(html, /role="radio" aria-checked="true"[^>]*data-preset="Google AI Studio"/);
  assert.match(html, /name="label" value="Google AI Studio"/);
  assert.match(html, /name="id" value="google-ai-studio"/);
  assert.match(html, /Prefixes its models: google-ai-studio\/…/);
  assert.match(html, /name="base_url" value="https:\/\/generativelanguage\.googleapis\.com\/v1beta\/openai"/);
  assert.match(html, /data-blocked="true">To fill: key</);
  assert.doesNotMatch(primaryTag(addDialog(google, "typed-key")), /disabled=""/);
  const bad = addDialog({ ...google, draft: { ...google.draft, id: "bad_id" } }, "typed-key");
  assert.match(bad, /aria-invalid="true"/);
  assert.match(bad, /class="text-xs text-bad">lowercase letters/);
  assert.doesNotMatch(bad, /Prefixes its models/);
  assert.match(bad, /data-blocked="true">Fix the fields marked in red</);
});

test("add a provider: « Your own server » is self-hosted and asks one tick; the key's mode changes its field", () => {
  const own = pickPreset({ ...NEW_PROVIDER, draft: { ...NEW_PROVIDER.draft, label: "Gateway lab", id: "gateway-lab" } }, OWN_SERVER, DEFAULT_PRESETS);
  const asks = addDialog(own);
  assert.match(asks, /role="radio" aria-checked="true"[^>]*data-preset="own"/);
  assert.match(asks, /Self-hosted: the text stays on your server, so calls are not masked\./);
  assert.match(asks, /data-confirm="true"[^>]*>.*This server is ours\./);
  assert.match(asks, /data-blocked="true">To fill: base URL, key, the self-hosted confirmation</);
  const filled = { ...own, keyMode: "none" as const, confirmed: true, draft: { ...own.draft, base_url: "http://model-server.local:1234/v1" } };
  const ready = addDialog(filled);
  assert.match(ready, /A server that asks for no key\./);
  assert.doesNotMatch(ready, /type="password"/);
  assert.doesNotMatch(ready, /data-blocked/);
  assert.doesNotMatch(primaryTag(ready), /disabled=""/);
  const env = addDialog({ ...filled, keyMode: "env" });
  assert.match(env, /name="key_env"/);
  assert.match(env, /data-blocked="true">To fill: .env name</);
});

test("test line: a dot and its words per reading; « Test » before a run, « Test again » after, held while it runs", () => {
  const line = (node: ReactNode) => render(node);
  assert.match(line(<TestLine reading={{ kind: "idle" }} onTest={noop} />), /Not tested yet · reads \/models, sends no text.*>Test</);
  assert.match(line(<TestLine reading={{ kind: "ok", served: 9, ms: 42 }} onTest={noop} />), /data-state="ok".*Answers · 9 models served · 42 ms.*>Test again</);
  assert.match(line(<TestLine reading={{ kind: "slow", served: 1, ms: 2100 }} />), /data-state="degraded".*Answers slowly · 1 model served · 2\.1 s/);
  assert.match(line(<TestLine reading={{ kind: "refused" }} />), /data-state="down".*Refused · check the key/);
  assert.match(line(<TestLine reading={{ kind: "unreachable" }} />), /data-state="down".*Unreachable · check the base URL/);
  assert.match(line(<TestLine reading={{ kind: "not_openai" }} />), /data-state="degraded".*Not OpenAI-compatible · check the base URL/);
  assert.match(line(<TestLine reading={{ kind: "testing" }} onTest={noop} />), /Testing….*<button[^>]*disabled=""/);
  assert.match(line(<TestLine reading={{ kind: "idle" }} onTest={noop} canTest={false} />), /<button[^>]*disabled=""/);
  assert.doesNotMatch(line(<TestLine reading={{ kind: "ok", served: 9, ms: 42 }} />), /<button/);
});

// ── a model's window and quirks ──────────────────────────────────────────────────────────────────────

const WINDOW_LINE = "Window unknown: the host assumes 8,192.";
const HOST = { ...DEFAULT_HOST_WORDS, unknownWindow: WINDOW_LINE };

test("the Models page: a chat model with no window says so in one quiet line, in the host's words", () => {
  const models = [{ ...MODELS[0], context: 32768, context_source: "provider" as const }, ...MODELS.slice(1)];
  const html = render(<ModelTable models={models} words={HOST} usedBy={() => []} served={() => null} onEdit={noop} onRemove={noop} />);
  assert.doesNotMatch(slice(html, "model", "gx/beta-7b"), /data-window-unknown/);
  assert.match(slice(html, "model", "local/alpha-local"), /data-window-unknown[^>]*>[\s\S]*Window unknown: the host assumes 8,192\./);
  assert.doesNotMatch(slice(html, "model", "gx/delta-1b"), /data-window-unknown/); // disabled: it runs no turn
});

const QUIRKS = [
  { name: "strip_thought", stage: "stream", help: "removes the thought block written before the answer" },
  { name: "recover_tool_calls", stage: "answer", help: "reads a tool call written as text" },
];

function editor(model: (typeof MODELS)[number], seed: [readonly unknown[], unknown][] = []) {
  return render(
    <Dialog open>
      <ModelEditor model={model} words={HOST} onDone={noop} />
    </Dialog>,
    true,
    seed,
  );
}

test("the model editor: where the window came from under it, the quirk boxes and their help from the API", () => {
  const read = { ...MODELS[3], context: 32768, context_source: "provider" as const, quirks: ["recover_tool_calls"] };
  const html = editor(read, [[LLM_KEYS.quirks, QUIRKS]]);
  assert.match(html, /From the provider: « Test » refreshes it/);
  assert.match(html, /data-quirk="strip_thought"[\s\S]*removes the thought block/);
  assert.match(html, /data-quirk="recover_tool_calls"[^>]*><input type="checkbox"[^>]*checked=""/);
  assert.doesNotMatch(html, /Reading the quirks/);
  assert.match(editor({ ...read, context_source: "po" }), /Set by you: « Test » never changes it/);
  assert.match(editor({ ...read, context: null, context_source: null }), /Unknown: the provider reports none/);
});

test("the model editor: before the quirk list loads, the model's own quirks stay shown", () => {
  const html = editor({ ...MODELS[3], quirks: ["recover_tool_calls"] });
  assert.match(html, /data-quirk="recover_tool_calls"/);
  assert.doesNotMatch(html, /data-quirk="strip_thought"/);
  assert.match(html, /Reading the quirks the API knows…/);
});

test("the assignments warn under a graph that fits its window when its model's window is unknown", () => {
  const graphs = [
    { graph: "assistant", tools: true, json_schema: true, window: true, model: "local/alpha-local" },
    { graph: "analyze", tools: false, json_schema: true, window: false, model: "local/alpha-local" },
    { graph: "stories", tools: false, json_schema: true, window: true, model: "gx/beta-7b" },
  ];
  const models = MODELS.map((m) => (m.id === "gx/beta-7b" ? { ...m, context: 32768 } : m));
  const html = render(
    <AssignmentTable
      graphs={graphs}
      words={HOST}
      describe={(g) => ({ name: g.graph, does: "" })}
      current={(g) => ({ providerLabel: "Box", model: g.model, fromDefault: false, id: g.model })}
      choices={() => ({ providers: [BOX, GX], current: null, defaultLabel: "Box" })}
      onSave={resolved}
    />,
    true,
    [[LLM_KEYS.models, models]],
  );
  const chat = slice(html, "graph", "assistant");
  assert.match(chat, /data-window-warning[\s\S]*Window unknown: the host assumes 8,192\./);
  assert.match(chat, /href="\/console\/settings\/models\/local\/alpha-local"[^>]*>Open the model</);
  assert.doesNotMatch(slice(html, "graph", "analyze"), /data-window-warning/); // it does not fit its calls
  assert.doesNotMatch(slice(html, "graph", "stories"), /data-window-warning/); // its model's window is known
});
