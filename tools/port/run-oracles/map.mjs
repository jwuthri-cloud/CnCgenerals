// The oracle of the part "map" (docs/unity/unity-layer.md, sections 7.4, 7.5 and 7.7): writes
// dotnet/oracle/run/map.txt. The C# test is dotnet/Rts.Port.Tests/RunMapTest.cs; keep the two files in step.
//
// The TypeScript side of each case:
// - crc32: crc32 of tools/lib/png.mjs (the reader of the map bake).
// - adler32: the last 4 bytes of node:zlib deflateSync(input), read as a big-endian uint32.
// - sha256: node:crypto.
// - png: decodePng of tools/lib/png.mjs plus the RGBA rule below. The script builds the synthetic pictures itself and
//   checks every expected line against a second witness: the pixels that it encoded, and png.mjs. png.mjs refuses
//   colour type 4, so for that type the encoded pixels are the only witness.
// - render: buildMapRender of src/render/match/map-loader.ts.
// - load: the order of loadMap (map-loader.ts:148-170) with the bytes of the files instead of fetch, and png.mjs plus
//   the RGBA rule instead of the browser's decoder; then parseMapFile and readMapSources, as the page and the worker do.
//
// The RGBA rule (what the browser's getImageData gives for these pictures): grey g -> g,g,g,255; grey and alpha
// g,a -> g,g,g,a; red, green, blue r,g,b -> r,g,b,255; RGBA stays as it is.
//
// Line formats (the C# test writes the same lines):
//   Bytes in an input:  hex:<lower-case hex> | b64:<standard base64> | fill:<byte>x<count> | file:<path from the repository root>
//   Bytes in an output: the list of the values when there are at most 64, else sha256:<lower-case hex of the bytes>
//   ## crc32     crc32 <bytes> => <unsigned decimal>
//   ## adler32   adler32 <bytes> => <unsigned decimal>
//   ## sha256    sha256 <bytes> => <lower-case hex>
//   ## png       png <label> <bytes> => width=<w> height=<h> rgba=<bytes>
//   ## render    definitions of a small map, by name (lines without " => "):
//                  mapjson <name> <JSON text>
//                  entities <name> <JSON text>
//                  hashes <name> <file>=<hex>,<file>=<hex>,...
//                  image <name> height|blend <width> <height> <list of RGBA bytes>
//                cases: render <map> edit=<edit> => width=<w> height=<h> water=<R(waterLevel)> heights=<bytes> blend=<bytes> passable=<bytes>
//                <map> is spike-crossing (the files of maps/spike-crossing, decoded as in the load section) or a defined name.
//                Edits, applied to fresh inputs:
//                  none
//                  hash:<file>=<hex>          the source hash of <file> becomes <hex>
//                  hash-missing:<file>        the source hash of <file> is removed
//                  entities:<JSON text>       entities.json becomes this value
//                  map.json:<JSON text>       map.json becomes this value
//                  height-size:<w>x<h>        the height picture says it has this size (its bytes stay)
//                  blend-size:<w>x<h>         the same for the blend picture
//                  blend-data-short           the last 4 bytes of the blend picture are removed
//                  blend-alpha:<t>=<v>        the alpha byte of blend pixel t becomes v
//                  blend-rgb-zero:<t>         red, green and blue of blend pixel t become 0
//                  height:<t>=<v>             the red byte of height pixel t becomes v
//   ## load      load spike-crossing edit=<edit> => name=<n> width=<w> height=<h> players=<x:y,...> resources=<x:y:amount,...>
//                  sources=<file:hash,...> water=<R(waterLevel)> heights=<bytes> blend=<bytes> passable=<bytes>
//                sources lists the files in MAP_SOURCE_FILES order. Edits of the raw bytes of one file f:
//                  none | f-bom (EF BB BF in front) | f-cut:<n> (the last n bytes removed) | f-append-space (one 0x20 at the end)
//                  | f-last-byte-xor-1 | f-is-<g> (the bytes of file g)
//   A case that throws gives "throws".
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { deflateSync } from 'node:zlib';
import { MAP_SOURCE_FILES, parseMapFile, readMapSources } from '../../../src/match/map-file.ts';
import { buildMapRender } from '../../../src/render/match/map-loader.ts';
import { crc32, decodePng } from '../../lib/png.mjs';
import { list, R, Text } from './lib/format.mjs';

export const name = 'map';

const ROOT = new URL('../../../', import.meta.url);
const MAP_FOLDER = 'maps/spike-crossing';
const FILE_NAMES = ['map.json', 'height.png', 'blend.png', 'entities.json'];
const MAX_LISTED_BYTES = 64;
const SIGNATURE = [137, 80, 78, 71, 13, 10, 26, 10];

// ---------------------------------------------------------------- bytes and their texts

