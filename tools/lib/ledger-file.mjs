// Reads and updates the licence ledger file (public/assets/ledger.json, docs/spike/asset-spec.md, section 5) for the
// tools that write model files: tools/make-demo-models.mjs and tools/convert-models.mjs. Both validate with the
// page's own rules (src/render/assets/manifest.ts) and write the same layout: two-space JSON and a final newline.

import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { parseLedger } from '../../src/render/assets/manifest.ts';

function readJson(path) {
  try {
    return JSON.parse(readFileSync(path, 'utf8'));
  } catch (error) {
    throw new Error(`${path}: ${error instanceof Error ? error.message : String(error)}`);
  }
}

/** The validated ledger at `path`, or an empty ledger when the file does not exist yet. */
export function readLedgerFile(path) {
  return existsSync(path) ? parseLedger(readJson(path)) : { assets: [] };
}

/**
 * Replaces the entries with the same ids in place (or appends them at the end), validates the result and writes it.
 * Every other entry keeps its place.
 */
export function updateLedgerFile(path, entries) {
  const ledger = readLedgerFile(path);
  for (const entry of entries) {
    const index = ledger.assets.findIndex((asset) => asset.id === entry.id);
    if (index < 0) ledger.assets.push(entry);
    else ledger.assets[index] = entry;
  }
  const checked = parseLedger(ledger);
  writeFileSync(path, `${JSON.stringify(checked, null, 2)}\n`);
}
