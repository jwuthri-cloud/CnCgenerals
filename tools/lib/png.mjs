// Minimal PNG codec for the map pipeline (docs/spike/match-spec.md, section 6).
// Supports 8-bit grayscale, RGB and RGBA without interlace. Encoding uses filter 0;
// decoding handles all five filter types, checks the signature and every CRC, and
// throws on any feature it does not support.

import { deflateSync, inflateSync } from 'node:zlib';

const SIGNATURE = Uint8Array.of(137, 80, 78, 71, 13, 10, 26, 10);
const MAX_DIMENSION = 16384;
const IHDR_LENGTH = 13;

/** PNG colour type per channel count, and back. */
const COLOR_TYPE_BY_CHANNELS = new Map([
  [1, 0], // grayscale
  [3, 2], // RGB
  [4, 6], // RGBA
]);
const CHANNELS_BY_COLOR_TYPE = new Map([...COLOR_TYPE_BY_CHANNELS].map(([channels, type]) => [type, channels]));
const UNSUPPORTED_COLOR_TYPES = new Map([
  [3, 'palette images are not supported'],
  [4, 'grayscale with alpha is not supported'],
]);

const CRC_TABLE = buildCrcTable();

function buildCrcTable() {
  const table = new Uint32Array(256);
  for (let n = 0; n < 256; n++) {
    let c = n;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    table[n] = c >>> 0;
  }
  return table;
}