function readRepositoryFile(path) {
  return new Uint8Array(readFileSync(new URL(path, ROOT)));
}

function sha256Hex(bytes) {
  return createHash('sha256').update(bytes).digest('hex');
}

function hex(bytes) {
  return Buffer.from(bytes).toString('hex');
}

function b64(bytes) {
  return Buffer.from(bytes).toString('base64');
}

/** The output text of a byte array: the list when it is short, else its SHA-256. */
function bytesText(bytes) {
  return bytes.length <= MAX_LISTED_BYTES ? list(bytes) : `sha256:${sha256Hex(bytes)}`;
}

function concat(parts) {
  const total = parts.reduce((sum, part) => sum + part.length, 0);
  const out = new Uint8Array(total);
  let offset = 0;
  for (const part of parts) {
    out.set(part, offset);
    offset += part.length;
  }
  return out;
}

function uint32(value) {
  return Uint8Array.of((value >>> 24) & 0xff, (value >>> 16) & 0xff, (value >>> 8) & 0xff, value & 0xff);
}

function readUint32(bytes, offset) {
  return ((bytes[offset] << 24) | (bytes[offset + 1] << 16) | (bytes[offset + 2] << 8) | bytes[offset + 3]) >>> 0;
}

// ---------------------------------------------------------------- the TypeScript side of a load

/** parseJson of map-loader.ts:121 (not exported there): TextDecoder (drops one byte order mark), then JSON.parse. */
function parseJsonBytes(bytes, fileName) {
  try {
    return JSON.parse(new TextDecoder().decode(bytes));
  } catch (error) {
    throw new Error(`loadMap: ${fileName} is not valid JSON (${error instanceof Error ? error.message : String(error)})`);
  }
}

/** decodePng of png.mjs, then the RGBA rule. */
function decodeRgba(bytes) {
  const image = decodePng(bytes);
  return { width: image.width, height: image.height, data: toRgba(image.data, image.width * image.height, image.channels) };
}

/** The RGBA rule for `count` pixels of `channels` bytes each. */
function toRgba(pixels, count, channels) {
  if (channels === 4) return Uint8Array.from(pixels);
  const out = new Uint8Array(count * 4);
  for (let p = 0; p < count; p++) {
    const s = p * channels;
    const grey = channels === 1 || channels === 2;
    out[p * 4] = pixels[s];
    out[p * 4 + 1] = grey ? pixels[s] : pixels[s + 1];
    out[p * 4 + 2] = grey ? pixels[s] : pixels[s + 2];
    out[p * 4 + 3] = channels === 2 ? pixels[s + 1] : 255;
  }
  return out;
}

/** The fields of a MapRender after its size. */
function renderFields(render) {
  return `water=${R(render.waterLevel)} heights=${bytesText(render.heights)} blend=${bytesText(render.blend)} passable=${bytesText(render.passable)}`;
}

function renderText(render) {
  return `width=${render.width} height=${render.height} ${renderFields(render)}`;
}

// ---------------------------------------------------------------- synthetic PNG files

function chunk(type, data) {
  const typeBytes = Uint8Array.from(type, (c) => c.charCodeAt(0));
  const body = concat([typeBytes, data]);
  return concat([uint32(data.length), body, uint32(crc32(body))]);
}

function headerData(width, height, colorType, overrides = {}) {
  const data = concat([uint32(width), uint32(height), Uint8Array.of(8, colorType, 0, 0, 0)]);
  if (overrides.bitDepth !== undefined) data[8] = overrides.bitDepth;
  if (overrides.compression !== undefined) data[10] = overrides.compression;
  if (overrides.filterMethod !== undefined) data[11] = overrides.filterMethod;
  if (overrides.interlace !== undefined) data[12] = overrides.interlace;
  return data;
}

function pngFile(chunks) {
  return concat([Uint8Array.from(SIGNATURE), ...chunks]);
}

const CHANNELS = { 0: 1, 2: 3, 4: 2, 6: 4 };

/** The source bytes of a picture: (i * 53 + 250) & 255 for byte i, so that the filter sums wrap past 255. */
function sourcePixels(count) {
  const out = new Uint8Array(count);
  for (let i = 0; i < count; i++) out[i] = (i * 53 + 250) & 255;
  return out;
}

function paeth(left, up, upLeft) {
  const p = left + up - upLeft;
  const pa = Math.abs(p - left);
  const pb = Math.abs(p - up);
  const pc = Math.abs(p - upLeft);
  if (pa <= pb && pa <= pc) return left;
  return pb <= pc ? up : upLeft;
}

function predictorOf(filter, left, up, upLeft) {
  switch (filter) {
    case 0: return 0;
    case 1: return left;
    case 2: return up;
    case 3: return (left + up) >> 1;
    case 4: return paeth(left, up, upLeft);
    default: throw new Error(`map oracle: no filter type ${filter}`);
  }
}

