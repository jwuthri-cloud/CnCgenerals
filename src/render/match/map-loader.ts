// Loads a map folder for the match page (contract: docs/spike/play-spec.md, section 11): map.json for the
// simulation, and the heights, blend weights and water level for the renderer.
//
// `buildMapRender` is the pure part (parsed JSON, hashes and pixel arrays in, MapRender out, every check);
// `loadMap` only fetches, hashes and decodes with browser APIs.
import { MAP_SOURCE_FILES, parseMapFile } from '../../match/map-file.ts';
import type { MapRender } from '../../play/types.ts';

/** A decoded picture: RGBA, 4 bytes per pixel, row 0 = the first row of the file. */
export type DecodedImage = { width: number; height: number; data: Uint8Array | Uint8ClampedArray };

export type MapFiles = {
  mapJson: unknown;
  entitiesJson: unknown;
  /** Lower-case hex SHA-256 of each source file, as read from the server. */
  sourceHashes: Readonly<Record<string, string>>;
  heightImage: DecodedImage;
  blendImage: DecodedImage;
};

const MAX_HEIGHT_STEP = 255;
const OPAQUE = 255;

function fail(message: string): never {
  throw new Error(`map files: ${message}`);
}

function readStep(record: Record<string, unknown>, key: string): number {
  const value = record[key];
  if (typeof value !== 'number' || !Number.isInteger(value) || value < 0 || value > MAX_HEIGHT_STEP) {
    fail(`entities.json "${key}" must be an integer in [0, ${MAX_HEIGHT_STEP}], got ${JSON.stringify(value)}`);
  }
  return value;
}

/** The fields of entities.json that the page reads. The bake validated the rest when it wrote map.json. */
function readEntities(json: unknown, mapName: string): { waterLevel: number; maxSlope: number } {
  if (typeof json !== 'object' || json === null || Array.isArray(json)) fail('entities.json must hold an object');
  const record = json as Record<string, unknown>;
  if (record.name !== mapName) fail(`entities.json names map ${JSON.stringify(record.name)}, map.json names "${mapName}"`);
  return { waterLevel: readStep(record, 'waterLevel'), maxSlope: readStep(record, 'maxSlope') };
}

/** The `sources` block of a map.json that parseMapFile has accepted (it checked the keys and the hash format). */
function readSources(mapJson: unknown): Readonly<Record<string, string>> {
  return (mapJson as { sources: Record<string, string> }).sources;
}

function checkHashes(mapJson: unknown, actual: Readonly<Record<string, string>>): void {
  const expected = readSources(mapJson);
  for (const file of MAP_SOURCE_FILES) {
    if (actual[file] !== expected[file]) {
      fail(`${file} has SHA-256 ${String(actual[file])}, map.json expects ${expected[file]}; run tools/bake-map.mjs`);
    }
  }
}

function checkImage(name: string, image: DecodedImage, width: number, height: number): void {
  if (image.width !== width || image.height !== height) {
    fail(`${name} is ${image.width} x ${image.height} pixels, the map is ${width} x ${height} tiles`);
  }
  if (image.data.length !== width * height * 4) {
    fail(`${name} has ${image.data.length} bytes of pixels, expected ${width * height * 4} (RGBA)`);
  }
}

/**
 * The bake's passable rule: a tile is impassable when it lies below the water level or a 4-neighbour differs by
 * more than maxSlope. If the decoded heights do not give map.json's passable tiles, the browser changed the
 * picture while decoding it (colour conversion) and the drawn ground would not match the simulation.
 */
function checkPassable(heights: Uint8Array, passable: Uint8Array, width: number, height: number, waterLevel: number, maxSlope: number): void {
  const steep = (here: number, x: number, y: number): boolean =>
    x >= 0 && y >= 0 && x < width && y < height && Math.abs(here - heights[y * width + x]) > maxSlope;
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const here = heights[y * width + x];
      const blocked = here < waterLevel || steep(here, x - 1, y) || steep(here, x + 1, y) || steep(here, x, y - 1) || steep(here, x, y + 1);
      if (Number(!blocked) !== passable[y * width + x]) {
        fail(`height.png gives tile (${x}, ${y}) ${blocked ? 'impassable' : 'passable'}, map.json says otherwise; was the picture decoded with colour conversion?`);
      }
    }
  }
}

