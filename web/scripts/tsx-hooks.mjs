/**
 * Node module hooks that let `node --test` import the console's `.tsx` views (the bench's render checks): a
 * `.ts`/`.tsx` file is transpiled by TypeScript (JSX to `react/jsx-runtime`, types stripped, no type check: `pnpm
 * typecheck` does that), `@/…` resolves from the web's root as `tsconfig.json` says, and an import with no extension
 * finds its `.ts`, `.tsx` or `index` file (a package's subpath, its `.js` file) as the bundler would. Registered by
 * `scripts/tsx-register.mjs`.
 */
import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import ts from "typescript";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const EXTENSIONS = [".ts", ".tsx", "/index.ts", "/index.tsx"];

function local(base) {
  if (existsSync(base) && !base.endsWith("/") && /\.[cm]?[jt]sx?$/.test(base)) return base;
  for (const ext of EXTENSIONS) if (existsSync(base + ext)) return base + ext;
  return null;
}

export async function resolve(specifier, context, next) {
  let base = null;
  if (specifier.startsWith("@/")) base = path.join(ROOT, specifier.slice(2));
  else if ((specifier.startsWith("./") || specifier.startsWith("../")) && context.parentURL?.startsWith("file:")) {
    base = path.resolve(path.dirname(fileURLToPath(context.parentURL)), specifier);
  }
  const found = base === null ? null : local(base);
  if (found !== null) return { url: pathToFileURL(found).href, shortCircuit: true };
  try {
    return await next(specifier, context);
  } catch (e) {
    // A package subpath with no `exports` map (`next/link`): the bundler finds its `.js` file, so does this.
    if (e?.code !== "ERR_MODULE_NOT_FOUND" || specifier.startsWith(".") || /\.[cm]?js$/.test(specifier)) throw e;
    return next(`${specifier}.js`, context);
  }
}

export async function load(url, context, next) {
  if (!url.startsWith("file:") || !/\.tsx?$/.test(url) || url.includes("/node_modules/")) return next(url, context);
  const source = readFileSync(fileURLToPath(url), "utf8");
  const { outputText } = ts.transpileModule(source, {
    fileName: fileURLToPath(url),
    compilerOptions: {
      module: ts.ModuleKind.ESNext,
      target: ts.ScriptTarget.ES2022,
      jsx: ts.JsxEmit.ReactJSX,
      verbatimModuleSyntax: false,
      esModuleInterop: true,
    },
  });
  return { format: "module", source: outputText, shortCircuit: true };
}
