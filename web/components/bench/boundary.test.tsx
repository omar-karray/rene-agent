/**
 * The template boundary on the web side (ADR-120): the bench's generic components know nothing of René.
 *
 * `components/bench/` is what another project copies; René's pieces (his trace, his summary, his generator form)
 * live in `app/console/bench/rene/`, and the console's bench pages under `app/console/bench/` plug them in. The walk
 * follows the import graph from every file of `components/bench/` (tests included), through `@/` and relative
 * imports, into whatever those reach: every module it reaches must be the bench's own, the UI kit
 * (`components/ui/`, the workspace's panes and dividers `components/workspace/`, the generated marks
 * `components/generated.tsx`), the console kit `components/kit/` (its modal standard and fields; René-free under its own
 * boundary test, ADR-121), the shared libraries (`lib/`) or the console's shell (`app/console/_components/`,
 * `_lib/`). Anything else fails with the chain that reached it: René's renderer, a bench page, any other page of the
 * app.
 */
import assert from "node:assert/strict";
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { dirname, join, relative, resolve } from "node:path";
import { test } from "node:test";

const WEB = resolve(import.meta.dirname, "..", "..");
const CORE = "components/bench/";
const ALLOWED = [
  CORE,
  "components/ui/",
  "components/workspace/",
  "components/generated.tsx",
  "components/kit/",
  "lib/",
  "app/console/_components/",
  "app/console/_lib/",
];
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

test("the bench's components reach no René module, directly or through another", () => {
  const leaks = [...walk(files(CORE)).entries()].filter(([path]) => refused(path)).map(([, chain]) => chain.join(" → "));
  assert.deepEqual(leaks, [], `the bench's components reach beyond their boundary:\n${leaks.join("\n")}`);
});

test("the walk reads the components, follows them past the bench and refuses what it should", () => {
  const roots = files(CORE);
  assert.ok(roots.includes("components/bench/workbench/workbench.tsx") && roots.includes("components/bench/target.tsx"));
  const reached = walk(roots);
  assert.ok([...reached.keys()].some((p) => p.startsWith("lib/")), "followed into the shared libraries");
  assert.ok(refused("app/console/bench/rene/renderer.tsx") && refused("app/console/bench/bench-page.tsx"));
  assert.ok(refused("app/(app)/stories/page.tsx") && !refused("components/ui/tooltip.tsx"));
  // The page that plugs René in reaches him (a relative import, resolved): a component importing it would leak.
  assert.ok(imports("app/console/bench/target.tsx").includes("app/console/bench/rene/renderer.tsx"));
  assert.ok(imports("app/console/bench/target.tsx").includes("components/bench/target.tsx"));
});