/** The inverse of unfilter of png.mjs: each row gets its filter byte, then the differences to the predictor. */
function filterRows(pixels, width, height, channels, filters) {
  const stride = width * channels;
  const raw = new Uint8Array((stride + 1) * height);
  for (let y = 0; y < height; y++) {
    const filter = filters[y];
    raw[y * (stride + 1)] = filter;
    for (let i = 0; i < stride; i++) {
      const row = y * stride;
      const left = i >= channels ? pixels[row + i - channels] : 0;
      const up = y > 0 ? pixels[row - stride + i] : 0;
      const upLeft = y > 0 && i >= channels ? pixels[row - stride + i - channels] : 0;
      const predictor = predictorOf(filter, left, up, upLeft);
      raw[y * (stride + 1) + 1 + i] = (pixels[row + i] - predictor) & 0xff;
    }
  }
  return raw;
}

/**
 * A picture with its parts kept apart, so that a case can change one of them.
 * `rows` is the filtered data; `zlib` its zlib stream; the file is IHDR, the chunks of `before`, IDAT, IEND.
 */
function picture({ width, height, colorType, filters, level = 9, pixels }) {
  const channels = CHANNELS[colorType];
  const source = pixels ?? sourcePixels(width * height * channels);
  const rows = filterRows(source, width, height, channels, filters ?? new Array(height).fill(0));
  const zlib = new Uint8Array(deflateSync(rows, { level }));
  const rgba = toRgba(source, width * height, channels);
  return { width, height, colorType, rows, zlib, rgba };
}

function standardFile(p, { header, before = [], idat } = {}) {
  return pngFile([
    chunk('IHDR', header ?? headerData(p.width, p.height, p.colorType)),
    ...before,
    ...(idat ?? [chunk('IDAT', p.zlib)]),
    chunk('IEND', new Uint8Array(0)),
  ]);
}

/** Sets the FCHECK bits of a zlib header so that (cmf * 256 + flg) % 31 == 0. */
function fixCheck(cmf, flg) {
  const base = flg & 0xe0;
  for (let check = 0; check < 32; check++) {
    if (((cmf << 8) | (base | check)) % 31 === 0) return base | check;
  }
  throw new Error('no FCHECK value');
}

function withZlib(zlib, change) {
  const copy = Uint8Array.from(zlib);
  change(copy);
  return copy;
}

/**
 * The synthetic cases: { label, bytes (the file), expected ({ width, height, rgba }, or null for a refusal),
 * pngMjs (png.mjs can read the colour type, so it is a second witness) }.
 */