/** CRC-32 over `bytes`, as PNG computes it for a chunk's type and data. */
export function crc32(bytes) {
  let c = 0xffffffff;
  for (let i = 0; i < bytes.length; i++) c = CRC_TABLE[(c ^ bytes[i]) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

function checkDimension(value, name) {
  if (!Number.isInteger(value) || value < 1 || value > MAX_DIMENSION) {
    throw new Error(`png: ${name} must be an integer in [1, ${MAX_DIMENSION}], got ${value}`);
  }
}

function makeChunk(type, data) {
  const chunk = new Uint8Array(12 + data.length);
  const view = new DataView(chunk.buffer);
  view.setUint32(0, data.length);
  for (let i = 0; i < 4; i++) chunk[4 + i] = type.charCodeAt(i);
  chunk.set(data, 8);
  view.setUint32(8 + data.length, crc32(chunk.subarray(4, 8 + data.length)));
  return chunk;
}

function concatBytes(parts) {
  const total = parts.reduce((sum, part) => sum + part.length, 0);
  const out = new Uint8Array(total);
  let offset = 0;
  for (const part of parts) {
    out.set(part, offset);
    offset += part.length;
  }
  return out;
}

/**
 * Encodes an 8-bit image. `data` is row-major, `channels` bytes per pixel (1, 3 or 4).
 * @param {{ width: number, height: number, channels: number, data: Uint8Array }} image
 * @returns {Uint8Array}
 */
export function encodePng({ width, height, channels, data }) {
  checkDimension(width, 'width');
  checkDimension(height, 'height');
  const colorType = COLOR_TYPE_BY_CHANNELS.get(channels);
  if (colorType === undefined) throw new Error(`png: channels must be 1, 3 or 4, got ${channels}`);
  if (!(data instanceof Uint8Array)) throw new Error('png: data must be a Uint8Array');
  const stride = width * channels;
  if (data.length !== stride * height) {
    throw new Error(`png: data has ${data.length} bytes, expected ${stride * height}`);
  }

  const header = new Uint8Array(IHDR_LENGTH);
  const headerView = new DataView(header.buffer);
  headerView.setUint32(0, width);
  headerView.setUint32(4, height);
  header[8] = 8; // bit depth
  header[9] = colorType;
  // compression, filter method and interlace stay 0

  const raw = new Uint8Array((stride + 1) * height);
  for (let y = 0; y < height; y++) {
    // The filter byte of each row stays 0 (no filter).
    raw.set(data.subarray(y * stride, (y + 1) * stride), y * (stride + 1) + 1);
  }

  return concatBytes([
    SIGNATURE,
    makeChunk('IHDR', header),
    makeChunk('IDAT', deflateSync(raw, { level: 9 })),
    makeChunk('IEND', new Uint8Array(0)),
  ]);
}

function readChunks(bytes) {
  if (bytes.length < SIGNATURE.length || SIGNATURE.some((value, i) => bytes[i] !== value)) {
    throw new Error('png: bad signature');
  }
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  // readChunks stops at IEND; data without IEND ends in a truncation error.
  const chunks = [];
  let offset = SIGNATURE.length;
  while (true) {
    if (offset + 8 > bytes.length) throw new Error('png: truncated data (chunk header)');
    const length = view.getUint32(offset);
    const type = String.fromCharCode(...bytes.subarray(offset + 4, offset + 8));
    const end = offset + 12 + length;
    if (end > bytes.length) throw new Error(`png: truncated data (chunk ${type})`);
    const expectedCrc = view.getUint32(end - 4);
    if (crc32(bytes.subarray(offset + 4, end - 4)) !== expectedCrc) throw new Error(`png: bad CRC in chunk ${type}`);
    chunks.push({ type, data: bytes.subarray(offset + 8, end - 4) });
    offset = end;
    if (type === 'IEND') break;
  }
  if (offset !== bytes.length) throw new Error('png: data after IEND');
  return chunks;
}

function parseHeader(chunk) {
  if (chunk === undefined || chunk.type !== 'IHDR') throw new Error('png: first chunk is not IHDR');
  if (chunk.data.length !== IHDR_LENGTH) throw new Error(`png: IHDR has ${chunk.data.length} bytes, expected 13`);
  const view = new DataView(chunk.data.buffer, chunk.data.byteOffset, IHDR_LENGTH);
  const width = view.getUint32(0);
  const height = view.getUint32(4);
  const [bitDepth, colorType, compression, filterMethod, interlace] = chunk.data.subarray(8);
  checkDimension(width, 'width');
  checkDimension(height, 'height');
  if (bitDepth !== 8) throw new Error(`png: bit depth ${bitDepth} is not supported (only 8)`);
  const unsupported = UNSUPPORTED_COLOR_TYPES.get(colorType);
  if (unsupported !== undefined) throw new Error(`png: ${unsupported}`);
  const channels = CHANNELS_BY_COLOR_TYPE.get(colorType);
  if (channels === undefined) throw new Error(`png: unknown colour type ${colorType}`);
  if (compression !== 0) throw new Error(`png: unknown compression method ${compression}`);
  if (filterMethod !== 0) throw new Error(`png: unknown filter method ${filterMethod}`);
  if (interlace !== 0) throw new Error('png: interlaced images are not supported');
  return { width, height, channels };
}

function paeth(left, up, upLeft) {
  const p = left + up - upLeft;
  const pa = Math.abs(p - left);
  const pb = Math.abs(p - up);
  const pc = Math.abs(p - upLeft);
  if (pa <= pb && pa <= pc) return left;
  return pb <= pc ? up : upLeft;
}

/** Reverses the per-row filters; returns the pixels without the filter bytes. */
function unfilter(raw, width, height, channels) {
  const stride = width * channels;
  const out = new Uint8Array(stride * height);
  for (let y = 0; y < height; y++) {
    const filter = raw[y * (stride + 1)];
    const src = y * (stride + 1) + 1;
    const row = y * stride;
    const prev = row - stride;
    for (let i = 0; i < stride; i++) {
      const left = i >= channels ? out[row + i - channels] : 0;
      const up = y > 0 ? out[prev + i] : 0;
      const upLeft = y > 0 && i >= channels ? out[prev + i - channels] : 0;
      let predictor;
      switch (filter) {
        case 0: predictor = 0; break;
        case 1: predictor = left; break;
        case 2: predictor = up; break;
        case 3: predictor = (left + up) >> 1; break;
        case 4: predictor = paeth(left, up, upLeft); break;
        default: throw new Error(`png: unknown filter type ${filter} in row ${y}`);
      }
      out[row + i] = (raw[src + i] + predictor) & 0xff;
    }
  }
  return out;
}

/**
 * Decodes a PNG file.
 * @param {Uint8Array} bytes
 * @returns {{ width: number, height: number, channels: number, data: Uint8Array }}
 */
export function decodePng(bytes) {
  if (!(bytes instanceof Uint8Array)) throw new Error('png: input must be a Uint8Array');
  const chunks = readChunks(bytes);
  const { width, height, channels } = parseHeader(chunks[0]);

  const idat = [];
  for (const chunk of chunks.slice(1)) {
    if (chunk.type === 'IHDR') throw new Error('png: more than one IHDR chunk');
    if (chunk.type === 'IDAT') idat.push(chunk.data);
    // An uppercase first letter marks a critical chunk that a decoder must understand.
    else if (chunk.type !== 'IEND' && chunk.type.charCodeAt(0) < 97) {
      throw new Error(`png: chunk ${chunk.type} is not supported`);
    }
  }
  if (idat.length === 0) throw new Error('png: missing IDAT chunk');

  let raw;
  try {
    raw = inflateSync(concatBytes(idat));
  } catch (error) {
    throw new Error(`png: image data does not inflate (${error.message})`);
  }
  const expected = (width * channels + 1) * height;
  if (raw.length !== expected) {
    throw new Error(`png: image data has ${raw.length} bytes after inflate, expected ${expected}`);
  }
  return { width, height, channels, data: unfilter(raw, width, height, channels) };
}
