// Small DOM and reporting helpers shared by the browser test pages.

export type Status = 'RUNNING' | 'DONE' | 'ERROR';

function requireElement(id: string): HTMLElement {
  const element = document.getElementById(id);
  if (element === null) throw new Error(`page has no element with id "${id}"`);
  return element;
}

export function setText(id: string, text: string): void {
  requireElement(id).textContent = text;
}

/** The "status" element is read by people and by automation: it holds RUNNING, DONE or "ERROR: <message>". */
export function setStatus(status: Status, message?: string): void {
  setText('status', message === undefined ? status : `${status}: ${message}`);
}

export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

export function formatHash(hash: number): string {
  return `0x${(hash >>> 0).toString(16).padStart(8, '0')}`;
}

/**
 * Yields to the event loop so the browser can paint (for example the RUNNING status).
 * A timer, not requestAnimationFrame: animation frames stop in a background tab.
 */
export function yieldToBrowser(): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, 0));
}

/**
 * Hash of the sources this page was built from (dist/build-info.json, written by tools/build.mjs).
 * Read when the page loads, so it names the code that runs, not a later build.
 */
const sourceHash: Promise<string> = readSourceHash();

async function readSourceHash(): Promise<string> {
  const response = await fetch('/build-info.json');
  if (!response.ok) throw new Error(`build info not found (${response.status}); run "node tools/build.mjs"`);
  const info: unknown = await response.json();
  if (typeof info !== 'object' || info === null || !('sourceHash' in info) || typeof info.sourceHash !== 'string') {
    throw new Error('build info has no sourceHash');
  }
  return info.sourceHash;
}

/** POSTs a JSON report, stamped with the build's source hash, to the dev server and returns the saved file name. */
export async function postReport(name: string, payload: Readonly<Record<string, unknown>>): Promise<string> {
  const response = await fetch(`/report?name=${encodeURIComponent(name)}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ sourceHash: await sourceHash, ...payload }),
  });
  const body: unknown = await response.json();
  if (!response.ok) {
    const detail = typeof body === 'object' && body !== null && 'error' in body ? String(body.error) : response.statusText;
    throw new Error(`report upload failed (${response.status}): ${detail}`);
  }
  if (typeof body !== 'object' || body === null || !('file' in body) || typeof body.file !== 'string') {
    throw new Error('report upload: server answer has no file name');
  }
  return body.file;
}