function pngCases() {
  const cases = [];
  const accept = (label, p, bytes) => cases.push({ label, bytes, expected: { width: p.width, height: p.height, rgba: p.rgba }, pngMjs: p.colorType !== 4 });
  const refuse = (label, bytes) => cases.push({ label, bytes, expected: null, pngMjs: true });

  const greyNone = picture({ width: 3, height: 2, colorType: 0 });
  const greyNoneFile = standardFile(greyNone);
  accept('grey-none', greyNone, greyNoneFile);
  for (const [label, colorType] of [['grey-filters', 0], ['rgb-filters', 2], ['grey-alpha-filters', 4], ['rgba-filters', 6]]) {
    const p = picture({ width: 2, height: 5, colorType, filters: [0, 1, 2, 3, 4] });
    accept(label, p, standardFile(p));
  }
  const paethOnly = picture({ width: 4, height: 4, colorType: 6, filters: [4, 4, 4, 4] });
  accept('rgba-paeth-only', paethOnly, standardFile(paethOnly));
  const stored = picture({ width: 3, height: 2, colorType: 2, level: 0 });
  accept('stored', stored, standardFile(stored));
  const split = picture({ width: 3, height: 3, colorType: 6 });
  const cut = Math.floor(split.zlib.length / 2);
  accept('idat-split', split, standardFile(split, {
    idat: [chunk('IDAT', split.zlib.subarray(0, cut)), chunk('IDAT', new Uint8Array(0)), chunk('IDAT', split.zlib.subarray(cut))],
  }));
  const ancillary = picture({ width: 2, height: 2, colorType: 0 });
  accept('ancillary', ancillary, standardFile(ancillary, {
    before: [chunk('tEXt', Uint8Array.from('Comment\0map', (c) => c.charCodeAt(0))), chunk('gAMA', uint32(45455))],
  }));
  const onePixel = picture({ width: 1, height: 1, colorType: 0, pixels: Uint8Array.of(7) });
  accept('one-pixel', onePixel, standardFile(onePixel));
  // The ties of paeth in row 1. Pixel (1, 1): left 6, up 12, upLeft 10 give pa = pc = 2 < pb = 4, so left wins.
  // Pixel (3, 1): left 12, up 6, upLeft 10 give pb = pc = 2 < pa = 4, so up wins.
  const paethTies = picture({ width: 4, height: 2, colorType: 0, filters: [4, 4], pixels: Uint8Array.of(10, 12, 10, 6, 6, 50, 12, 60) });
  accept('paeth-ties', paethTies, standardFile(paethTies));
  // The first letter of a chunk type: "a" (97) marks an ancillary chunk, "Z" (90) a critical one.
  accept('ancillary-a', ancillary, standardFile(ancillary, { before: [chunk('aXYz', Uint8Array.of(1, 2, 3))] }));
  // The largest side, 16384, in each direction.
  const wide = picture({ width: 16384, height: 1, colorType: 0 });
  accept('width-16384', wide, standardFile(wide));
  const tall = picture({ width: 1, height: 16384, colorType: 0 });
  accept('height-16384', tall, standardFile(tall));

  const badSignature = Uint8Array.from(greyNoneFile);
  badSignature[0] = 136;
  refuse('bad-signature', badSignature);
  refuse('short', greyNoneFile.subarray(0, 20));
  refuse('chunk-truncated', greyNoneFile.subarray(0, greyNoneFile.length - 6));
  const badCrc = Uint8Array.from(greyNoneFile);
  // The CRC of IDAT ends where IEND (12 bytes) begins.
  badCrc[greyNoneFile.length - 12 - 1] ^= 1;
  refuse('bad-crc', badCrc);
  refuse('after-iend', concat([greyNoneFile, Uint8Array.of(0)]));
  refuse('no-ihdr-first', pngFile([
    chunk('tEXt', Uint8Array.from('a\0b', (c) => c.charCodeAt(0))),
    chunk('IHDR', headerData(3, 2, 0)),
    chunk('IDAT', greyNone.zlib),
    chunk('IEND', new Uint8Array(0)),
  ]));
  refuse('ihdr-12', standardFile(greyNone, { header: headerData(3, 2, 0).subarray(0, 12) }));
  refuse('width-0', standardFile(greyNone, { header: headerData(0, 2, 0) }));
  refuse('height-16385', standardFile(greyNone, { header: headerData(3, 16385, 0) }));
  refuse('depth-16', standardFile(greyNone, { header: headerData(3, 2, 0, { bitDepth: 16 }) }));
  refuse('palette', standardFile(greyNone, { header: headerData(3, 2, 3), before: [chunk('PLTE', Uint8Array.of(0, 0, 0, 255, 255, 255))] }));
  refuse('type-1', standardFile(greyNone, { header: headerData(3, 2, 1) }));
  refuse('compression-1', standardFile(greyNone, { header: headerData(3, 2, 0, { compression: 1 }) }));
  refuse('filter-method-1', standardFile(greyNone, { header: headerData(3, 2, 0, { filterMethod: 1 }) }));
  refuse('interlace-1', standardFile(greyNone, { header: headerData(3, 2, 0, { interlace: 1 }) }));
  refuse('two-ihdr', standardFile(greyNone, { before: [chunk('IHDR', headerData(3, 2, 0))] }));
  const rgb = picture({ width: 3, height: 2, colorType: 2 });
  refuse('plte-in-rgb', standardFile(rgb, { before: [chunk('PLTE', Uint8Array.of(0, 0, 0, 255, 255, 255))] }));
  refuse('critical-unknown', standardFile(greyNone, { before: [chunk('ABCD', Uint8Array.of(1, 2, 3))] }));
  refuse('critical-z', standardFile(greyNone, { before: [chunk('ZXYz', Uint8Array.of(1, 2, 3))] }));
  // Pictures one pixel too large, with the pixel data that their size needs.
  const tooWide = picture({ width: 16385, height: 1, colorType: 0 });
  refuse('width-16385-data', standardFile(tooWide));
  const tooTall = picture({ width: 1, height: 16385, colorType: 0 });
  refuse('height-16385-data', standardFile(tooTall));
  refuse('no-idat', pngFile([chunk('IHDR', headerData(3, 2, 0)), chunk('IEND', new Uint8Array(0))]));
  const zlibCase = (label, change) => refuse(label, standardFile(greyNone, { idat: [chunk('IDAT', withZlib(greyNone.zlib, change))] }));
  zlibCase('zlib-method-7', (z) => {
    z[0] = 0x77;
    z[1] = fixCheck(z[0], z[1]);
  });
  zlibCase('zlib-fcheck', (z) => {
    z[1] ^= 1;
  });
  // CINFO 8 asks for a window of 2^16 bytes: zlib allows at most 7 (2^15).
  zlibCase('zlib-window-8', (z) => {
    z[0] = 0x88;
    z[1] = fixCheck(z[0], z[1]);
  });
  zlibCase('zlib-dictionary', (z) => {
    z[1] = fixCheck(z[0], z[1] | 0x20);
  });
  zlibCase('adler', (z) => {
    z[z.length - 1] ^= 1;
  });
  const z = greyNone.zlib;
  const middle = 2 + Math.floor((z.length - 6) / 2) - 1;
  const truncated = concat([z.subarray(0, middle), z.subarray(middle + 3)]);
  refuse('deflate-truncated', standardFile(greyNone, { idat: [chunk('IDAT', truncated)] }));
  const threeRows = picture({ width: 3, height: 3, colorType: 0 });
  refuse('rows-short', standardFile(greyNone, { header: headerData(3, 3, 0) }));
  refuse('rows-long', standardFile(threeRows, { header: headerData(3, 2, 0) }));
  const filter5Rows = Uint8Array.from(greyNone.rows);
  filter5Rows[4] = 5; // the filter byte of row 1 (3 bytes per row plus the filter byte)
  refuse('filter-5', standardFile(greyNone, { idat: [chunk('IDAT', new Uint8Array(deflateSync(filter5Rows)))] }));
  return cases;
}

