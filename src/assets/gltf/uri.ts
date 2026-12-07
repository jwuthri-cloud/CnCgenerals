// URIs in a glTF document: base64 data: URIs, and relative file names that must stay inside the
// model's folder.

import { fail } from './json.ts';

const DATA_PREFIX = /^data:/i;
const SCHEME = /^[A-Za-z][A-Za-z0-9+.-]*:/;
// Control characters, and characters that would make a file name mean something else in a URL.
const FORBIDDEN_IN_FILE_NAME = /[\u0000-\u001f\u007f%?#]/;

export function isDataUri(uri: string): boolean {
  return DATA_PREFIX.test(uri);
}

export type DataUri = { mediaType: string; bytes: Uint8Array };

/** Decodes a base64 data: URI. Throws when its decoded size would pass `maxBytes`. */
export function decodeDataUri(uri: string, where: string, maxBytes: number): DataUri {
  const comma = uri.indexOf(',');
  if (comma < 0) fail(where, 'is a data: URI without a comma');
  const header = uri.slice('data:'.length, comma).split(';');
  if (header.length < 2 || header[header.length - 1].toLowerCase() !== 'base64') {
    fail(where, 'is a data: URI that is not base64');
  }
  const payload = uri.slice(comma + 1);
  if (Math.floor((payload.length * 3) / 4) > maxBytes) {
    fail(where, `is a data: URI larger than the limit of ${maxBytes} bytes`);
  }
  let binary: string;
  try {
    binary = atob(payload);
  } catch {
    fail(where, 'is a data: URI with invalid base64');
  }
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
  return { mediaType: header[0].toLowerCase(), bytes };
}

/**
 * Checks a URI that names a file beside the model and returns the file name, percent-decoded.
 * Rejects absolute paths, any scheme, "..", backslashes, leading or trailing white space, and names that would
 * be decoded again.
 */
export function relativeFileName(uri: string, where: string): string {
  let name: string;
  try {
    name = decodeURIComponent(uri);
  } catch {
    fail(where, `has invalid percent-encoding: ${JSON.stringify(uri)}`);
  }
  if (name === '') fail(where, 'is empty');
  if (SCHEME.test(name)) fail(where, `has a scheme other than data: ${JSON.stringify(uri)}`);
  if (name.startsWith('/')) fail(where, `is an absolute path: ${JSON.stringify(uri)}`);
  if (name.includes('..')) fail(where, `contains "..": ${JSON.stringify(uri)}`);
  if (name.includes('\\')) fail(where, `contains a backslash: ${JSON.stringify(uri)}`);
  if (FORBIDDEN_IN_FILE_NAME.test(name)) fail(where, `contains a character not allowed in a file name: ${JSON.stringify(uri)}`);
  // A URL parser drops leading and trailing spaces, so " //host/a.png" would become an absolute URL.
  if (/^\s|\s$/.test(name)) fail(where, `starts or ends with white space: ${JSON.stringify(uri)}`);
  return name;
}
