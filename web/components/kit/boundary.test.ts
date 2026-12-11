/**
 * The template boundary on the web side (ADR-121, the bench's pattern of ADR-120): the console kit knows nothing of
 * René.
 *
 * `components/kit/` is what another project copies; René's pieces (his graphs' words, the embeddings card, the
 * environment's view, the assignments' health and last runs) live in `app/console/settings/`, whose pages plug them in.
 * The walk follows the import graph from every file of `components/kit/` (tests included), through `@/` and relative
 * imports, into whatever those reach: every module it reaches must be the kit's own, the UI kit (`components/ui/`), the
 * shared libraries (`lib/`) or the console's shell (`app/console/_components/`, `_lib/`). Anything else fails with the
 * chain that reached it: a settings page, René's words, any other page of the app.
 *
 * A `.ts` file (no JSX), so `node --test` strips its types without a loader.
 */
import assert from "node:assert/strict";
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { dirname, join, relative, resolve } from "node:path";
import { test } from "node:test";

const WEB = resolve(import.meta.dirname, "..", "..");
const KIT = "components/kit/";
const ALLOWED = [KIT, "components/ui/", "lib/", "app/console/_components/", "app/console/_lib/"];
const EXTENSIONS = [".ts", ".tsx", "/index.ts", "/index.tsx"];
const IMPORT = /(?:import|export)\s[^"']*?from\s*["']([^"']+)["']|import\s*\(\s*["']([^"']+)["']\s*\)|import\s+["']([^"']+)["']/g;

function files(dir: string): string[] {
  return readdirSync(join(WEB, dir)).flatMap((name) => {
    const path = `${dir}${name}`;
    if (statSync(join(WEB, path)).isDirectory()) return files(`${path}/`);
    return /\.tsx?$/.test(name) ? [path] : [];
  });
}

/** An import specifier as a file of the web app (relative to it), or null: a package's. */
function target(from: string, spec: string): string | null {
  let base: string;
  if (spec.startsWith("@/")) base = join(WEB, spec.slice(2));
  else if (spec.startsWith(".")) base = resolve(WEB, dirname(from), spec);
  else return null;
  const found = ["", ...EXTENSIONS].map((ext) => base + ext).find((p) => existsSync(p) && statSync(p).isFile());
  return found ? relative(WEB, found) : relative(WEB, base);
}

export function imports(path: string): string[] {
  const text = readFileSync(join(WEB, path), "utf8");
  return [...text.matchAll(IMPORT)]
    .map((m) => target(path, m[1] ?? m[2] ?? m[3]))
    .filter((p): p is string => p !== null);
}

export const refused = (path: string) => !ALLOWED.some((root) => path.startsWith(root));

/** Every module the roots reach, with the shortest chain that reaches it; a refused module is not followed. */
export function walk(roots: string[]): Map<string, string[]> {
  const chains = new Map(roots.map((r) => [r, [r]]));
  const todo = [...roots];
  while (todo.length) {
    const path = todo.shift() as string;
    if (refused(path) || !existsSync(join(WEB, path))) continue;
    for (const found of imports(path)) {
      if (chains.has(found)) continue;
      chains.set(found, [...(chains.get(path) as string[]), found]);
      todo.push(found);
    }
  }
  return chains;
}

test("the console kit reaches no René module, directly or through another", () => {
  const leaks = [...walk(files(KIT)).entries()].filter(([path]) => refused(path)).map(([, chain]) => chain.join(" → "));
  assert.deepEqual(leaks, [], `the console kit reaches beyond its boundary:\n${leaks.join("\n")}`);
});

test("the walk reads the kit, follows it past the kit and refuses what it should", () => {
  const roots = files(KIT);
  assert.ok(roots.includes("components/kit/console/providers.tsx") && roots.includes("components/kit/boundary.test.ts"));
  const reached = walk(roots);
  assert.ok(reached.has("app/console/_components/can-act.tsx"), "followed into the console's shell");
  assert.ok([...reached.keys()].some((p) => p.startsWith("lib/")), "followed into the shared libraries");
  assert.ok(refused("app/console/settings/rene.ts") && refused("app/console/settings/providers/providers-settings.tsx"));
  assert.ok(refused("app/(app)/stories/page.tsx") && !refused("components/ui/button.tsx"));
  // The pages that plug René in reach him (resolved imports): a kit component importing one would leak.
  assert.ok(imports("app/console/settings/models/models-settings.tsx").includes("app/console/settings/rene.ts"));
  assert.ok(imports("app/console/settings/models/models-settings.tsx").includes("components/kit/console/models.tsx"));
});