function sameBytes(a, b) {
  return a.length === b.length && a.every((value, i) => value === b[i]);
}

/** The png.mjs witness of one synthetic case: stops the script when it disagrees with the expected line. */
function witness(c) {
  if (!c.pngMjs) return;
  let decoded = null;
  try {
    decoded = decodeRgba(c.bytes);
  } catch {
    decoded = null;
  }
  if (c.expected === null) {
    if (decoded !== null) throw new Error(`map oracle: png.mjs reads the case "${c.label}", which must be refused`);
    return;
  }
  if (decoded === null || decoded.width !== c.expected.width || decoded.height !== c.expected.height || !sameBytes(decoded.data, c.expected.rgba)) {
    throw new Error(`map oracle: png.mjs does not give the encoded pixels of the case "${c.label}"`);
  }
}

// ---------------------------------------------------------------- the passable rule (to choose height edits)

/** The rule of checkPassable (map-loader.ts:72-84) and of computePassable of tools/bake-map.mjs. */
function passableOf(heights, width, height, waterLevel, maxSlope) {
  const out = new Uint8Array(width * height);
  const steep = (here, x, y) => x >= 0 && y >= 0 && x < width && y < height && Math.abs(here - heights[y * width + x]) > maxSlope;
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const here = heights[y * width + x];
      const blocked = here < waterLevel || steep(here, x - 1, y) || steep(here, x + 1, y) || steep(here, x, y - 1) || steep(here, x, y + 1);
      out[y * width + x] = blocked ? 0 : 1;
    }
  }
  return out;
}

// ---------------------------------------------------------------- map sets and edits

function realFiles() {
  const files = {};
  for (const file of FILE_NAMES) files[file] = readRepositoryFile(`${MAP_FOLDER}/${file}`);
  return files;
}

/** The inputs of buildMapRender from the four files, in the order of loadMap. */
function setFromFiles(files) {
  const sourceHashes = {};
  for (const file of MAP_SOURCE_FILES) sourceHashes[file] = sha256Hex(files[file]);
  const mapJson = parseJsonBytes(files['map.json'], 'map.json');
  return {
    mapJson,
    entitiesJson: parseJsonBytes(files['entities.json'], 'entities.json'),
    sourceHashes,
    heightImage: decodeRgba(files['height.png']),
    blendImage: decodeRgba(files['blend.png']),
  };
}

function applyRenderEdit(set, edit) {
  if (edit === 'none') return;
  if (edit === 'blend-data-short') {
    set.blendImage.data = set.blendImage.data.subarray(0, set.blendImage.data.length - 4);
    return;
  }
  const colon = edit.indexOf(':');
  if (colon < 0) throw new Error(`map oracle: unknown render edit "${edit}"`);
  const op = edit.slice(0, colon);
  const arg = edit.slice(colon + 1);
  const pair = () => {
    const equals = arg.indexOf('=');
    return [arg.slice(0, equals), arg.slice(equals + 1)];
  };
  const size = () => arg.split('x').map(Number);
  switch (op) {
    case 'hash': {
      const [file, value] = pair();
      set.sourceHashes[file] = value;
      return;
    }
    case 'hash-missing':
      delete set.sourceHashes[arg];
      return;
    case 'entities':
      set.entitiesJson = JSON.parse(arg);
      return;
    case 'map.json':
      set.mapJson = JSON.parse(arg);
      return;
    case 'height-size':
      [set.heightImage.width, set.heightImage.height] = size();
      return;
    case 'blend-size':
      [set.blendImage.width, set.blendImage.height] = size();
      return;
    case 'blend-alpha': {
      const [t, v] = pair().map(Number);
      set.blendImage.data[t * 4 + 3] = v;
      return;
    }
    case 'blend-rgb-zero': {
      const t = Number(arg);
      set.blendImage.data[t * 4] = 0;
      set.blendImage.data[t * 4 + 1] = 0;
      set.blendImage.data[t * 4 + 2] = 0;
      return;
    }
    case 'height': {
      const [t, v] = pair().map(Number);
      set.heightImage.data[t * 4] = v;
      return;
    }
    default:
      throw new Error(`map oracle: unknown render edit "${edit}"`);
  }
}

