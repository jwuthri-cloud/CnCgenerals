import { test } from 'node:test';
import assert from 'node:assert/strict';
import { deflateSync } from 'node:zlib';

type PngImage = { width: number; height: number; channels: number; data: Uint8Array };
type PngModule = {
  encodePng(image: PngImage): Uint8Array;
  decodePng(bytes: Uint8Array): PngImage;
  crc32(bytes: Uint8Array): number;
};

// The codec is plain JavaScript under tools/; load it by URL so that the type-check skips it.
const PNG_MODULE_URL = new URL('../tools/lib/png.mjs', import.meta.url).href;
const { encodePng, decodePng, crc32 } = (await import(PNG_MODULE_URL)) as PngModule;

const SIGNATURE = [137, 80, 78, 71, 13, 10, 26, 10];
const COLOR_TYPES: Record<number, number> = { 1: 0, 3: 2, 4: 6 };

function sampleImage(width: number, height: number, channels: number): PngImage {
  const data = new Uint8Array(width * height * channels);
  for (let i = 0; i < data.length; i++) data[i] = (i * 37 + (i >> 3) * 11) & 0xff;
  return { width, height, channels, data };
}

function chunk(type: string, data: Uint8Array): Uint8Array {
  const out = new Uint8Array(12 + data.length);
  const view = new DataView(out.buffer);
  view.setUint32(0, data.length);
  for (let i = 0; i < 4; i++) out[4 + i] = type.charCodeAt(i);
  out.set(data, 8);
  view.setUint32(8 + data.length, crc32(out.subarray(4, 8 + data.length)));
  return out;
}

function concat(parts: readonly Uint8Array[]): Uint8Array {
  const out = new Uint8Array(parts.reduce((sum, part) => sum + part.length, 0));
  let offset = 0;
  for (const part of parts) {
    out.set(part, offset);
    offset += part.length;
  }
  return out;
}

type Header = { width: number; height: number; bitDepth: number; colorType: number; interlace: number };

/** A PNG file from a header and the raw (already filtered) scanlines. */
function buildPng(header: Header, scanlines: Uint8Array): Uint8Array {
  const ihdr = new Uint8Array(13);
  const view = new DataView(ihdr.buffer);
  view.setUint32(0, header.width);
  view.setUint32(4, header.height);
  ihdr[8] = header.bitDepth;
  ihdr[9] = header.colorType;
  ihdr[12] = header.interlace;
  return concat([
    Uint8Array.from(SIGNATURE),
    chunk('IHDR', ihdr),
    chunk('IDAT', deflateSync(scanlines)),
    chunk('IEND', new Uint8Array(0)),
  ]);
}

function paeth(left: number, up: number, upLeft: number): number {
  const p = left + up - upLeft;
  const pa = Math.abs(p - left);
  const pb = Math.abs(p - up);
  const pc = Math.abs(p - upLeft);
  if (pa <= pb && pa <= pc) return left;
  return pb <= pc ? up : upLeft;
}

/** Filters each row of `image` with the filter type given for that row (an independent encoder). */
function filterRows(image: PngImage, filters: readonly number[]): Uint8Array {
  const stride = image.width * image.channels;
  const out = new Uint8Array((stride + 1) * image.height);
  const at = (row: number, i: number): number => (row < 0 || i < 0 ? 0 : image.data[row * stride + i]);
  for (let y = 0; y < image.height; y++) {
    out[y * (stride + 1)] = filters[y];
    for (let i = 0; i < stride; i++) {
      const left = at(y, i - image.channels);
      const up = at(y - 1, i);
      const upLeft = at(y - 1, i - image.channels);
      const predictor = [0, left, up, (left + up) >> 1, paeth(left, up, upLeft)][filters[y]];
      out[y * (stride + 1) + 1 + i] = (image.data[y * stride + i] - predictor) & 0xff;
    }
  }
  return out;
}

for (const channels of [1, 3, 4]) {
  test(`a ${channels}-channel image survives an encode and decode round trip`, () => {
    const image = sampleImage(7, 5, channels);
    const decoded = decodePng(encodePng(image));
    assert.deepEqual(decoded, image);
  });
}

test('the encoder writes the signature, an 8-bit IHDR with the right colour type, and is deterministic', () => {
  for (const channels of [1, 3, 4]) {
    const bytes = encodePng(sampleImage(3, 2, channels));
    assert.deepEqual([...bytes.subarray(0, 8)], SIGNATURE);
    assert.equal(String.fromCharCode(...bytes.subarray(12, 16)), 'IHDR');
    assert.equal(bytes[24], 8, 'bit depth');
    assert.equal(bytes[25], COLOR_TYPES[channels], 'colour type');
    assert.equal(bytes[28], 0, 'interlace');
    assert.deepEqual(encodePng(sampleImage(3, 2, channels)), bytes);
  }
});

