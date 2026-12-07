// State shared by the parts of the reader while it reads one document: the document, where buffer
// bytes come from, the warnings, and the running totals that the limits apply to.

import { GLTF_LIMITS } from './limits.ts';
import { fail, has, objectList, optionalUint, requiredIndex, requiredString, requiredUint, type JsonObject } from './json.ts';
import { decodeDataUri, isDataUri, relativeFileName } from './uri.ts';

export type BufferSource =
  | { kind: 'glb'; bin: Uint8Array | null }
  | { kind: 'gltf'; resolve: (uri: string) => Uint8Array };

export type ReadContext = {
  readonly doc: JsonObject;
  readonly source: BufferSource;
  /** Insertion-ordered and without repeats: one entry per kind of dropped feature. */
  readonly warnings: Set<string>;
  readonly totals: { vertices: number; triangles: number; keys: number; imageBytes: number; loadedBytes: number };
  readonly buffers: Map<number, Uint8Array>;
  /** Checked top-level lists, kept so that each is checked once. */
  readonly lists: Map<string, JsonObject[]>;
};

export function createContext(doc: JsonObject, source: BufferSource): ReadContext {
  return {
    doc,
    source,
    warnings: new Set(),
    totals: { vertices: 0, triangles: 0, keys: 0, imageBytes: 0, loadedBytes: 0 },
    buffers: new Map(),
    lists: new Map(),
  };
}

export function warn(ctx: ReadContext, message: string): void {
  ctx.warnings.add(message);
}

/** The entries of a top-level list of the document, such as "accessors". */
export function list(ctx: ReadContext, key: string): JsonObject[] {
  let entries = ctx.lists.get(key);
  if (entries === undefined) {
    entries = objectList(ctx.doc, key, '');
    ctx.lists.set(key, entries);
  }
  return entries;
}

type LimitedTotal = 'vertices' | 'triangles' | 'keys' | 'imageBytes';

const TOTAL_NAMES: Readonly<Record<LimitedTotal, string>> = {
  vertices: 'vertices',
  triangles: 'triangles',
  keys: 'keys',
  imageBytes: 'image bytes',
};

/** Adds to a running total and throws when it passes its limit. Call before allocating. */
export function addToTotal(ctx: ReadContext, total: LimitedTotal, amount: number, limit: number, where: string): void {
  ctx.totals[total] += amount;
  if (ctx.totals[total] > limit) {
    fail(where, `brings the ${TOTAL_NAMES[total]} to ${ctx.totals[total]}, more than the limit of ${limit}`);
  }
}

function addLoadedBytes(ctx: ReadContext, bytes: number, where: string): void {
  ctx.totals.loadedBytes += bytes;
  if (ctx.totals.loadedBytes > GLTF_LIMITS.maxFileBytes) {
    fail(where, `brings the loaded data to ${ctx.totals.loadedBytes} bytes, more than the limit of ${GLTF_LIMITS.maxFileBytes}`);
  }
}

export type LoadedUri = { bytes: Uint8Array; mediaType: string };

/** The bytes a URI points at: a data: URI, or a file beside a .gltf document. `mediaType` is '' when unknown. */
export function loadUri(ctx: ReadContext, uri: string, where: string, maxBytes: number): LoadedUri {
  if (isDataUri(uri)) {
    const data = decodeDataUri(uri, where, maxBytes);
    addLoadedBytes(ctx, data.bytes.length, where);
    return data;
  }
  const name = relativeFileName(uri, where);
  if (ctx.source.kind === 'glb') fail(where, `names the external file ${JSON.stringify(name)}; a .glb must be self-contained`);
  const bytes = ctx.source.resolve(name);
  if (!(bytes instanceof Uint8Array)) fail(where, `names ${JSON.stringify(name)}, for which resolve did not return a Uint8Array`);
  if (bytes.length > maxBytes) fail(where, `names a file of ${bytes.length} bytes, more than the limit of ${maxBytes}`);
  addLoadedBytes(ctx, bytes.length, where);
  return { bytes, mediaType: '' };
}

function loadBuffer(ctx: ReadContext, index: number): Uint8Array {
  const where = `buffers[${index}]`;
  const buffer = list(ctx, 'buffers')[index];
  const byteLength = requiredUint(buffer, 'byteLength', where);
  let data: Uint8Array;
  if (has(buffer, 'uri')) {
    data = loadUri(ctx, requiredString(buffer, 'uri', where), `${where}.uri`, GLTF_LIMITS.maxFileBytes).bytes;
  } else if (ctx.source.kind === 'glb' && index === 0 && ctx.source.bin !== null) {
    data = ctx.source.bin;
  } else {
    fail(where, 'has no uri and is not the binary chunk of a .glb');
  }
  if (data.length < byteLength) fail(where, `says ${byteLength} bytes, its data has ${data.length}`);
  return data.subarray(0, byteLength);
}

/** The bytes of buffer `index`, loaded on first use. */
export function bufferBytes(ctx: ReadContext, index: number): Uint8Array {
  let bytes = ctx.buffers.get(index);
  if (bytes === undefined) {
    bytes = loadBuffer(ctx, index);
    ctx.buffers.set(index, bytes);
  }
  return bytes;
}

/** The JSON of buffer view `index`, checked except for its place in the buffer. */
export function bufferViewInfo(ctx: ReadContext, index: number): { byteLength: number; byteStride: number } {
  const where = `bufferViews[${index}]`;
  const view = list(ctx, 'bufferViews')[index];
  const byteLength = requiredUint(view, 'byteLength', where);
  const byteStride = optionalUint(view, 'byteStride', where, 0);
  if (byteStride !== 0 && (byteStride < 4 || byteStride > 252 || byteStride % 4 !== 0)) {
    fail(`${where}.byteStride`, `must be a multiple of 4 from 4 to 252, got ${byteStride}`);
  }
  return { byteLength, byteStride };
}

/** The bytes of buffer view `index`, after checking that it lies inside its buffer. */
export function bufferViewBytes(ctx: ReadContext, index: number): Uint8Array {
  const where = `bufferViews[${index}]`;
  const view = list(ctx, 'bufferViews')[index];
  const { byteLength } = bufferViewInfo(ctx, index);
  const bufferIndex = requiredIndex(view, 'buffer', where, list(ctx, 'buffers').length, 'buffers');
  const byteOffset = optionalUint(view, 'byteOffset', where, 0);
  const buffer = bufferBytes(ctx, bufferIndex);
  if (byteOffset > buffer.length || byteLength > buffer.length - byteOffset) {
    fail(where, `(bytes ${byteOffset} to ${byteOffset + byteLength}) leaves buffer ${bufferIndex} (${buffer.length} bytes)`);
  }
  return buffer.subarray(byteOffset, byteOffset + byteLength);
}