function applyLoadEdit(files, edit) {
  if (edit === 'none') return;
  const file = FILE_NAMES.find((f) => edit.startsWith(`${f}-`));
  if (file === undefined) throw new Error(`map oracle: unknown load edit "${edit}"`);
  const rest = edit.slice(file.length + 1);
  const bytes = files[file];
  if (rest === 'bom') files[file] = concat([Uint8Array.of(0xef, 0xbb, 0xbf), bytes]);
  else if (rest === 'append-space') files[file] = concat([bytes, Uint8Array.of(0x20)]);
  else if (rest === 'last-byte-xor-1') {
    const copy = Uint8Array.from(bytes);
    copy[copy.length - 1] ^= 1;
    files[file] = copy;
  } else if (rest.startsWith('cut:')) files[file] = bytes.subarray(0, bytes.length - Number(rest.slice(4)));
  else if (rest.startsWith('is-') && FILE_NAMES.includes(rest.slice(3))) files[file] = files[rest.slice(3)];
  else throw new Error(`map oracle: unknown load edit "${edit}"`);
}

// ---------------------------------------------------------------- the small maps

const SMALL_SOURCES = { 'height.png': 'a'.repeat(64), 'blend.png': 'b'.repeat(64), 'entities.json': 'c'.repeat(64) };
const PLAIN_BLEND_PIXEL = [255, 0, 0, 255];

/** The small maps, 3 x 2 tiles each. Their passable tiles come from the passable rule, so each "none" case is accepted. */
const SMALL_MAPS = [
  {
    name: 'small',
    heights: [20, 22, 24, 18, 21, 9],
    waterLevel: 15,
    maxSlope: 5,
    blend: [200, 30, 25, 255, 0, 0, 1, 255, 10, 200, 45, 255, 90, 90, 75, 255, 0, 255, 0, 255, 1, 0, 0, 255],
  },
  // Every tile at 255: each water level and each slope of [0, 255] leaves every tile passable, so readStep's bounds
  // decide alone whether a case throws.
  { name: 'top', heights: [255, 255, 255, 255, 255, 255], waterLevel: 0, maxSlope: 0, blend: new Array(6).fill(PLAIN_BLEND_PIXEL).flat() },
  // Tile (0, 0) lies 10 steps above its neighbours. Tiles (1, 0) and (0, 1) are impassable only because the rule
  // looks at their neighbours in column 0 and row 0.
  { name: 'edge', heights: [30, 20, 20, 20, 20, 20], waterLevel: 0, maxSlope: 5, blend: new Array(6).fill(PLAIN_BLEND_PIXEL).flat() },
];
const SMALL_WIDTH = 3;
const SMALL_HEIGHT = 2;

function smallMapJson(name, passable) {
  return JSON.stringify({
    format: 1,
    name,
    width: SMALL_WIDTH,
    height: SMALL_HEIGHT,
    passable: b64(passable),
    players: [{ tileX: 0, tileY: 0 }, { tileX: 2, tileY: 1 }],
    resources: [],
    sources: SMALL_SOURCES,
  });
}

/** Writes the definition lines of a small map. Returns its name, its passable tiles and a source of fresh inputs of buildMapRender. */
function defineSmallMap(t, spec) {
  const passable = passableOf(spec.heights, SMALL_WIDTH, SMALL_HEIGHT, spec.waterLevel, spec.maxSlope);
  const heightImage = toRgba(Uint8Array.from(spec.heights), SMALL_WIDTH * SMALL_HEIGHT, 1);
  const mapJson = smallMapJson(spec.name, passable);
  const entitiesJson = JSON.stringify({ name: spec.name, waterLevel: spec.waterLevel, maxSlope: spec.maxSlope });
  t.line(`mapjson ${spec.name} ${mapJson}`);
  t.line(`entities ${spec.name} ${entitiesJson}`);
  t.line(`hashes ${spec.name} ${MAP_SOURCE_FILES.map((file) => `${file}=${SMALL_SOURCES[file]}`).join(',')}`);
  t.line(`image ${spec.name} height ${SMALL_WIDTH} ${SMALL_HEIGHT} ${list(heightImage)}`);
  t.line(`image ${spec.name} blend ${SMALL_WIDTH} ${SMALL_HEIGHT} ${list(spec.blend)}`);
  return {
    name: spec.name,
    passable,
    set: () => ({
      mapJson: JSON.parse(mapJson),
      entitiesJson: JSON.parse(entitiesJson),
      sourceHashes: { ...SMALL_SOURCES },
      heightImage: { width: SMALL_WIDTH, height: SMALL_HEIGHT, data: Uint8Array.from(heightImage) },
      blendImage: { width: SMALL_WIDTH, height: SMALL_HEIGHT, data: Uint8Array.from(spec.blend) },
    }),
  };
}