test('crc32 matches the standard check value', () => {
  assert.equal(crc32(new TextEncoder().encode('123456789')), 0xcbf43926);
});

test('the decoder reverses all five filter types', () => {
  for (const channels of [1, 3, 4]) {
    const image = sampleImage(6, 10, channels);
    const filters = [0, 1, 2, 3, 4, 4, 3, 2, 1, 0];
    const bytes = buildPng(
      { width: 6, height: 10, bitDepth: 8, colorType: COLOR_TYPES[channels], interlace: 0 },
      filterRows(image, filters),
    );
    assert.deepEqual(decodePng(bytes), image);
  }
});

test('the decoder skips ancillary chunks', () => {
  const bytes = encodePng(sampleImage(4, 4, 1));
  const withText = concat([bytes.subarray(0, 33), chunk('tEXt', new TextEncoder().encode('note\0x')), bytes.subarray(33)]);
  assert.deepEqual(decodePng(withText), sampleImage(4, 4, 1));
});

test('the encoder rejects invalid images', () => {
  assert.throws(() => encodePng({ width: 2, height: 2, channels: 2, data: new Uint8Array(8) }), /channels must be 1, 3 or 4/);
  assert.throws(() => encodePng({ width: 2, height: 2, channels: 1, data: new Uint8Array(3) }), /data has 3 bytes, expected 4/);
  assert.throws(() => encodePng({ width: 0, height: 2, channels: 1, data: new Uint8Array(0) }), /width must be an integer/);
});

function rawRows(width: number, height: number, bytesPerPixel: number): Uint8Array {
  return new Uint8Array((width * bytesPerPixel + 1) * height);
}

test('the decoder rejects a bad signature', () => {
  const bytes = encodePng(sampleImage(2, 2, 1));
  bytes[1] ^= 0xff;
  assert.throws(() => decodePng(bytes), /png: bad signature/);
});

test('the decoder rejects a bad CRC', () => {
  const bytes = encodePng(sampleImage(2, 2, 1));
  bytes[16] ^= 0x01; // first byte of the IHDR width
  assert.throws(() => decodePng(bytes), /png: bad CRC in chunk IHDR/);
});

test('the decoder rejects interlaced images', () => {
  const bytes = buildPng({ width: 2, height: 2, bitDepth: 8, colorType: 0, interlace: 1 }, rawRows(2, 2, 1));
  assert.throws(() => decodePng(bytes), /png: interlaced images are not supported/);
});

test('the decoder rejects 16-bit images', () => {
  const bytes = buildPng({ width: 2, height: 2, bitDepth: 16, colorType: 0, interlace: 0 }, rawRows(2, 2, 2));
  assert.throws(() => decodePng(bytes), /png: bit depth 16 is not supported/);
});

test('the decoder rejects palette and grayscale-alpha images', () => {
  const palette = buildPng({ width: 2, height: 2, bitDepth: 8, colorType: 3, interlace: 0 }, rawRows(2, 2, 1));
  assert.throws(() => decodePng(palette), /png: palette images are not supported/);
  const grayAlpha = buildPng({ width: 2, height: 2, bitDepth: 8, colorType: 4, interlace: 0 }, rawRows(2, 2, 2));
  assert.throws(() => decodePng(grayAlpha), /png: grayscale with alpha is not supported/);
});

test('the decoder rejects truncated data', () => {
  const bytes = encodePng(sampleImage(4, 4, 3));
  assert.throws(() => decodePng(bytes.subarray(0, bytes.length - 2)), /png: truncated data \(chunk IEND\)/);
  assert.throws(() => decodePng(bytes.subarray(0, 45)), /png: truncated data \(chunk IDAT\)/);
  assert.throws(() => decodePng(bytes.subarray(0, 8)), /png: truncated data \(chunk header\)/);
});

test('the decoder rejects image data of the wrong length and unknown filters', () => {
  const short = buildPng({ width: 2, height: 2, bitDepth: 8, colorType: 0, interlace: 0 }, rawRows(2, 1, 1));
  assert.throws(() => decodePng(short), /png: image data has 3 bytes after inflate, expected 6/);
  const badFilter = rawRows(2, 2, 1);
  badFilter[3] = 5;
  const bytes = buildPng({ width: 2, height: 2, bitDepth: 8, colorType: 0, interlace: 0 }, badFilter);
  assert.throws(() => decodePng(bytes), /png: unknown filter type 5 in row 1/);
});
