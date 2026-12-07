// Purity check for the simulation folder (docs/spike/sim-spec.md, section 2).
// Scans src/sim/**/*.ts and fails with file, line and reason on any banned construct.
// Comments and the text of string and template literals are ignored.
// Usage: node tools/check-sim-purity.mjs [--allow-sim-index-import] [folder]   (default: src/sim)
// --allow-sim-index-import also accepts imports of ../sim/index.ts, the public API of the
// simulation next to the folder (match-spec section 7: the computer player in src/ai).

import { readdirSync, readFileSync, statSync } from 'node:fs';
import { dirname, isAbsolute, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { findModuleSpecifiers, isPropertyName, tokenize } from './lib/js-lexer.mjs';

const projectRoot = join(dirname(fileURLToPath(import.meta.url)), '..');

const ALLOWED_MATH_MEMBERS = new Set(['imul', 'abs', 'min', 'max', 'floor', 'trunc', 'sign', 'clz32']);

/** @type {ReadonlyMap<string, string>} identifier -> reason */
const BANNED_GLOBALS = new Map([
  ['Date', 'Date is a clock'],
  ['performance', 'performance is a clock'],
  ['setTimeout', 'timers are not allowed'],
  ['setInterval', 'timers are not allowed'],
  ['setImmediate', 'timers are not allowed'],
  ['requestAnimationFrame', 'timers are not allowed'],
  ['console', 'console is not allowed'],
  ['Float32Array', 'floating-point arrays are not allowed'],
  ['Float64Array', 'floating-point arrays are not allowed'],
  // Global objects reach banned members (globalThis.Math.random, globalThis.Date) by property access.
  ['globalThis', 'global objects are not allowed'],
  ['global', 'global objects are not allowed'],
  ['self', 'global objects are not allowed'],
  ['window', 'global objects are not allowed'],
  ['eval', 'eval is not allowed'],
  ['Function', 'the Function constructor is not allowed'],
  ['Reflect', 'Reflect is not allowed (it can enumerate object keys)'],
  ['process', 'Node APIs are not allowed'],
  ['require', 'Node APIs are not allowed'],
  ['document', 'DOM APIs are not allowed'],
  ['navigator', 'DOM APIs are not allowed'],
  ['fetch', 'network APIs are not allowed'],
  ['Map', 'Map is not allowed: iteration order must come from entity indices'],
  ['Set', 'Set is not allowed: iteration order must come from entity indices'],
  ['WeakMap', 'WeakMap is not allowed'],
  ['WeakSet', 'WeakSet is not allowed'],
]);

const OBJECT_ITERATION_MEMBERS = new Set(['keys', 'values', 'entries', 'getOwnPropertyNames', 'getOwnPropertySymbols']);

const INTEGER_CONVERSIONS = new Set(['floor', 'trunc']);

/** @typedef {{ file: string, line: number, reason: string }} Violation */
/** @typedef {import('./lib/js-lexer.mjs').Token} Token */

/** @param {string} dir @returns {string[]} */
function listTypeScriptFiles(dir) {
  const files = [];
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) files.push(...listTypeScriptFiles(path));
    else if (entry.isFile() && entry.name.endsWith('.ts')) files.push(path);
  }
  return files.sort();
}

/** @param {Token | undefined} token @param {string} value */
function isPunct(token, value) {
  return token !== undefined && token.type === 'punct' && token.value === value;
}

/** @param {Token | undefined} token @param {string} value */
function isIdent(token, value) {
  return token !== undefined && token.type === 'ident' && token.value === value;
}

/** @param {string} literal */
function hasFloatSyntax(literal) {
  if (/^0[xXoObB]/.test(literal)) return false;
  return literal.includes('.') || /[eE]/.test(literal);
}

/**
 * @param {Token[]} tokens
 * @param {number} i index of a "Math" identifier that is not a property name
 * @returns {string | null} reason, or null when the use is allowed
 */
function checkMathUse(tokens, i) {
  const dot = tokens[i + 1];
  const member = tokens[i + 2];
  if ((isPunct(dot, '.') || isPunct(dot, '?.')) && member?.type === 'ident') {
    return ALLOWED_MATH_MEMBERS.has(member.value) ? null : `Math.${member.value} is not in the allow-list`;
  }
  return 'Math may only be used as Math.<allowed member>';
}

