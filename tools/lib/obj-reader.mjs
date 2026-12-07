// Strict reader for Wavefront OBJ and MTL texts (docs/spike/asset-spec.md, section 11.2).
// Pure functions from text to plain data, no file access. The texts come from downloaded files, so they are
// untrusted data: every line is checked, anything the converter cannot use is an error that names the line, and
// the limits are checked before more memory is taken.

import { Buffer } from 'node:buffer';

export const OBJ_LIMITS = Object.freeze({
  maxBytes: 16 * 1024 * 1024,
  maxVertices: 2_000_000,
  maxTriangles: 2_000_000,
  maxMaterials: 256,
});

/**
 * A decimal number as OBJ and MTL files write it; no hex, no "Infinity", no "NaN". Each digit can match only one
 * part of the pattern, so a long token is tested in linear time.
 */
const NUMBER_PATTERN = /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/;
/** Longest value that an error message quotes in full; a longer one is cut, so a huge token gives a short message. */
const MAX_QUOTED_LENGTH = 40;
/** Control characters (U+0000 to U+001F and U+007F), which no file name may hold. */
const CONTROL_CHARACTER_PATTERN = /[\u0000-\u001f\u007f]/;
/** The four corner forms: v, v/vt, v//vn, v/vt/vn. Groups: v, vt (v/vt), vt (v/vt/vn, absent for v//vn), vn. */
const CORNER_PATTERN = /^(-?\d+)(?:\/(-?\d+)|\/(-?\d+)?\/(-?\d+))?$/;
const UNLIMITED = Number.POSITIVE_INFINITY;
const MIN_FACE_CORNERS = 3;

/** OBJ keywords and the number of values each takes, as [min, max]. */
const OBJ_VALUE_COUNTS = new Map([
  ['v', [3, 3]],
  ['vn', [3, 3]],
  ['vt', [1, 3]],
  ['f', [MIN_FACE_CORNERS, UNLIMITED]],
  ['usemtl', [1, 1]],
  ['mtllib', [1, 1]],
  ['o', [1, 1]],
  ['g', [1, UNLIMITED]],
  ['s', [1, 1]],
]);

/** MTL keywords that are read and ignored, with the number of values each takes. */
const MTL_IGNORED_VALUE_COUNTS = new Map([
  ['Ns', 1],
  ['Ka', 3],
  ['Ks', 3],
  ['Ke', 3],
  ['Ni', 1],
  ['illum', 1],
]);
/** MTL keywords that name a texture (besides every "map_..." keyword). */
const MTL_TEXTURE_KEYWORDS = new Set(['bump', 'disp', 'decal', 'refl']);
const DEFAULT_ALPHA = 1;

/**
 * Geometry of an OBJ text: positions, normals, triangles (three corners with a position index and a normal index
 * or none, and a material name or none), the names of its material libraries, and counts of what was dropped.
 * Positions and normals hold 3 numbers each; indices are 0-based.
 * @param {string} text
 * @returns {{
 *   positions: number[],
 *   normals: number[],
 *   triangles: { positions: [number, number, number], normals: [number | null, number | null, number | null], material: string | null }[],
 *   materialLibraries: string[],
 *   dropped: { textureCoordinates: number, zeroAreaTriangles: number },
 * }}
 */
