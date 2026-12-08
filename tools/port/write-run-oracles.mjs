// Writes the files that the parts of Rts.Run are tested against (docs/unity/unity-layer.md, section 7.7).
//
//   node tools/port/write-run-oracles.mjs           writes dotnet/oracle/run/<name>.txt for every part file
//   node tools/port/write-run-oracles.mjs --check   fails when a file on disk differs from what the code gives now
//   node tools/port/write-run-oracles.mjs --only <name> [--check]   the same for one part file only
//
// A part file is tools/port/run-oracles/<name>.mjs. It exports:
//   name      the key of the part ("camera"), the same as the file name; the oracle file is dotnet/oracle/run/<name>.txt
//   write()   returns the text of the oracle file (a string, or a promise of one)
// The C# test of the part is the class Run<Key>Test in dotnet/Rts.Port.Tests; it reads the file with RunTestTools.
// The text format and its helpers are in tools/port/run-oracles/lib/format.mjs.
//
// The part files run in sorted order. The files read the TypeScript sources directly, so no build is needed.
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { basename, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const root = fileURLToPath(new URL('../..', import.meta.url));
const check = process.argv.includes('--check');
const partFolder = join(root, 'tools', 'port', 'run-oracles');
const oracleFolder = join(root, 'dotnet', 'oracle', 'run');
const KEY = /^[a-z][a-z0-9-]*$/;
const onlyIndex = process.argv.indexOf('--only');
const only = onlyIndex >= 0 ? process.argv[onlyIndex + 1] : null;
if (onlyIndex >= 0 && (only === undefined || !KEY.test(only))) throw new Error('--only needs the key of a part, such as "camera"');

function sha12(text) {
  return createHash('sha256').update(text).digest('hex').slice(0, 12);
}

/** The text must be readable by OracleText.Read of the C# test: sections, line feeds only, a line feed at the end. */
function checkText(name, text) {
  if (typeof text !== 'string') throw new Error(`run-oracles/${name}.mjs: write() must return a string`);
  if (!text.startsWith('## ')) throw new Error(`run-oracles/${name}.mjs: the text must start with a section line "## <name>"`);
  if (!text.endsWith('\n')) throw new Error(`run-oracles/${name}.mjs: the text must end with a line feed`);
  if (text.includes('\r')) throw new Error(`run-oracles/${name}.mjs: the text may not hold a carriage return`);
}

const partFiles = existsSync(partFolder)
  ? readdirSync(partFolder, { withFileTypes: true })
      .filter((entry) => entry.isFile() && entry.name.endsWith('.mjs'))
      .map((entry) => entry.name)
      .filter((name) => only === null || name === `${only}.mjs`)
      .sort()
  : [];
if (only !== null && partFiles.length === 0) throw new Error(`no part file tools/port/run-oracles/${only}.mjs`);

if (partFiles.length === 0) {
  console.log('no part file in tools/port/run-oracles/: nothing to write or check');
}

let failed = false;
const names = new Set();
for (const file of partFiles) {
  const part = await import(pathToFileURL(join(partFolder, file)).href);
  const name = part.name;
  if (typeof name !== 'string' || !KEY.test(name)) throw new Error(`run-oracles/${file}: "name" must be a key such as "camera"`);
  if (name !== basename(file, '.mjs')) throw new Error(`run-oracles/${file}: "name" is "${name}"; it must be the file name`);
  if (typeof part.write !== 'function') throw new Error(`run-oracles/${file}: it must export a function write()`);
  names.add(name);
  const text = await part.write();
  checkText(name, text);
  const relative = `dotnet/oracle/run/${name}.txt`;
  const path = join(root, relative);
  if (check) {
    const same = existsSync(path) && readFileSync(path, 'utf8') === text;
    console.log(`${same ? 'same   ' : 'DIFFERS'} ${relative}`);
    if (!same) failed = true;
  } else {
    mkdirSync(oracleFolder, { recursive: true });
    writeFileSync(path, text);
    console.log(`wrote ${relative}: ${text.length} bytes, ${text.split('\n').length - 1} lines, sha256 ${sha12(text)}`);
  }
}

// An oracle file without a part file is left from a removed or renamed part. The tool never deletes it.
const oracleFiles = existsSync(oracleFolder) ? readdirSync(oracleFolder).filter((file) => file.endsWith('.txt')).sort() : [];
for (const file of oracleFiles) {
  // With --only the other oracle files are not looked at.
  if (only !== null || names.has(basename(file, '.txt'))) continue;
  console.log(`STALE   dotnet/oracle/run/${file}: no part file tools/port/run-oracles/${basename(file, '.txt')}.mjs writes it`);
  if (check) failed = true;
}

process.exit(failed ? 1 : 0);
