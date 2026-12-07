// The GLB container: a 12-byte header, a JSON chunk, and at most one binary chunk.

const MAGIC = 0x46546c67; // "glTF"
const CHUNK_JSON = 0x4e4f534a; // "JSON"
const CHUNK_BIN = 0x004e4942; // "BIN\0"
const HEADER_BYTES = 12;
const CHUNK_HEADER_BYTES = 8;

export type GlbContents = {
  /** The parsed JSON chunk (not yet checked). */
  json: unknown;
  /** The binary chunk, or null when the file has none. */
  bin: Uint8Array | null;
  /** Chunk types the reader skipped (the specification says to ignore unknown chunks). */
  skippedChunkTypes: number[];
};

function glbError(problem: string): never {
  throw new Error(`GLB: ${problem}`);
}

function decodeJsonChunk(chunk: Uint8Array): unknown {
  let text: string;
  try {
    text = new TextDecoder('utf-8', { fatal: true }).decode(chunk);
  } catch {
    glbError('the JSON chunk is not valid UTF-8');
  }
  try {
    return JSON.parse(text);
  } catch (error) {
    glbError(`the JSON chunk is not valid JSON (${(error as Error).message})`);
  }
}

export function readGlbContainer(bytes: Uint8Array, maxFileBytes: number): GlbContents {
  if (!(bytes instanceof Uint8Array)) glbError('input must be a Uint8Array');
  if (bytes.length > maxFileBytes) glbError(`file has ${bytes.length} bytes, more than the limit of ${maxFileBytes}`);
  if (bytes.length < HEADER_BYTES) glbError(`file has ${bytes.length} bytes, less than the 12-byte header`);
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  if (view.getUint32(0, true) !== MAGIC) glbError('file does not start with "glTF"');
  const version = view.getUint32(4, true);
  if (version !== 2) glbError(`version ${version} is not supported (only version 2)`);
  const length = view.getUint32(8, true);
  if (length !== bytes.length) glbError(`header says ${length} bytes, file has ${bytes.length} (truncated or padded)`);

  let json: unknown = undefined;
  let bin: Uint8Array | null = null;
  const skippedChunkTypes: number[] = [];
  let offset = HEADER_BYTES;
  for (let chunkIndex = 0; offset < length; chunkIndex++) {
    if (offset + CHUNK_HEADER_BYTES > length) glbError(`chunk ${chunkIndex} header at byte ${offset} is past the end`);
    const chunkLength = view.getUint32(offset, true);
    const chunkType = view.getUint32(offset + 4, true);
    const start = offset + CHUNK_HEADER_BYTES;
    if (chunkLength > length - start) {
      glbError(`chunk ${chunkIndex} says ${chunkLength} bytes, only ${length - start} are left`);
    }
    if (chunkLength % 4 !== 0) glbError(`chunk ${chunkIndex} length ${chunkLength} is not a multiple of 4`);
    const data = bytes.subarray(start, start + chunkLength);
    if (chunkIndex === 0) {
      if (chunkType !== CHUNK_JSON) glbError('the first chunk is not the JSON chunk');
      json = decodeJsonChunk(data);
    } else if (chunkType === CHUNK_JSON) {
      glbError('file has a second JSON chunk');
    } else if (chunkType === CHUNK_BIN) {
      if (bin !== null) glbError('file has a second binary chunk');
      bin = data;
    } else {
      skippedChunkTypes.push(chunkType);
    }
    offset = start + chunkLength;
  }
  if (json === undefined) glbError('file has no JSON chunk');
  return { json, bin, skippedChunkTypes };
}
