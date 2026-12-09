/**
 * Fails when a key of the product dictionary is read by no screen (TU.13). Run by `pnpm lint`.
 *
 * `lib/i18n/fr.ts` is the reference (`en.ts` is checked against it by `satisfies Dictionary`, so a key deleted
 * from one must go from the other). The check asks the TypeScript checker, not a text search: every property read
 * in the web's sources (`t.chat.title`, `h.open` on an alias `const h = t.chat.history`, a destructured
 * `{ open } = t.chat.history`, a literal index `t.x["y"]`) is resolved to the `fr.ts` key it reads.
 *
 * Keys read by data, which no checker can follow, count as read in three explicit ways (directly or through an
 * alias):
 * - an object indexed by a value (`t.catalogue.sortMenu[key]`) has all its keys read;
 * - an object handed on to something typed otherwise (`progressText(t.analysisRun, …)` whose parameter is
 *   `RunWords`, `Object.entries(t.x)`, a spread) has all its keys read: hand a section's piece on, not the section;
 * - a map written `{ … } as Record<…>` in `fr.ts` is a lookup table: it is checked as one key, its entries are not.
 * Anything else read by a built name goes in ALLOWLIST below, with its reason.
 */
import path from "node:path";
import { fileURLToPath } from "node:url";
import ts from "typescript";

/** Keys read by a name built at run time that the rules above do not cover: `path` → why. Empty today. */
const ALLOWLIST = new Map([]);

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const FR = path.join(ROOT, "lib/i18n/fr.ts");
const EN = path.join(ROOT, "lib/i18n/en.ts");

const config = ts.getParsedCommandLineOfConfigFile(path.join(ROOT, "tsconfig.json"), {}, {
  ...ts.sys,
  onUnRecoverableConfigFileDiagnostic: (d) => {
    throw new Error(ts.flattenDiagnosticMessageText(d.messageText, "\n"));
  },
});
const program = ts.createProgram({ rootNames: config.fileNames, options: { ...config.options, incremental: false } });
const checker = program.getTypeChecker();
const frFile = program.getSourceFile(FR);
if (!frFile) throw new Error(`${FR} is not in the program`);

/** Every key of the `fr` object, by its declaration node: its dotted path, its children, whether it is a table. */
const keys = new Map(); // declaration node → { path, children: node[], table: boolean }

function walk(object, prefix) {
  const children = [];
  for (const prop of object.properties) {
    if (!(ts.isPropertyAssignment(prop) || ts.isMethodDeclaration(prop) || ts.isShorthandPropertyAssignment(prop))) continue;
    const name = prop.name && (ts.isIdentifier(prop.name) || ts.isStringLiteral(prop.name)) ? prop.name.text : null;
    if (name === null) continue;
    const keyPath = prefix ? `${prefix}.${name}` : name;
    const entry = { path: keyPath, children: [], table: false };
    keys.set(prop, entry);
    children.push(prop);
    if (ts.isPropertyAssignment(prop)) {
      let value = prop.initializer;
      while (ts.isSatisfiesExpression(value) || ts.isParenthesizedExpression(value)) value = value.expression;
      if (ts.isAsExpression(value)) {
        entry.table = true; // `{ … } as Record<…>`: read by data, checked as one key
      } else if (ts.isObjectLiteralExpression(value)) {
        entry.children = walk(value, keyPath);
      }
    }
  }
  return children;
}

ts.forEachChild(frFile, (node) => {
  if (!ts.isVariableStatement(node)) return;
  for (const decl of node.declarationList.declarations) {
    if (ts.isIdentifier(decl.name) && decl.name.text === "fr" && decl.initializer && ts.isObjectLiteralExpression(decl.initializer)) {
      walk(decl.initializer, "");
    }
  }
});
if (keys.size === 0) throw new Error("no `fr` dictionary found in lib/i18n/fr.ts");

const read = new Set(); // declarations read directly
const readWhole = new Set(); // declarations whose every key counts as read

/** The `fr.ts` key a symbol stands for, if any. */
function keyOf(symbol) {
  if (!symbol) return null;
  const s = symbol.flags & ts.SymbolFlags.Alias ? checker.getAliasedSymbol(symbol) : symbol;
  for (const decl of s.declarations ?? []) if (keys.has(decl)) return decl;
  return null;
}

/** The key whose object a type is (an alias `const a = t.analysisRun` has that type), known by its keys' declarations. */
function keyOfObject(type) {
  if (!type) return null;
  const first = type.getProperties()[0];
  const child = first && keyOf(first);
  if (!child) return null;
  const owner = child.parent.parent; // key → object literal → the key that holds it (or `fr` itself)
  return keys.has(owner) ? owner : null;
}