/** Pure part of loadMap: every check, then the MapRender. Arrays are row-major, row 0 = tileY 0 = the first pixel row. */
export function buildMapRender(files: MapFiles): MapRender {
  const parsed = parseMapFile(files.mapJson);
  const { width, height, passable } = parsed.map;
  checkHashes(files.mapJson, files.sourceHashes);
  const { waterLevel, maxSlope } = readEntities(files.entitiesJson, parsed.name);
  checkImage('height.png', files.heightImage, width, height);
  checkImage('blend.png', files.blendImage, width, height);

  const heights = new Uint8Array(width * height);
  for (let tile = 0; tile < width * height; tile++) {
    heights[tile] = files.heightImage.data[tile * 4];
    const [grass, dirt, rock, alpha] = files.blendImage.data.subarray(tile * 4, tile * 4 + 4);
    if (alpha !== OPAQUE) fail(`blend.png pixel ${tile} has alpha ${alpha}, expected ${OPAQUE}`);
    if (grass + dirt + rock === 0) fail(`blend.png pixel ${tile} has no weight (red, green and blue are 0)`);
  }
  const blend = Uint8Array.from(files.blendImage.data);
  checkPassable(heights, passable, width, height, waterLevel, maxSlope);
  return { width, height, heights, blend, passable, waterLevel };
}

// ---------------------------------------------------------------------------------------------
// Browser part

async function fetchBytes(url: string): Promise<Uint8Array<ArrayBuffer>> {
  const response = await fetch(url, { cache: 'no-store' });
  if (!response.ok) throw new Error(`loadMap: ${url} answered ${response.status} ${response.statusText}`);
  return new Uint8Array(await response.arrayBuffer());
}

async function sha256Hex(bytes: Uint8Array<ArrayBuffer>): Promise<string> {
  const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes));
  return Array.from(digest, (byte) => byte.toString(16).padStart(2, '0')).join('');
}

function parseJson(bytes: Uint8Array, name: string): unknown {
  try {
    return JSON.parse(new TextDecoder().decode(bytes));
  } catch (error) {
    throw new Error(`loadMap: ${name} is not valid JSON (${error instanceof Error ? error.message : String(error)})`);
  }
}

/** Decodes a PNG with the browser, without colour conversion or premultiplied alpha, to RGBA pixels. */
async function decodePng(bytes: Uint8Array<ArrayBuffer>, name: string): Promise<DecodedImage> {
  const bitmap = await createImageBitmap(new Blob([bytes], { type: 'image/png' }), {
    colorSpaceConversion: 'none',
    premultiplyAlpha: 'none',
  });
  try {
    const canvas = new OffscreenCanvas(bitmap.width, bitmap.height);
    const context = canvas.getContext('2d', { willReadFrequently: true });
    if (context === null) throw new Error(`loadMap: no 2D canvas context to decode ${name}`);
    context.drawImage(bitmap, 0, 0);
    const pixels = context.getImageData(0, 0, bitmap.width, bitmap.height);
    return { width: pixels.width, height: pixels.height, data: pixels.data };
  } finally {
    bitmap.close();
  }
}

/** Fetches maps/<name>/ (folderUrl ends in "/"), checks it against map.json and builds the MapRender. */
export async function loadMap(folderUrl: string): Promise<{ mapJson: unknown; render: MapRender }> {
  if (!folderUrl.endsWith('/')) throw new Error(`loadMap: the folder URL must end in "/", got "${folderUrl}"`);
  const [mapBytes, heightBytes, blendBytes, entitiesBytes] = await Promise.all(
    ['map.json', 'height.png', 'blend.png', 'entities.json'].map((file) => fetchBytes(folderUrl + file)),
  );
  const sourceBytes: Record<string, Uint8Array<ArrayBuffer>> = {
    'height.png': heightBytes,
    'blend.png': blendBytes,
    'entities.json': entitiesBytes,
  };
  const sourceHashes: Record<string, string> = {};
  for (const file of MAP_SOURCE_FILES) sourceHashes[file] = await sha256Hex(sourceBytes[file]);

  const mapJson = parseJson(mapBytes, 'map.json');
  const render = buildMapRender({
    mapJson,
    entitiesJson: parseJson(entitiesBytes, 'entities.json'),
    sourceHashes,
    heightImage: await decodePng(heightBytes, 'height.png'),
    blendImage: await decodePng(blendBytes, 'blend.png'),
  });
  return { mapJson, render };
}