// ---------------------------------------------------------------- sections

function crcSection(t) {
  t.section('crc32');
  const height = readRepositoryFile(`${MAP_FOLDER}/height.png`);
  const ihdr = height.subarray(12, 29); // type and data of the first chunk
  if (crc32(ihdr) !== readUint32(height, 29)) throw new Error('map oracle: png.mjs crc32 differs from the CRC in height.png');
  const inputs = [new Uint8Array(0), Uint8Array.from('123456789', (c) => c.charCodeAt(0)), Uint8Array.from('IEND', (c) => c.charCodeAt(0)), ihdr];
  for (const bytes of inputs) t.run(`crc32 hex:${hex(bytes)}`, () => String(crc32(bytes)));
  t.run('crc32 fill:255x1000', () => String(crc32(new Uint8Array(1000).fill(255))));
}

function adlerOf(bytes) {
  const z = deflateSync(bytes);
  return readUint32(z, z.length - 4);
}

function adlerSection(t) {
  t.section('adler32');
  t.run('adler32 hex:', () => String(adlerOf(new Uint8Array(0))));
  t.run(`adler32 hex:${hex(Uint8Array.from('Wikipedia', (c) => c.charCodeAt(0)))}`, () => String(adlerOf(Uint8Array.from('Wikipedia', (c) => c.charCodeAt(0)))));
  t.run('adler32 fill:255x70000', () => String(adlerOf(new Uint8Array(70000).fill(255))));
  t.run(`adler32 file:${MAP_FOLDER}/entities.json`, () => String(adlerOf(readRepositoryFile(`${MAP_FOLDER}/entities.json`))));
}

function shaSection(t) {
  t.section('sha256');
  t.run('sha256 hex:', () => sha256Hex(new Uint8Array(0)));
  t.run('sha256 hex:616263', () => sha256Hex(Uint8Array.of(0x61, 0x62, 0x63)));
  for (const file of ['height.png', 'blend.png', 'entities.json', 'map.json']) {
    t.run(`sha256 file:${MAP_FOLDER}/${file}`, () => sha256Hex(readRepositoryFile(`${MAP_FOLDER}/${file}`)));
  }
}

function pngSection(t) {
  t.section('png');
  for (const file of ['height.png', 'blend.png']) {
    const path = `${MAP_FOLDER}/${file}`;
    t.run(`png ${file} file:${path}`, () => {
      const image = decodeRgba(readRepositoryFile(path));
      return `width=${image.width} height=${image.height} rgba=${bytesText(image.data)}`;
    });
  }
  for (const c of pngCases()) {
    witness(c);
    const output = c.expected === null ? 'throws' : `width=${c.expected.width} height=${c.expected.height} rgba=${bytesText(c.expected.rgba)}`;
    t.line(`png ${c.label} b64:${b64(c.bytes)} => ${output}`);
  }
}