/** Whether the value at `expr` goes on as the same dictionary object (an alias, a typed prop), not as data. */
function staysTyped(expr) {
  const parent = expr.parent;
  // `const h = t.chat.history` (no annotation): reads through `h` are followed by its type.
  if (ts.isVariableDeclaration(parent) && parent.initializer === expr && !parent.type && ts.isIdentifier(parent.name)) return true;
  // `(t.x)`, `t.x!`: judged by where the whole expression goes.
  if (ts.isParenthesizedExpression(parent) || ts.isNonNullExpression(parent)) return staysTyped(parent);
  const contextual = checker.getContextualType(expr);
  if (!contextual) return true; // no target type: a statement, an inferred return, a JSX child
  const target = keyOfObject(contextual);
  return target !== null && target === keyOfObject(checker.getTypeAtLocation(expr));
}

/** Where a value of the dictionary goes: down by a name (that key's own visit), or on as data (read whole). */
function follow(expr, decl) {
  const parent = expr.parent;
  if (ts.isPropertyAccessExpression(parent) && parent.expression === expr) return;
  if (ts.isElementAccessExpression(parent) && parent.expression === expr) {
    if (!ts.isStringLiteralLike(parent.argumentExpression)) readWhole.add(decl); // indexed by a value
    return;
  }
  if (ts.isCallExpression(parent) && parent.expression === expr) return; // a message function, called
  if (ts.isVariableDeclaration(parent) && ts.isObjectBindingPattern(parent.name)) return; // destructured: below
  if (!staysTyped(expr)) readWhole.add(decl);
}

/** An identifier that stands for a value here (not a name being declared, not a type, not a property's name). */
function isValue(node) {
  const parent = node.parent;
  if (ts.isPropertyAccessExpression(parent)) return parent.expression === node;
  if (ts.isShorthandPropertyAssignment(parent)) return true;
  if ("name" in parent && parent.name === node) return false;
  if (ts.isTypeReferenceNode(parent) || ts.isQualifiedName(parent) || ts.isTypeQueryNode(parent)) return false;
  if (ts.isImportSpecifier(parent) || ts.isExportSpecifier(parent) || ts.isImportClause(parent)) return false;
  return true;
}

function visit(node) {
  if (ts.isPropertyAccessExpression(node)) {
    const decl = keyOf(checker.getSymbolAtLocation(node.name));
    if (decl) {
      read.add(decl);
      follow(node, decl);
    }
  } else if (ts.isElementAccessExpression(node) && ts.isStringLiteralLike(node.argumentExpression)) {
    const decl = keyOf(checker.getTypeAtLocation(node.expression).getProperty(node.argumentExpression.text));
    if (decl) {
      read.add(decl);
      follow(node, decl);
    }
  } else if (ts.isIdentifier(node) && isValue(node)) {
    const decl = keyOfObject(checker.getTypeAtLocation(node)); // an alias of an object of the dictionary
    if (decl) follow(node, decl);
  } else if (ts.isBindingElement(node) && ts.isObjectBindingPattern(node.parent)) {
    const name = node.propertyName ?? node.name;
    if (ts.isIdentifier(name)) {
      const decl = keyOf(checker.getTypeAtLocation(node.parent).getProperty(name.text));
      if (decl) read.add(decl); // destructured into a local: its reads are followed through the local's type
    }
  }
  ts.forEachChild(node, visit);
}

for (const file of program.getSourceFiles()) {
  if (file.isDeclarationFile || file.fileName.includes("/node_modules/")) continue;
  if (path.resolve(file.fileName) === FR || path.resolve(file.fileName) === EN) continue;
  visit(file);
}

/** A key is read when it is, when one of its keys is, or when an object above it is read whole. */
const used = new Map();
function isUsed(decl, inherited) {
  const entry = keys.get(decl);
  const whole = inherited || readWhole.has(decl) || ALLOWLIST.has(entry.path);
  let any = whole || read.has(decl);
  for (const child of entry.children) any = isUsed(child, whole) || any;
  used.set(decl, any);
  return any;
}
const roots = [...keys].filter(([, e]) => !e.path.includes(".")).map(([d]) => d);
for (const root of roots) isUsed(root, false);

/** The highest unused keys: an unused object is reported once, not key by key. */
const unused = [];
function collect(decl) {
  const entry = keys.get(decl);
  if (!used.get(decl)) return unused.push(entry.path);
  entry.children.forEach(collect);
}
roots.forEach(collect);

for (const stale of ALLOWLIST.keys()) {
  if (![...keys.values()].some((e) => e.path === stale)) unused.push(`${stale} (in ALLOWLIST, no longer in fr.ts)`);
}

if (unused.length > 0) {
  console.error(`i18n: ${unused.length} key(s) of lib/i18n/fr.ts read by no screen (delete them from fr.ts and en.ts):`);
  for (const p of unused) console.error(`  ${p}`);
  process.exit(1);
}
console.log(`i18n: all ${keys.size} keys of lib/i18n/fr.ts are read`);
