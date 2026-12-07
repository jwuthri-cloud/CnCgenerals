// Build without packages: strip TypeScript types from src/**/*.ts into dist/src/**/*.js,
// rewrite relative ".ts" import specifiers to ".js", copy public/** to dist/ and maps/** to dist/maps/
// (byte for byte, for the match page).
// Also writes dist/build-info.json with a hash of the built sources, so that every saved test
// result names the code it ran.
// Usage: node tools/build.mjs

import { createHash } from 'node:crypto';
import { stripTypeScriptTypes } from 'node:module';
import { copyFileSync, cpSync, existsSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';
import { findModuleSpecifiers, tokenize } from './lib/js-lexer.mjs';

const projectRoot = join(dirname(fileURLToPath(import.meta.url)), '..');
const srcDir = join(projectRoot, 'src');
const publicDir = join(projectRoot, 'public');
const mapsDir = join(projectRoot, 'maps');
const distDir = join(projectRoot, 'dist');

/** @param {string} dir @returns {string[]} absolute paths of all files below dir, sorted; dot files (.DS_Store) are skipped */
function listFiles(dir) {
  const files = [];
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    if (entry.name.startsWith('.')) continue;
    const path = join(dir, entry.name);
    if (entry.isDirectory()) files.push(...listFiles(path));
    else if (entry.isFile()) files.push(path);
  }
  return files.sort();
}

/** @param {string} dir @returns {string[]} absolute paths of .ts files (not .d.ts), sorted */
function listTypeScriptFiles(dir) {
  return listFiles(dir).filter((path) => path.endsWith('.ts') && !path.endsWith('.d.ts'));
}

/**
 * SHA-256 over the path and content of every file the build reads (src/**, public/**, maps/**), in sorted order.
 * @param {string[]} paths absolute paths
 */
function hashSources(paths) {
  const hash = createHash('sha256');
  for (const path of paths) {
    hash.update(relative(projectRoot, path));
    hash.update('\0');
    hash.update(readFileSync(path));
    hash.update('\0');
  }
  return hash.digest('hex');
}

/** Replaces "./x.ts" with "./x.js" in import and export specifiers. @param {string} code */
function rewriteRelativeSpecifiers(code) {
  const specifiers = findModuleSpecifiers(tokenize(code));
  let result = code;
  // Replace from the end so earlier offsets stay valid.
  for (const { token } of specifiers.reverse()) {
    const specifier = token.value;
    if (!specifier.startsWith('./') && !specifier.startsWith('../')) continue;
    if (!specifier.endsWith('.ts')) {
      throw new Error(`line ${token.line}: relative import "${specifier}" must end in .ts`);
    }
    const quote = code[token.start];
    const rewritten = `${quote}${specifier.slice(0, -'.ts'.length)}.js${quote}`;
    result = result.slice(0, token.start) + rewritten + result.slice(token.end);
  }
  return result;
}

/** @param {string} sourcePath */
function buildFile(sourcePath) {
  const stripped = stripTypeScriptTypes(readFileSync(sourcePath, 'utf8'), { mode: 'strip' });
  const outPath = join(distDir, relative(projectRoot, sourcePath)).replace(/\.ts$/, '.js');
  mkdirSync(dirname(outPath), { recursive: true });
  writeFileSync(outPath, rewriteRelativeSpecifiers(stripped));
}

function main() {
  for (const dir of [srcDir, publicDir, mapsDir]) {
    if (!existsSync(dir)) throw new Error(`folder not found: ${dir}`);
  }
  // dist/ holds only build output; start clean so deleted sources do not linger.
  rmSync(distDir, { recursive: true, force: true });

  const sources = listTypeScriptFiles(srcDir);
  for (const sourcePath of sources) {
    try {
      buildFile(sourcePath);
    } catch (error) {
      throw new Error(`${relative(projectRoot, sourcePath)}: ${error instanceof Error ? error.message : String(error)}`);
    }
  }

  cpSync(publicDir, distDir, { recursive: true });
  // The same files that join the hash: dot files (.DS_Store) stay behind.
  const mapFiles = listFiles(mapsDir);
  for (const mapFile of mapFiles) {
    const outPath = join(distDir, relative(projectRoot, mapFile));
    mkdirSync(dirname(outPath), { recursive: true });
    copyFileSync(mapFile, outPath);
  }

  const sourceHash = hashSources([...listFiles(srcDir), ...listFiles(publicDir), ...mapFiles]);
  writeFileSync(join(distDir, 'build-info.json'), `${JSON.stringify({ sourceHash }, null, 2)}\n`);
  console.log(
    `build: ${sources.length} TypeScript files -> dist/src, public/ copied to dist/, ${mapFiles.length} map files copied to dist/maps/, source hash ${sourceHash.slice(0, 12)}`,
  );
}

try {
  main();
} catch (error) {
  console.error(`build failed: ${error instanceof Error ? error.message : String(error)}`);
  process.exit(1);
}