/**
 * True when `enum` / `namespace` / `module` at index i starts a declaration.
 * `enum` is a reserved word, so any use outside a property name counts.
 * @param {Token[]} tokens @param {number} i
 */
function isDeclarationKeyword(tokens, i) {
  const token = tokens[i];
  const next = tokens[i + 1];
  if (token.value === 'enum') return true;
  return next !== undefined && (next.type === 'ident' || next.type === 'string') && token.line === next.line;
}

/**
 * @typedef {object} ImportRule
 * @property {string} folder imports that resolve inside this folder are allowed
 * @property {string | null} extraFile one more file that may be imported, or null
 */

/** @param {ImportRule} importRule @param {string} filePath @param {Token[]} tokens @returns {Violation[]} */
function checkTokens(importRule, filePath, tokens) {
  /** @type {Violation[]} */
  const violations = [];
  const report = (/** @type {Token} */ token, /** @type {string} */ reason) =>
    violations.push({ file: filePath, line: token.line, reason });

  for (let i = 0; i < tokens.length; i += 1) {
    const token = tokens[i];
    if (token.type === 'number' && hasFloatSyntax(token.value)) {
      report(token, `numeric literal ${token.value} has a decimal point or exponent`);
    }
    if (token.type !== 'ident') continue;
    if (isPropertyName(tokens, i)) {
      // A Math object reached by property access (for example through an alias of the global
      // object) gets the same member check.
      if (token.value === 'Math' && isMemberAccess(tokens, i)) {
        const reason = checkMathUse(tokens, i);
        if (reason !== null) report(token, reason);
      }
      continue;
    }

    if (token.value === 'Math') {
      const reason = checkMathUse(tokens, i);
      if (reason !== null) report(token, reason);
    } else if (token.value === 'Object' && isMemberAccess(tokens, i) && OBJECT_ITERATION_MEMBERS.has(tokens[i + 2].value)) {
      report(token, `Object.${tokens[i + 2].value} is not allowed: iterate entities by ascending index`);
    } else if (token.value === 'for' && isForInLoop(tokens, i)) {
      report(token, 'for...in is not allowed: iterate entities by ascending index');
    } else if (BANNED_GLOBALS.has(token.value)) {
      report(token, `${token.value}: ${BANNED_GLOBALS.get(token.value)}`);
    } else if (['enum', 'namespace', 'module'].includes(token.value) && isDeclarationKeyword(tokens, i)) {
      report(token, `${token.value} declarations are not allowed`);
    } else if (token.value === 'import' && isPunct(tokens[i + 1], '(')) {
      report(token, 'dynamic import() is not allowed');
    }
  }

  for (const token of findUnconvertedDivisions(tokens)) {
    report(token, 'division "/" must be inside Math.floor(...) or Math.trunc(...)');
  }

  for (const { token, dynamic } of findModuleSpecifiers(tokens)) {
    if (dynamic) continue; // already reported as dynamic import()
    if (!isAllowedImport(importRule, filePath, token.value)) {
      report(token, `import from outside the simulation folder: "${token.value}"`);
    }
  }
  return violations;
}

/** True when the token at i is followed by "." or "?." and an identifier. @param {Token[]} tokens @param {number} i */
function isMemberAccess(tokens, i) {
  return (isPunct(tokens[i + 1], '.') || isPunct(tokens[i + 1], '?.')) && tokens[i + 2]?.type === 'ident';
}

/** True when the `for` at index i heads a for...in loop. @param {Token[]} tokens @param {number} i */
function isForInLoop(tokens, i) {
  if (!isPunct(tokens[i + 1], '(')) return false;
  let depth = 0;
  for (let k = i + 1; k < tokens.length; k += 1) {
    const token = tokens[k];
    if (isPunct(token, '(') || isPunct(token, '[') || isPunct(token, '{')) depth += 1;
    else if (isPunct(token, ')') || isPunct(token, ']') || isPunct(token, '}')) {
      depth -= 1;
      if (depth === 0) return false;
    } else if (depth === 1 && isIdent(token, 'in') && !isPropertyName(tokens, k)) return true;
  }
  return false;
}