function renderSection(t) {
  t.section('render');
  const files = realFiles();
  const base = setFromFiles(files);
  const parsed = parseMapFile(base.mapJson);
  const { width, height, passable } = parsed.map;
  const heights = Uint8Array.from({ length: width * height }, (_, tile) => base.heightImage.data[tile * 4]);
  const { waterLevel, maxSlope } = base.entitiesJson;
  const flips = (tile, value) => {
    const changed = Uint8Array.from(heights);
    changed[tile] = value;
    return !sameBytes(passableOf(changed, width, height, waterLevel, maxSlope), passable);
  };
  // The first passable tile: height 0 puts it under water.
  const flipTile = passable.indexOf(1);
  if (!flips(flipTile, 0)) throw new Error('map oracle: height 0 does not flip the first passable tile');
  // The first tile whose height can rise by one step without a change of passable.
  let quietTile = -1;
  for (let tile = 0; tile < width * height && quietTile < 0; tile++) {
    if (heights[tile] < 255 && !flips(tile, heights[tile] + 1)) quietTile = tile;
  }
  if (quietTile < 0) throw new Error('map oracle: no tile can change its height without a change of passable');

  // The edits run outside t.run: a fault of an edit stops the script instead of passing for "throws".
  const realCase = (edit) => {
    const set = setFromFiles(files);
    applyRenderEdit(set, edit);
    t.run(`render spike-crossing edit=${edit}`, () => renderText(buildMapRender(set)));
  };
  const entities = (value) => `entities:${JSON.stringify(value)}`;
  const named = (fields) => ({ name: 'spike-crossing', ...fields });
  for (const edit of [
    'none',
    `hash:height.png=${'0'.repeat(64)}`,
    'hash-missing:entities.json',
    'entities:[]',
    entities({ name: 'other', waterLevel: 48, maxSlope: 7 }),
    entities({ waterLevel: 48, maxSlope: 7 }),
    entities(named({ waterLevel: 48, maxSlope: 7 })),
    entities(named({ waterLevel: 256, maxSlope: 7 })),
    entities(named({ waterLevel: -1, maxSlope: 7 })),
    'entities:{"name":"spike-crossing","waterLevel":48.5,"maxSlope":7}',
    entities(named({ waterLevel: '48', maxSlope: 7 })),
    entities(named({ waterLevel: 48 })),
    entities(named({ waterLevel: 48, maxSlope: 256 })),
    entities(named({ waterLevel: 49, maxSlope: 7 })),
    entities(named({ waterLevel: 48, maxSlope: 8 })),
    entities(named({ waterLevel: 0, maxSlope: 255 })),
    'height-size:127x128',
    'blend-size:128x127',
    'blend-data-short',
    'blend-alpha:5=254',
    'blend-rgb-zero:7',
    `height:${flipTile}=0`,
    `height:${quietTile}=${heights[quietTile] + 1}`,
  ]) {
    realCase(edit);
  }

  const smallCase = (map, edit) => {
    const set = map.set();
    applyRenderEdit(set, edit);
    t.run(`render ${map.name} edit=${edit}`, () => renderText(buildMapRender(set)));
  };
  const [smallSpec, topSpec, edgeSpec] = SMALL_MAPS;
  const small = defineSmallMap(t, smallSpec);
  const flipped = Uint8Array.from(small.passable);
  flipped[4] ^= 1;
  for (const edit of ['none', `map.json:${smallMapJson('small', flipped)}`, 'blend-alpha:2=0', 'blend-rgb-zero:5', 'height:1=23', 'height:3=9']) {
    smallCase(small, edit);
  }

  // The bounds of readStep: 0 and 255 are accepted, -1, 256 and a fraction are not.
  const top = defineSmallMap(t, topSpec);
  const topEntities = (fields) => entities({ name: 'top', waterLevel: 0, maxSlope: 0, ...fields });
  for (const edit of [
    'none',
    topEntities({ waterLevel: 255 }),
    topEntities({ maxSlope: 255 }),
    topEntities({ waterLevel: 255, maxSlope: 255 }),
    topEntities({ waterLevel: 256 }),
    topEntities({ maxSlope: 256 }),
    topEntities({ maxSlope: -1 }),
    'entities:{"name":"top","waterLevel":15.5,"maxSlope":0}',
    'entities:{"name":"top","waterLevel":0,"maxSlope":2.5}',
  ]) {
    smallCase(top, edit);
  }

  // The neighbours in column 0 and row 0 count; a height 5 steps away is not steep, 6 steps away is.
  const edge = defineSmallMap(t, edgeSpec);
  for (const edit of ['none', 'height:0=25', 'height:0=26']) smallCase(edge, edit);
}

function loadSection(t) {
  t.section('load');
  for (const edit of [
    'none',
    'map.json-bom',
    'map.json-cut:10',
    'map.json-append-space',
    'entities.json-bom',
    'entities.json-append-space',
    'height.png-last-byte-xor-1',
    'blend.png-is-height.png',
    'height.png-cut:1',
  ]) {
    const files = realFiles();
    applyLoadEdit(files, edit);
    t.run(`load spike-crossing edit=${edit}`, () => {
      const set = setFromFiles(files);
      const render = buildMapRender(set);
      const matchMap = parseMapFile(set.mapJson);
      const sources = readMapSources(set.mapJson);
      return (
        `name=${matchMap.name} width=${matchMap.map.width} height=${matchMap.map.height}` +
        ` players=${list(matchMap.players, (p) => `${p.tileX}:${p.tileY}`)}` +
        ` resources=${list(matchMap.resources, (r) => `${r.tileX}:${r.tileY}:${r.amount}`)}` +
        ` sources=${list(MAP_SOURCE_FILES, (file) => `${file}:${sources[file]}`)} ${renderFields(render)}`
      );
    });
  }
}

export function write() {
  const t = new Text();
  crcSection(t);
  adlerSection(t);
  shaSection(t);
  pngSection(t);
  renderSection(t);
  loadSection(t);
  return t.toString();
}