export function parseObj(text) {
  checkTextSize(text, 'OBJ');
  const positions = [];
  const normals = [];
  const triangles = [];
  const materialLibraries = [];
  const dropped = { textureCoordinates: 0, zeroAreaTriangles: 0 };
  let trianglesRead = 0;
  let material = null;

  forEachLine(text, 'OBJ', (keyword, values, error) => {
    const counts = OBJ_VALUE_COUNTS.get(keyword);
    if (counts === undefined) throw error(`unknown keyword "${keyword}"`);
    checkValueCount(keyword, values, counts, error);
    switch (keyword) {
      case 'v':
        if (positions.length / 3 >= OBJ_LIMITS.maxVertices) throw error(`more than ${OBJ_LIMITS.maxVertices} vertices`);
        positions.push(...values.map((value) => readCoordinate(value, error)));
        break;
      case 'vn': {
        const normal = values.map((value) => readNumber(value, error));
        if (normal[0] === 0 && normal[1] === 0 && normal[2] === 0) throw error('a normal of length 0');
        normals.push(...normal);
        break;
      }
      case 'vt':
        // Texture coordinates are not kept: the models have no texture. They are counted so a face can check its indices.
        for (const value of values) readNumber(value, error);
        dropped.textureCoordinates++;
        break;
      case 'f': {
        const faceTriangles = values.length - 2;
        if (trianglesRead + faceTriangles > OBJ_LIMITS.maxTriangles) throw error(`more than ${OBJ_LIMITS.maxTriangles} triangles`);
        trianglesRead += faceTriangles;
        const corners = values.map((value) =>
          readCorner(value, { positions: positions.length / 3, textureCoordinates: dropped.textureCoordinates, normals: normals.length / 3 }, error),
        );
        // A face with more than three corners is a fan from its first corner.
        for (let k = 1; k + 1 < corners.length; k++) {
          const corner = [corners[0], corners[k], corners[k + 1]];
          const cornerPositions = /** @type {[number, number, number]} */ (corner.map((c) => c.position));
          if (hasZeroArea(positions, cornerPositions)) {
            dropped.zeroAreaTriangles++;
            continue;
          }
          triangles.push({ positions: cornerPositions, normals: /** @type {[number | null, number | null, number | null]} */ (corner.map((c) => c.normal)), material });
        }
        break;
      }
      case 'usemtl':
        material = values[0];
        break;
      case 'mtllib':
        materialLibraries.push(readPlainFileName(values[0], error));
        break;
      // o, g and s are ignored: pieces come from shared vertices, normals from vn.
    }
  });

  return { positions, normals, triangles, materialLibraries, dropped };
}

/**
 * Materials of an MTL text, in file order: name, diffuse colour (three numbers), alpha.
 * @param {string} text
 * @returns {{ name: string, diffuse: [number, number, number], alpha: number }[]}
 */
export function parseMtl(text) {
  checkTextSize(text, 'MTL');
  /** @type {{ name: string, line: number, diffuse: number[] | null, alpha: number | null }[]} */
  const materials = [];
  const names = new Set();

  forEachLine(text, 'MTL', (keyword, values, error, line) => {
    if (keyword.startsWith('map_') || MTL_TEXTURE_KEYWORDS.has(keyword)) throw error(`textures are not supported ("${keyword}")`);
    if (keyword === 'newmtl') {
      checkValueCount(keyword, values, [1, 1], error);
      const name = values[0];
      if (names.has(name)) throw error(`material "${name}" appears twice`);
      if (materials.length >= OBJ_LIMITS.maxMaterials) throw error(`more than ${OBJ_LIMITS.maxMaterials} materials`);
      names.add(name);
      materials.push({ name, line, diffuse: null, alpha: null });
      return;
    }
    const ignoredCount = MTL_IGNORED_VALUE_COUNTS.get(keyword);
    if (keyword !== 'Kd' && keyword !== 'd' && ignoredCount === undefined) throw error(`unknown keyword "${keyword}"`);
    const current = materials.at(-1);
    if (current === undefined) throw error(`"${keyword}" before the first "newmtl"`);
    if (ignoredCount !== undefined) {
      checkValueCount(keyword, values, [ignoredCount, ignoredCount], error);
      for (const value of values) readNumber(value, error);
    } else if (keyword === 'Kd') {
      checkValueCount(keyword, values, [3, 3], error);
      if (current.diffuse !== null) throw error(`material "${current.name}" has a second "Kd"`);
      current.diffuse = values.map((value) => readUnitNumber(value, error));
    } else {
      checkValueCount(keyword, values, [1, 1], error);
      if (current.alpha !== null) throw error(`material "${current.name}" has a second "d"`);
      current.alpha = readUnitNumber(values[0], error);
    }
  });

  return materials.map(({ name, line, diffuse, alpha }) => {
    if (diffuse === null) throw new Error(`MTL line ${line}: material "${name}" has no "Kd"`);
    return { name, diffuse: /** @type {[number, number, number]} */ (diffuse), alpha: alpha ?? DEFAULT_ALPHA };
  });
}

// ---------------------------------------------------------------------------------------------
// Lines and values

/** Throws when the text is above the byte limit. A string has at least as many UTF-8 bytes as code units. */
function checkTextSize(text, format) {
  if (typeof text !== 'string') throw new Error(`${format}: the text must be a string`);
  if (text.length > OBJ_LIMITS.maxBytes || Buffer.byteLength(text, 'utf8') > OBJ_LIMITS.maxBytes) {
    throw new Error(`${format}: the text is larger than ${OBJ_LIMITS.maxBytes} bytes`);
  }
}