/**
 * Rule 1 allows "/" only together with an integer conversion in the same expression: every
 * division operator must sit inside the arguments of a Math.floor or Math.trunc call.
 * @param {Token[]} tokens
 * @returns {Token[]} the division operators that are not
 */
function findUnconvertedDivisions(tokens) {
  /** @type {boolean[]} per open bracket: whether it opens a Math.floor / Math.trunc call */
  const open = [];
  let convertedDepth = 0;
  const found = [];
  for (let i = 0; i < tokens.length; i += 1) {
    const token = tokens[i];
    if (token.type !== 'punct') continue;
    if (token.value === '(' || token.value === '[' || token.value === '{') {
      const converts = token.value === '(' && isIntegerConversionCall(tokens, i);
      open.push(converts);
      if (converts) convertedDepth += 1;
    } else if (token.value === ')' || token.value === ']' || token.value === '}') {
      if (open.pop() === true) convertedDepth -= 1;
    } else if (token.value === '/' && convertedDepth === 0) {
      found.push(token);
    }
  }
  return found;
}

/** True when the "(" at index i follows `Math.floor` or `Math.trunc`. @param {Token[]} tokens @param {number} i */
function isIntegerConversionCall(tokens, i) {
  const member = tokens[i - 1];
  return (
    member?.type === 'ident' &&
    INTEGER_CONVERSIONS.has(member.value) &&
    isPunct(tokens[i - 2], '.') &&
    isIdent(tokens[i - 3], 'Math') &&
    !isPropertyName(tokens, i - 3)
  );
}

/** @param {ImportRule} importRule @param {string} filePath @param {string} specifier */
function isAllowedImport(importRule, filePath, specifier) {
  if (!specifier.startsWith('./') && !specifier.startsWith('../')) return false;
  const target = resolve(dirname(filePath), specifier);
  if (target === importRule.extraFile) return true;
  const rel = relative(importRule.folder, target);
  return rel !== '' && !rel.startsWith('..') && !isAbsolute(rel);
}

/** @param {ImportRule} importRule @param {string} filePath @returns {Violation[]} */
function checkFile(importRule, filePath) {
  let tokens;
  try {
    tokens = tokenize(readFileSync(filePath, 'utf8'));
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    const line = Number(/^line (\d+)/.exec(message)?.[1] ?? 0);
    return [{ file: filePath, line, reason: `cannot tokenize: ${message}` }];
  }
  return checkTokens(importRule, filePath, tokens);
}

const ALLOW_SIM_INDEX_FLAG = '--allow-sim-index-import';
const USAGE = `usage: node tools/check-sim-purity.mjs [${ALLOW_SIM_INDEX_FLAG}] [folder]`;

function main() {
  const args = process.argv.slice(2);
  const allowSimIndex = args[0] === ALLOW_SIM_INDEX_FLAG;
  const folders = allowSimIndex ? args.slice(1) : args;
  if (folders.length > 1 || folders.some((arg) => arg.startsWith('--'))) {
    console.error(USAGE);
    process.exit(1);
  }
  const simDir = folders.length === 1 ? resolve(folders[0]) : join(projectRoot, 'src', 'sim');
  if (!statSync(simDir, { throwIfNoEntry: false })?.isDirectory()) {
    console.error(`check-sim-purity: folder not found: ${simDir}`);
    process.exit(1);
  }
  const files = listTypeScriptFiles(simDir);
  if (files.length === 0) {
    console.error(`check-sim-purity: no .ts files found in ${relative(projectRoot, simDir)}`);
    process.exit(1);
  }
  /** @type {ImportRule} */
  const importRule = { folder: simDir, extraFile: allowSimIndex ? resolve(simDir, '..', 'sim', 'index.ts') : null };
  const violations = files.flatMap((file) => checkFile(importRule, file).sort((a, b) => a.line - b.line));
  for (const v of violations) {
    console.error(`${relative(projectRoot, v.file)}:${v.line}: ${v.reason}`);
  }
  if (violations.length > 0) {
    const fileCount = new Set(violations.map((v) => v.file)).size;
    console.error(`check-sim-purity: FAILED, ${violations.length} violations in ${fileCount} of ${files.length} files`);
    process.exit(1);
  }
  console.log(`check-sim-purity: OK, ${files.length} files in ${relative(projectRoot, simDir)}, no violations`);
}

main();