/**
 * Calls `visit(keyword, values, error, lineNumber)` for every line that is not blank or a comment. Lines end with
 * LF or CRLF. `error(message)` makes an Error that names the format and the line number.
 */
function forEachLine(text, format, visit) {
  const lines = text.split('\n');
  for (let index = 0; index < lines.length; index++) {
    const content = lines[index].trim();
    if (content === '' || content.startsWith('#')) continue;
    const lineNumber = index + 1;
    const [keyword, ...values] = content.split(/\s+/);
    visit(keyword, values, (message) => new Error(`${format} line ${lineNumber}: ${message}`), lineNumber);
  }
}

function checkValueCount(keyword, values, [min, max], error) {
  if (values.length >= min && values.length <= max) return;
  const expected = min === max ? `${min}` : max === UNLIMITED ? `at least ${min}` : `${min} to ${max}`;
  throw error(`"${keyword}" takes ${expected} values, got ${values.length}`);
}

/** The value for an error message: as it is when short, else its start and its length. */
function shorten(value) {
  return value.length <= MAX_QUOTED_LENGTH ? value : `${value.slice(0, MAX_QUOTED_LENGTH)}... (${value.length} characters)`;
}

function readNumber(value, error) {
  const number = NUMBER_PATTERN.test(value) ? Number(value) : Number.NaN;
  if (!Number.isFinite(number)) throw error(`"${shorten(value)}" is not a finite number`);
  return number;
}

/** A position coordinate: the GLB stores it as a 32-bit float, so it must be finite in that range too. */
function readCoordinate(value, error) {
  const number = readNumber(value, error);
  if (!Number.isFinite(Math.fround(number))) throw error(`"${shorten(value)}" is outside the range of a 32-bit float`);
  return number;
}

function readUnitNumber(value, error) {
  const number = readNumber(value, error);
  if (number < 0 || number > 1) throw error(`${shorten(value)} is outside 0 to 1`);
  return number;
}

/** A material library must be a file next to the OBJ: no folder, no way up, not the folder itself. */
function readPlainFileName(name, error) {
  if (name === '.' || name.includes('/') || name.includes('\\') || name.includes('..') || CONTROL_CHARACTER_PATTERN.test(name)) {
    throw error(`material library ${JSON.stringify(name)} is not a plain file name`);
  }
  return name;
}

// ---------------------------------------------------------------------------------------------
// Faces

/**
 * One face corner: 0-based position index and normal index (or null). The texture coordinate index is checked and
 * dropped. `counts` are the list lengths read so far, which negative indices count back from.
 */
function readCorner(value, counts, error) {
  const match = CORNER_PATTERN.exec(value);
  if (match === null) throw error(`face corner "${value}" is not of the form v, v/vt, v//vn or v/vt/vn`);
  const [, position, textureShort, textureLong, normal] = match;
  const textureCoordinate = textureShort ?? textureLong;
  if (textureCoordinate !== undefined) resolveIndex(textureCoordinate, counts.textureCoordinates, 'texture coordinate', error);
  return {
    position: resolveIndex(position, counts.positions, 'position', error),
    normal: normal === undefined ? null : resolveIndex(normal, counts.normals, 'normal', error),
  };
}

/** 1-based index, or a negative index that counts back from the last element read so far; returns it 0-based. */
function resolveIndex(text, count, what, error) {
  const index = Number(text);
  if (index === 0) throw error(`${what} index 0: indices start at 1`);
  const resolved = index > 0 ? index - 1 : count + index;
  if (resolved < 0 || resolved >= count) throw error(`${what} index ${text} is outside the ${count} read so far`);
  return resolved;
}

function hasZeroArea(positions, [a, b, c]) {
  const ux = positions[b * 3] - positions[a * 3];
  const uy = positions[b * 3 + 1] - positions[a * 3 + 1];
  const uz = positions[b * 3 + 2] - positions[a * 3 + 2];
  const vx = positions[c * 3] - positions[a * 3];
  const vy = positions[c * 3 + 1] - positions[a * 3 + 1];
  const vz = positions[c * 3 + 2] - positions[a * 3 + 2];
  return uy * vz - uz * vy === 0 && uz * vx - ux * vz === 0 && ux * vy - uy * vx === 0;
}
