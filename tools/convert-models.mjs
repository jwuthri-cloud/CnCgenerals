// Converts downloaded models to the GLB files that the game ships (docs/spike/asset-spec.md, sections 11.3, 12.3 and
// 14.2). The recipes in assets/conversions.json say which source file makes which GLB, with the SHA-256 of every source,
// and the ledger fields. A recipe has one of three forms: an OBJ model split into parts (a turret that turns), a
// skinned GLB soldier that gets the project's own clips and weapon (tools/lib/soldier-rig.mjs), or a GLB copied with
// only its base colour textures, halved down to a size limit. The sources are
// untrusted data: they are checked against their hashes before they are parsed, and never run. The tool never
// downloads: a missing source is an error that says where to get it.
// The same inputs give byte-identical files.
// Usage: node tools/convert-models.mjs [--check] [--only <id>[,<id>...]] [--recipes <file>] [--incoming <dir>] [--assets <dir>]

import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { basename, dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
import { createGlbWriter } from './lib/glb-writer.mjs';
import { writeGltfAsset } from './lib/gltf-asset-writer.mjs';
import { readLedgerFile, updateLedgerFile } from './lib/ledger-file.mjs';
import { parseMtl, parseObj } from './lib/obj-reader.mjs';
import { decodePng, encodePng } from './lib/png.mjs';
import { SOLDIER_KINDS, buildSoldier, weaponParts } from './lib/soldier-rig.mjs';
import { nodeWorldMatrices, parseGlb } from '../src/assets/gltf/index.ts';
import { AssetDataError, parseLedger } from '../src/render/assets/manifest.ts';

const projectRoot = join(dirname(fileURLToPath(import.meta.url)), '..');
const GENERATOR = 'tools/convert-models.mjs';
const LOG_PREFIX = 'convert-models';

// ---------------------------------------------------------------------------------------------
// Recipes

const ROOT_KEYS = ['conversions'];
const CONVERSION_KEYS = ['id', 'source', 'output', 'parts', 'ledger'];
const SOURCE_KEYS = ['obj', 'objSha256', 'mtlSha256', 'archive', 'archiveSha256'];
const SOLDIER_CONVERSION_KEYS = ['id', 'source', 'output', 'soldier', 'ledger'];
const SOLDIER_SOURCE_KEYS = ['glb', 'glbSha256', 'page'];
/** The copy form (section 14.2) has the soldier form's source keys. */
const COPY_CONVERSION_KEYS = ['id', 'source', 'output', 'maxTextureSize', 'ledger'];
/** Keys that a copy recipe may leave out. */
const COPY_OPTIONAL_KEYS = ['dropMeshes', 'weapon', 'keepNormalMaps'];
const WEAPON_KEYS = ['kind', 'joint', 'origin', 'turns'];
const TURN_AXES = ['x', 'y', 'z'];
const MAX_TEXTURE_SIZE_LIMIT = 4096;
const PART_KEYS = ['name', 'pivot', 'boxes'];
const BOX_KEYS = ['min', 'max'];
/** The ledger fields that a recipe gives; id, file and sha256 come from the conversion itself. */
const RECIPE_LEDGER_KEYS = ['title', 'author', 'source', 'licence', 'licenceUrl', 'downloaded', 'changes'];

const SHA256_PATTERN = /^[0-9a-f]{64}$/;
/** The source path starts with the folder of its download and the "extracted" folder that holds the archive's files. */
const SOURCE_PATTERN = /^([^/]+)\/extracted\/.+$/;
/** A downloaded GLB file lies in the folder of its download. */
const GLB_SOURCE_PATTERN = /^[^/]+\/(?:[^/]+\/)*[^/]+\.glb$/;
const URL_PATTERN = /^https?:\/\//;
const OUTPUT_PATTERN = /^models\/([^/]+)\/[^/]+\.glb$/;
/** Control characters (U+0000 to U+001F and U+007F), which no path may hold. */
const CONTROL_CHARACTER_PATTERN = /[\u0000-\u001f\u007f]/;
const EXTRACTED_FOLDER = 'extracted';
/** Name of the root node. "body" is the name the reader gives the rest of the model when it separates parts. */
const BODY_NODE = 'Body';
const RESERVED_PART_NAMES = new Set([BODY_NODE, 'body']);
/** A sha256 that only stands in for the GLB's hash while the recipe's ledger fields are checked. */
const PLACEHOLDER_SHA256 = '0'.repeat(64);
const LEDGER_PROBLEM_PREFIX = 'ledger.json: assets[0].';

function isObject(value) {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

/** Checks that `value` is an object with exactly `keys`, and maybe `optional` keys. Returns it, or null after adding its problems. */
function readObject(value, path, keys, problems, optional = []) {
  if (!isObject(value)) {
    problems.push(`${path}: must be an object, got ${JSON.stringify(value)}`);
    return null;
  }
  let complete = true;
  for (const key of Object.keys(value)) {
    if (!keys.includes(key) && !optional.includes(key)) problems.push(`${path}.${key}: unknown key`);
  }
  for (const key of keys) {
    if (!Object.hasOwn(value, key)) {
      problems.push(`${path}.${key}: missing`);
      complete = false;
    }
  }
  return complete ? value : null;
}

function readString(object, key, path, problems) {
  const value = object[key];
  if (typeof value !== 'string' || value === '') {
    problems.push(`${path}.${key}: must be a non-empty string, got ${JSON.stringify(value)}`);
    return null;
  }
  return value;
}

function readSha256(object, key, path, problems) {
  const value = readString(object, key, path, problems);
  if (value !== null && !SHA256_PATTERN.test(value)) problems.push(`${path}.${key}: must be 64 lowercase hex digits, got ${JSON.stringify(value)}`);
  return value;
}

/** A path below a folder: it may not climb out of it, start at the root or hold a control character. */
function readRelativePath(object, key, path, problems) {
  const value = readString(object, key, path, problems);
  if (value === null) return null;
  if (value.includes('..') || value.includes('\\') || value.startsWith('/') || CONTROL_CHARACTER_PATTERN.test(value)) {
    problems.push(`${path}.${key}: must be a relative path without "..", "\\", a leading "/" or a control character, got ${JSON.stringify(value)}`);
    return null;
  }
  return value;
}

function readVector(value, path, problems) {
  if (!Array.isArray(value) || value.length !== 3 || !value.every((n) => typeof n === 'number' && Number.isFinite(n))) {
    problems.push(`${path}: must be three finite numbers, got ${JSON.stringify(value)}`);
    return null;
  }
  return value;
}

function readArray(object, key, path, problems) {
  const value = object[key];
  if (!Array.isArray(value)) {
    problems.push(`${path}.${key}: must be an array, got ${JSON.stringify(value)}`);
    return null;
  }
  return value;
}

function readSource(value, path, problems) {
  const source = readObject(value, path, SOURCE_KEYS, problems);
  if (source === null) return;
  const obj = readRelativePath(source, 'obj', path, problems);
  if (obj !== null && !SOURCE_PATTERN.test(obj)) {
    problems.push(`${path}.obj: must be <download folder>/${EXTRACTED_FOLDER}/<path in the archive>, got ${JSON.stringify(obj)}`);
  }
  readSha256(source, 'objSha256', path, problems);
  readSha256(source, 'mtlSha256', path, problems);
  const archive = readString(source, 'archive', path, problems);
  if (archive !== null && !URL_PATTERN.test(archive)) problems.push(`${path}.archive: must be an http(s) URL, got ${JSON.stringify(archive)}`);
  readSha256(source, 'archiveSha256', path, problems);
}

function readSoldierSource(value, path, problems) {
  const source = readObject(value, path, SOLDIER_SOURCE_KEYS, problems);
  if (source === null) return;
  const glb = readRelativePath(source, 'glb', path, problems);
  if (glb !== null && !GLB_SOURCE_PATTERN.test(glb)) problems.push(`${path}.glb: must be <download folder>/<file>.glb, got ${JSON.stringify(glb)}`);
  readSha256(source, 'glbSha256', path, problems);
  const page = readString(source, 'page', path, problems);
  if (page !== null && !URL_PATTERN.test(page)) problems.push(`${path}.page: must be an http(s) URL, got ${JSON.stringify(page)}`);
}

/** A recipe of the soldier form (section 12.3) has `soldier`; every other recipe has the OBJ form (section 11.3). */
function isSoldierRecipe(conversion) {
  return Object.hasOwn(conversion, 'soldier');
}

/** A recipe of the copy form (section 14.2) has `maxTextureSize`. */
function isCopyRecipe(conversion) {
  return Object.hasOwn(conversion, 'maxTextureSize');
}

/** True after adding a problem when a recipe holds keys of two forms. */
function mixesForms(conversion, path, problems) {
  const source = isObject(conversion.source) ? conversion.source : {};
  const objKeys = [
    ...(Object.hasOwn(conversion, 'parts') ? ['parts'] : []),
    ...SOURCE_KEYS.filter((key) => Object.hasOwn(source, key)).map((key) => `source.${key}`),
  ];
  const glbSourceKeys = SOLDIER_SOURCE_KEYS.filter((key) => Object.hasOwn(source, key)).map((key) => `source.${key}`);
  const soldierKeys = Object.hasOwn(conversion, 'soldier') ? ['soldier'] : [];
  const copyKeys = Object.hasOwn(conversion, 'maxTextureSize') ? ['maxTextureSize'] : [];
  if (soldierKeys.length > 0 && copyKeys.length > 0) {
    problems.push(`${path}: mixes the soldier form (soldier) and the copy form (maxTextureSize); a recipe has one form`);
    return true;
  }
  const glbKeys = [...soldierKeys, ...copyKeys, ...glbSourceKeys];
  if (objKeys.length === 0 || glbKeys.length === 0) return false;
  const form = copyKeys.length > 0 ? 'copy' : 'soldier';
  problems.push(`${path}: mixes the OBJ form (${objKeys.join(', ')}) and the ${form} form (${glbKeys.join(', ')}); a recipe has one form`);
  return true;
}

/** The weapon of a copy recipe (section 15.2): kind, joint name, origin in model space and turns. */
function readWeapon(value, path, problems) {
  const weapon = readObject(value, path, WEAPON_KEYS, problems);
  if (weapon === null) return;
  if (!SOLDIER_KINDS.includes(weapon.kind)) problems.push(`${path}.kind: must be one of ${SOLDIER_KINDS.join(', ')}, got ${JSON.stringify(weapon.kind)}`);
  readString(weapon, 'joint', path, problems);
  readVector(weapon.origin, `${path}.origin`, problems);
  const turns = readArray(weapon, 'turns', path, problems);
  (turns ?? []).forEach((turn, index) => {
    if (!Array.isArray(turn) || turn.length !== 2 || !TURN_AXES.includes(turn[0]) || typeof turn[1] !== 'number' || !Number.isFinite(turn[1])) {
      problems.push(`${path}.turns[${index}]: must be [axis, degrees] with axis x, y or z, got ${JSON.stringify(turn)}`);
    }
  });
}

/** The keys of the copy form besides its source: maxTextureSize, and dropMeshes when it is there. */
function readCopyOptions(conversion, path, problems) {
  const value = conversion.maxTextureSize;
  if (!Number.isInteger(value) || value < 1 || value > MAX_TEXTURE_SIZE_LIMIT) {
    problems.push(`${path}.maxTextureSize: must be an integer from 1 to ${MAX_TEXTURE_SIZE_LIMIT}, got ${JSON.stringify(value)}`);
  }
  if (Object.hasOwn(conversion, 'weapon')) readWeapon(conversion.weapon, `${path}.weapon`, problems);
  if (Object.hasOwn(conversion, 'keepNormalMaps') && conversion.keepNormalMaps !== true) {
    problems.push(`${path}.keepNormalMaps: must be true, or be left out, got ${JSON.stringify(conversion.keepNormalMaps)}`);
  }
  if (!Object.hasOwn(conversion, 'dropMeshes')) return;
  const names = readArray(conversion, 'dropMeshes', path, problems);
  if (names === null) return;
  if (names.length === 0) problems.push(`${path}.dropMeshes: must hold at least one mesh name, or be left out`);
  names.forEach((name, index) => {
    if (typeof name !== 'string' || name === '') problems.push(`${path}.dropMeshes[${index}]: must be a non-empty string, got ${JSON.stringify(name)}`);
    else if (names.indexOf(name) !== index) problems.push(`${path}.dropMeshes[${index}]: "${name}" appears twice`);
  });
}

function readBox(value, path, problems) {
  const box = readObject(value, path, BOX_KEYS, problems);
  if (box === null) return;
  const min = readVector(box.min, `${path}.min`, problems);
  const max = readVector(box.max, `${path}.max`, problems);
  if (min !== null && max !== null && min.some((low, axis) => low > max[axis])) {
    problems.push(`${path}: min ${JSON.stringify(min)} is above max ${JSON.stringify(max)} on an axis`);
  }
}

function readPart(value, path, problems) {
  const part = readObject(value, path, PART_KEYS, problems);
  if (part === null) return null;
  const name = readString(part, 'name', path, problems);
  if (name !== null && RESERVED_PART_NAMES.has(name)) {
    problems.push(`${path}.name: "${name}" is reserved for the rest of the model`);
  }
  readVector(part.pivot, `${path}.pivot`, problems);
  const boxes = readArray(part, 'boxes', path, problems);
  if (boxes !== null && boxes.length === 0) problems.push(`${path}.boxes: must hold at least one box`);
  boxes?.forEach((box, index) => readBox(box, `${path}.boxes[${index}]`, problems));
  return name;
}

/** The ledger entry that a conversion gives, for a GLB with hash `sha256`. */
function ledgerEntry(conversion, sha256) {
  return { id: conversion.id, file: conversion.output, sha256, ...conversion.ledger };
}

function readParts(conversion, path, problems) {
  const parts = readArray(conversion, 'parts', path, problems);
  const names = (parts ?? []).map((part, index) => readPart(part, `${path}.parts[${index}]`, problems));
  names.forEach((name, index) => {
    if (name !== null && names.indexOf(name) !== index) problems.push(`${path}.parts[${index}].name: "${name}" appears twice`);
  });
}

function readSoldierKind(conversion, path, problems) {
  if (!SOLDIER_KINDS.includes(conversion.soldier)) {
    problems.push(`${path}.soldier: must be one of ${SOLDIER_KINDS.join(', ')}, got ${JSON.stringify(conversion.soldier)}`);
  }
}

function readConversion(value, path, problems) {
  if (isObject(value) && mixesForms(value, path, problems)) return;
  const soldier = isObject(value) && isSoldierRecipe(value);
  const copy = isObject(value) && isCopyRecipe(value);
  const keys = soldier ? SOLDIER_CONVERSION_KEYS : copy ? COPY_CONVERSION_KEYS : CONVERSION_KEYS;
  const conversion = readObject(value, path, keys, problems, copy ? COPY_OPTIONAL_KEYS : []);
  if (conversion === null) return;
  const before = problems.length;
  const id = readString(conversion, 'id', path, problems);
  (soldier || copy ? readSoldierSource : readSource)(conversion.source, `${path}.source`, problems);
  const output = readRelativePath(conversion, 'output', path, problems);
  if (output !== null && id !== null && OUTPUT_PATTERN.exec(output)?.[1] !== id) {
    problems.push(`${path}.output: must be models/${id}/<name>.glb, got ${JSON.stringify(output)}`);
  }
  (soldier ? readSoldierKind : copy ? readCopyOptions : readParts)(conversion, path, problems);
  const ledger = readObject(conversion.ledger, `${path}.ledger`, RECIPE_LEDGER_KEYS, problems);
  if (ledger === null || problems.length > before) return;
  // The page's ledger rules (licence list, the fields a third-party licence needs) apply to the entry it will become.
  try {
    parseLedger({ assets: [ledgerEntry(conversion, PLACEHOLDER_SHA256)] });
  } catch (error) {
    if (!(error instanceof AssetDataError)) throw error;
    for (const problem of error.problems) {
      const field = problem.startsWith(LEDGER_PROBLEM_PREFIX) ? problem.slice(LEDGER_PROBLEM_PREFIX.length) : problem;
      problems.push(`${path}: its ledger entry is not valid: ${field}`);
    }
  }
}

/** Validates the recipe file. Throws one line per problem, each with the path of the bad value. */
function parseRecipes(json, fileName) {
  const problems = [];
  const root = readObject(json, '(root)', ROOT_KEYS, problems);
  const list = root === null ? null : readArray(root, 'conversions', '(root)', problems);
  if (list !== null && list.length === 0) problems.push('(root).conversions: must hold at least one conversion');
  (list ?? []).forEach((conversion, index) => readConversion(conversion, `conversions[${index}]`, problems));
  const ids = (list ?? []).map((conversion) => (isObject(conversion) ? conversion.id : undefined));
  ids.forEach((id, index) => {
    if (typeof id === 'string' && ids.indexOf(id) !== index) problems.push(`conversions[${index}].id: "${id}" appears twice`);
  });
  if (problems.length > 0) throw new Error(problems.map((problem) => `${fileName}: ${problem}`).join('\n'));
  return list;
}

// ---------------------------------------------------------------------------------------------
// Sources

function sha256(bytes) {
  return createHash('sha256').update(bytes).digest('hex');
}

/** Reads a source file and checks its hash before anything parses it; `missing` is the error when it is not there. */
function readHashedFile(path, expectedSha256, missing) {
  if (!existsSync(path)) throw new Error(missing);
  const bytes = withFile(path, () => readFileSync(path));
  const actual = sha256(bytes);
  if (actual !== expectedSha256) throw new Error(`${path}: SHA-256 is ${actual}, the recipe expects ${expectedSha256}`);
  return bytes;
}

/** Reads a source text file of an OBJ recipe and checks its hash before anything parses it. */
function readCheckedSource(path, expectedSha256, conversion, incomingDir) {
  const download = conversion.source.obj.split('/')[0];
  const bytes = readHashedFile(
    path,
    expectedSha256,
    `source file ${path} not found. It comes from ${conversion.source.archive} (SHA-256 ${conversion.source.archiveSha256}): ` +
      `download that archive and extract its files into ${join(incomingDir, download, EXTRACTED_FOLDER)}. This tool never downloads.`,
  );
  try {
    return new TextDecoder('utf-8', { fatal: true }).decode(bytes);
  } catch {
    throw new Error(`${path}: not valid UTF-8 text`);
  }
}

function withFile(path, read) {
  try {
    return read();
  } catch (error) {
    throw new Error(`${path}: ${error instanceof Error ? error.message : String(error)}`);
  }
}

/** The parsed OBJ and its one MTL, both checked against the recipe's hashes. */
function readSources(conversion, incomingDir) {
  const objPath = join(incomingDir, conversion.source.obj);
  const objText = readCheckedSource(objPath, conversion.source.objSha256, conversion, incomingDir);
  const obj = withFile(objPath, () => parseObj(objText));
  if (obj.materialLibraries.length !== 1) {
    throw new Error(`${objPath}: needs exactly one "mtllib" line, found ${obj.materialLibraries.length}`);
  }
  const mtlPath = join(dirname(objPath), obj.materialLibraries[0]);
  const mtlText = readCheckedSource(mtlPath, conversion.source.mtlSha256, conversion, incomingDir);
  const materials = withFile(mtlPath, () => parseMtl(mtlText));
  return { obj, materials, mtlPath };
}

// ---------------------------------------------------------------------------------------------
// Pieces and parts

/**
 * Splits the triangles into pieces: two triangles belong to one piece when they share a position index, directly or
 * through other triangles. Pieces are numbered in the order of their first triangle.
 */
function findPieces(obj) {
  const root = new Int32Array(obj.positions.length / 3).map((_, index) => index);
  const find = (index) => {
    while (root[index] !== index) {
      root[index] = root[root[index]];
      index = root[index];
    }
    return index;
  };
  for (const { positions } of obj.triangles) {
    const first = find(positions[0]);
    for (const position of [positions[1], positions[2]]) root[find(position)] = first;
  }
  const pieceOfRoot = new Map();
  const pieces = [];
  const pieceOfTriangle = obj.triangles.map(({ positions }) => {
    const pieceRoot = find(positions[0]);
    let piece = pieceOfRoot.get(pieceRoot);
    if (piece === undefined) {
      piece = pieces.length;
      pieceOfRoot.set(pieceRoot, piece);
      pieces.push({ min: [Infinity, Infinity, Infinity], max: [-Infinity, -Infinity, -Infinity] });
    }
    for (const position of positions) {
      for (let axis = 0; axis < 3; axis++) {
        const value = obj.positions[position * 3 + axis];
        pieces[piece].min[axis] = Math.min(pieces[piece].min[axis], value);
        pieces[piece].max[axis] = Math.max(pieces[piece].max[axis], value);
      }
    }
    return piece;
  });
  return { pieces, pieceOfTriangle };
}

function insideBox(point, box) {
  return point.every((value, axis) => value >= box.min[axis] && value <= box.max[axis]);
}

/**
 * Part of every piece: 0 for the body, k + 1 for parts[k]. A piece belongs to a part when the centre of its bounding
 * box lies inside one of the part's boxes (borders count).
 */
function assignPieces(pieces, parts) {
  const problems = [];
  const partOfPiece = pieces.map(({ min, max }, piece) => {
    const centre = min.map((low, axis) => (low + max[axis]) / 2);
    const matches = parts.flatMap((part, index) => (part.boxes.some((box) => insideBox(centre, box)) ? [index] : []));
    if (matches.length > 1) {
      problems.push(`piece ${piece} (centre ${JSON.stringify(centre)}) lies inside boxes of the parts ${matches.map((index) => `"${parts[index].name}"`).join(' and ')}`);
    }
    return matches.length === 1 ? matches[0] + 1 : 0;
  });
  if (problems.length > 0) throw new Error(problems.join('\n'));
  parts.forEach((part, index) => {
    if (!partOfPiece.includes(index + 1)) problems.push(`part "${part.name}" has no piece: no piece's centre lies inside its boxes`);
  });
  if (problems.length > 0) throw new Error(problems.join('\n'));
  return partOfPiece;
}

// ---------------------------------------------------------------------------------------------
// Geometry

function unitVector(x, y, z) {
  const length = Math.hypot(x, y, z);
  return [x / length, y / length, z / length];
}

function faceNormal(positions, [a, b, c]) {
  const u = [0, 1, 2].map((axis) => positions[b * 3 + axis] - positions[a * 3 + axis]);
  const v = [0, 1, 2].map((axis) => positions[c * 3 + axis] - positions[a * 3 + axis]);
  return unitVector(u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]);
}

/**
 * The primitives of one mesh: one per material, in MTL order (`materialIndex`). Positions are relative to `pivot`.
 * Corners with the same position index and the same normal are one vertex. The GLB stores both as 32-bit floats, so
 * a value that is not finite there, or a normal of length 0, is an error that names the OBJ vertex.
 */
function buildPrimitives(obj, triangles, materialIndex, pivot) {
  const byMaterial = new Map();
  for (const triangle of triangles) {
    let data = byMaterial.get(triangle.material);
    if (data === undefined) {
      data = { vertexOf: new Map(), positions: [], normals: [], indices: [] };
      byMaterial.set(triangle.material, data);
    }
    const flat = triangle.normals.includes(null) ? faceNormal(obj.positions, triangle.positions) : null;
    for (let corner = 0; corner < 3; corner++) {
      const position = triangle.positions[corner];
      const normalIndex = triangle.normals[corner];
      const normal =
        normalIndex === null
          ? flat
          : unitVector(obj.normals[normalIndex * 3], obj.normals[normalIndex * 3 + 1], obj.normals[normalIndex * 3 + 2]);
      const stored = normal.map(Math.fround);
      const key = `${position} ${stored.join(' ')}`;
      let vertex = data.vertexOf.get(key);
      if (vertex === undefined) {
        vertex = data.positions.length / 3;
        data.vertexOf.set(key, vertex);
        const relative = [0, 1, 2].map((axis) => obj.positions[position * 3 + axis] - pivot[axis]);
        if (!relative.every((value) => Number.isFinite(Math.fround(value)))) {
          throw new Error(`OBJ vertex ${position + 1}: its position relative to the pivot ${JSON.stringify(relative)} is outside the range of a 32-bit float`);
        }
        if (!stored.every(Number.isFinite) || stored.every((value) => value === 0)) {
          throw new Error(`OBJ vertex ${position + 1}: its normal ${JSON.stringify(normal)} is not a finite unit vector as 32-bit floats`);
        }
        data.positions.push(...relative);
        data.normals.push(...stored);
      }
      data.indices.push(vertex);
    }
  }
  return [...byMaterial].sort(([a], [b]) => materialIndex.get(a) - materialIndex.get(b)).map(([name, data]) => ({ material: materialIndex.get(name), ...data }));
}

/** Largest vertex count that 16-bit indices can address. */
const MAX_16_BIT_VERTICES = 0xffff;

function writeMesh(writer, name, primitives) {
  return {
    name,
    primitives: primitives.map((primitive) => {
      const vertices = primitive.positions.length / 3;
      const IndexArray = vertices <= MAX_16_BIT_VERTICES ? Uint16Array : Uint32Array;
      return {
        attributes: {
          POSITION: writer.accessor(new Float32Array(primitive.positions), 'VEC3', { target: 'vertex', bounds: true }),
          NORMAL: writer.accessor(new Float32Array(primitive.normals), 'VEC3', { target: 'vertex' }),
        },
        indices: writer.accessor(new IndexArray(primitive.indices), 'SCALAR', { target: 'index' }),
        material: primitive.material,
        mode: 4,
      };
    }),
  };
}

/** Materials that a triangle uses, in MTL order; a face without a material or with an undefined one is an error. */
function usedMaterials(obj, materials, mtlPath) {
  const used = new Set();
  obj.triangles.forEach(({ material }, index) => {
    if (material === null) throw new Error(`triangle ${index} has no material: a face comes before the first "usemtl" line`);
    used.add(material);
  });
  const defined = new Set(materials.map(({ name }) => name));
  for (const name of used) {
    if (!defined.has(name)) throw new Error(`material "${name}" is used by a face but ${mtlPath} does not define it`);
  }
  return materials.filter(({ name }) => used.has(name));
}

function copyrightOf(conversion) {
  return `${conversion.ledger.author}, ${conversion.ledger.licence}`;
}

/** Converts one recipe of the OBJ form: the GLB bytes and what the summary line reports. */
function convertObj(conversion, incomingDir) {
  const { obj, materials, mtlPath } = readSources(conversion, incomingDir);
  const used = usedMaterials(obj, materials, mtlPath);
  const materialIndex = new Map(used.map(({ name }, index) => [name, index]));
  const { pieces, pieceOfTriangle } = findPieces(obj);
  const partOfPiece = assignPieces(pieces, conversion.parts);

  const groups = [{ name: BODY_NODE, pivot: [0, 0, 0] }, ...conversion.parts].map((part) => ({ part, triangles: [], pieces: 0 }));
  partOfPiece.forEach((part) => groups[part].pieces++);
  obj.triangles.forEach((triangle, index) => groups[partOfPiece[pieceOfTriangle[index]]].triangles.push(triangle));

  const writer = createGlbWriter();
  const meshes = [];
  const nodes = groups.map(({ part, triangles }, index) => {
    const node = index === 0 ? { name: BODY_NODE } : { name: part.name, translation: part.pivot };
    // Every part holds a piece; only the body can be empty, when the parts take every piece.
    if (triangles.length > 0) {
      node.mesh = meshes.length;
      meshes.push(writeMesh(writer, part.name, buildPrimitives(obj, triangles, materialIndex, part.pivot)));
    }
    return node;
  });
  if (nodes.length > 1) nodes[0].children = nodes.slice(1).map((_, index) => index + 1);

  const bytes = writer.write({
    asset: { version: '2.0', generator: GENERATOR, copyright: copyrightOf(conversion) },
    scene: 0,
    scenes: [{ nodes: [0] }],
    nodes,
    meshes,
    materials: used.map(({ name, diffuse, alpha }) => {
      const material = { name, pbrMetallicRoughness: { baseColorFactor: [...diffuse, alpha], metallicFactor: 0, roughnessFactor: 1 } };
      if (alpha < 1) material.alphaMode = 'BLEND';
      return material;
    }),
  });

  const parts = groups.map(({ part, triangles, pieces: count }, index) => `${index === 0 ? 'body' : part.name} ${count} pieces ${triangles.length} triangles`);
  const summary =
    `${conversion.output}: ${obj.triangles.length} triangles; ${parts.join(', ')}; ${used.length} materials; ` +
    `dropped ${obj.dropped.textureCoordinates} texture coordinates and ${obj.dropped.zeroAreaTriangles} zero-area triangles; ` +
    `${bytes.length} bytes; sha256 ${sha256(bytes)}`;
  return { bytes, summary };
}

// ---------------------------------------------------------------------------------------------
// Soldiers (section 12.3): a skinned GLB that gets the project's own clips and a weapon made of boxes

/** Material factors of a weapon part: a plain, rough colour. */
const WEAPON_METALLIC = 0;
const WEAPON_ROUGHNESS = 1;
const OPAQUE = 1;
/** The glTF default alpha cutoff, which the reader also gives a material that does not set one. */
const DEFAULT_ALPHA_CUTOFF = 0.5;
const SKINNED_ATTRIBUTES = ['normals', 'joints', 'weights'];
/** Numbers per skinned vertex in JOINTS_0 and WEIGHTS_0. */
const INFLUENCES = 4;

/** Reads and parses the source GLB of a soldier or copy recipe; its hash is checked before the reader sees it. */
function loadGlbSource(conversion, incomingDir, hostNote = '') {
  const path = join(incomingDir, conversion.source.glb);
  const bytes = readHashedFile(
    path,
    conversion.source.glbSha256,
    `source file ${path} not found. Download it by hand from ${conversion.source.page} ${hostNote}` +
      `and save it as ${basename(path)} in ${dirname(path)}. This tool never downloads.`,
  );
  return { path, asset: withFile(path, () => parseGlb(new Uint8Array(bytes))) };
}

/** Reads and parses the source GLB of a soldier recipe, and checks that the conversion can take it whole. */
function loadSoldierSource(conversion, incomingDir) {
  const { path, asset } = loadGlbSource(conversion, incomingDir, '(the file host refuses command-line clients) ');
  return { asset, meshNode: checkSoldierSource(asset, path) };
}

/** The index of the one skinned mesh node. Throws, one line per problem, when the conversion would drop data. */
function checkSoldierSource(asset, path) {
  const problems = [];
  if (asset.warnings.length > 0) problems.push(`the reader dropped data (${asset.warnings.join('; ')}); the conversion would lose it without saying so`);
  if (asset.skins.length !== 1) problems.push(`needs exactly one skin, found ${asset.skins.length}`);
  const meshNodes = asset.nodes.flatMap((node, index) => (node.mesh === -1 ? [] : [index]));
  if (meshNodes.length !== 1) problems.push(`needs exactly one node with a mesh, found ${meshNodes.length}`);
  else if (asset.nodes[meshNodes[0]].skin !== 0) problems.push(`the mesh node "${asset.nodes[meshNodes[0]].name}" does not use the skin`);
  if (asset.images.length > 0) problems.push(`has ${asset.images.length} image(s); a soldier conversion writes no textures`);
  asset.meshes.forEach((mesh, m) => {
    mesh.primitives.forEach((primitive, p) => {
      const missing = SKINNED_ATTRIBUTES.filter((key) => primitive[key] === null);
      if (missing.length > 0) problems.push(`mesh ${m} "${mesh.name}" primitive ${p} has no ${missing.join(', ')}`);
      if (primitive.colors !== null) problems.push(`mesh ${m} "${mesh.name}" primitive ${p} has vertex colours, which a soldier conversion does not keep`);
    });
  });
  if (problems.length > 0) throw new Error(problems.map((problem) => `${path}: ${problem}`).join('\n'));
  return meshNodes[0];
}

/** a x b for column-major 4 x 4 matrices: 16 numbers of `a` from `aOffset` and of `b` from `bOffset`. */
function multiplyMatrices(a, aOffset, b, bOffset) {
  const out = new Array(16).fill(0);
  for (let column = 0; column < 4; column++) {
    for (let row = 0; row < 4; row++) {
      for (let k = 0; k < 4; k++) out[column * 4 + row] += a[aOffset + k * 4 + row] * b[bOffset + column * 4 + k];
    }
  }
  return out;
}

const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];

/** The inverse of an affine column-major matrix (bottom row 0, 0, 0, 1). Throws when it has no inverse. */
function invertAffine(matrix, what) {
  const columns = [0, 4, 8].map((offset) => matrix.slice(offset, offset + 3));
  const rows = [cross(columns[1], columns[2]), cross(columns[2], columns[0]), cross(columns[0], columns[1])];
  const determinant = dot(columns[0], rows[0]);
  if (!(Math.abs(determinant) > 0) || !Number.isFinite(determinant)) throw new Error(`${what} has no inverse (determinant ${determinant})`);
  const inverse = rows.map((row) => row.map((value) => value / determinant));
  const translation = matrix.slice(12, 15);
  const out = new Array(16).fill(0);
  for (let column = 0; column < 3; column++) {
    for (let row = 0; row < 3; row++) out[column * 4 + row] = inverse[row][column];
  }
  for (let row = 0; row < 3; row++) out[12 + row] = -dot(inverse[row], translation);
  out[15] = 1;
  return out;
}

function weaponMaterial(part) {
  return {
    name: part.name,
    baseColor: [...part.color, OPAQUE],
    baseColorImage: -1,
    metallic: WEAPON_METALLIC,
    roughness: WEAPON_ROUGHNESS,
    normalImage: -1,
    emissive: [0, 0, 0],
    emissiveImage: -1,
    alphaMode: 'OPAQUE',
    alphaCutoff: DEFAULT_ALPHA_CUTOFF,
    doubleSided: false,
  };
}

/**
 * The weapon parts as skinned primitives that are rigid to the weapon joint. buildSoldier gives them in model space
 * for the rest pose; skinning gives p = W_rest(joint) x inverseBind(joint) x p_mesh, so the primitive holds
 * p_mesh = inverse(W_rest(joint) x inverseBind(joint)) x p. Normals take the inverse transpose of that matrix (for a
 * turn with an even scale, as in the soldier file, this is the same turn) and are scaled to length 1.
 */
function weaponPrimitives(asset, weapon, firstMaterial) {
  const skin = asset.skins[0];
  const jointName = asset.nodes[weapon.joint].name;
  const jointNumber = skin.joints.indexOf(weapon.joint);
  if (jointNumber < 0) throw new Error(`the weapon joint "${jointName}" (node ${weapon.joint}) is not in the skin's joint list`);
  const bindToModel = multiplyMatrices(nodeWorldMatrices(asset), weapon.joint * 16, skin.inverseBindMatrices, jointNumber * 16);
  const modelToBind = invertAffine(bindToModel, `the rest matrix of the weapon joint "${jointName}" times its inverse bind matrix`);
  const bindColumns = [0, 4, 8].map((offset) => bindToModel.slice(offset, offset + 3));
  return weapon.parts.map((part, index) => {
    const vertices = part.positions.length / 3;
    const positions = new Float32Array(part.positions.length);
    const normals = new Float32Array(part.normals.length);
    for (let v = 0; v < vertices; v++) {
      const p = part.positions.slice(v * 3, v * 3 + 3);
      for (let axis = 0; axis < 3; axis++) {
        positions[v * 3 + axis] = modelToBind[axis] * p[0] + modelToBind[4 + axis] * p[1] + modelToBind[8 + axis] * p[2] + modelToBind[12 + axis];
      }
      const n = part.normals.slice(v * 3, v * 3 + 3);
      const turned = bindColumns.map((column) => dot(column, n));
      const length = Math.hypot(...turned);
      for (let axis = 0; axis < 3; axis++) normals[v * 3 + axis] = turned[axis] / length;
    }
    return {
      material: firstMaterial + index,
      positions,
      normals,
      uvs: null,
      colors: null,
      joints: Uint16Array.from({ length: vertices * INFLUENCES }, (_, i) => (i % INFLUENCES === 0 ? jointNumber : 0)),
      weights: Float32Array.from({ length: vertices * INFLUENCES }, (_, i) => (i % INFLUENCES === 0 ? 1 : 0)),
      indices: Uint32Array.from(part.indices),
    };
  });
}

const triangleCount = (primitives) => primitives.reduce((sum, primitive) => sum + primitive.indices.length / 3, 0);

/** Converts one recipe of the soldier form: the GLB bytes and what the summary line reports. */
function convertSoldier(conversion, incomingDir) {
  const { asset, meshNode } = loadSoldierSource(conversion, incomingDir);
  const soldier = buildSoldier(asset, conversion.soldier);
  const weapon = weaponPrimitives(asset, soldier.weapon, asset.materials.length);
  const meshIndex = asset.nodes[meshNode].mesh;
  // Texture coordinates are dropped: the model has no texture.
  const sourcePrimitives = asset.meshes.flatMap((mesh) => mesh.primitives);
  const droppedUvVertices = sourcePrimitives.reduce((sum, primitive) => sum + (primitive.uvs === null ? 0 : primitive.positions.length / 3), 0);
  const meshes = asset.meshes.map((mesh, index) => {
    const primitives = mesh.primitives.map((primitive) => ({ ...primitive, uvs: null }));
    return { name: mesh.name, primitives: index === meshIndex ? [...primitives, ...weapon] : primitives };
  });
  const materials = [...asset.materials, ...soldier.weapon.parts.map(weaponMaterial)];
  // The source's own animations are not written: only the project's clips.
  const bytes = writeGltfAsset({ ...asset, meshes, materials, animations: soldier.animations }, { generator: GENERATOR, copyright: copyrightOf(conversion) });

  const bodyTriangles = triangleCount(asset.meshes[meshIndex].primitives);
  const weaponTriangles = triangleCount(weapon);
  const droppedAnimations = asset.animations.length === 0 ? 'none' : asset.animations.map(({ name }) => JSON.stringify(name)).join(', ');
  const summary =
    `${conversion.output}: ${bodyTriangles + weaponTriangles} triangles (body ${bodyTriangles}, ${conversion.soldier} ${weaponTriangles} ` +
    `on joint "${asset.nodes[soldier.weapon.joint].name}"); ${materials.length} materials; ${asset.skins[0].joints.length} joints; ` +
    `dropped the texture coordinates of ${droppedUvVertices} vertices and the source's animations: ${droppedAnimations}; ` +
    `clips ${soldier.report.join('; ')}; ${bytes.length} bytes; sha256 ${sha256(bytes)}`;
  return { bytes, summary };
}

// ---------------------------------------------------------------------------------------------
// Copies (section 14.2): a GLB with only its base colour textures, each halved until it fits maxTextureSize

/** Width and height of a PNG (IHDR) or JPEG (first start-of-frame marker) file; null when they cannot be found. */
function imageSize(image) {
  const bytes = image.bytes;
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  if (image.mimeType === 'image/png') return bytes.length >= 24 ? { width: view.getUint32(16), height: view.getUint32(20) } : null;
  let offset = 2;
  while (offset + 9 <= bytes.length && bytes[offset] === 0xff) {
    const marker = bytes[offset + 1];
    // SOF0 to SOF15 without DHT (C4), JPG (C8) and DAC (CC) hold the frame size.
    if (marker >= 0xc0 && marker <= 0xcf && marker !== 0xc4 && marker !== 0xc8 && marker !== 0xcc) {
      return { width: view.getUint16(offset + 7), height: view.getUint16(offset + 5) };
    }
    offset += 2 + view.getUint16(offset + 2);
  }
  return null;
}

/** Half the width and height: each new pixel is the rounded mean of 2 x 2 old ones, per channel (sRGB values). */
function halve({ width, height, channels, data }) {
  const half = { width: width / 2, height: height / 2, channels, data: new Uint8Array((width / 2) * (height / 2) * channels) };
  for (let y = 0; y < half.height; y++) {
    for (let x = 0; x < half.width; x++) {
      for (let c = 0; c < channels; c++) {
        const at = (dy, dx) => data[((2 * y + dy) * width + 2 * x + dx) * channels + c];
        half.data[(y * half.width + x) * channels + c] = (at(0, 0) + at(0, 1) + at(1, 0) + at(1, 1) + 2) >> 2;
      }
    }
  }
  return half;
}

/** The image as it is when it fits `limit`, else halved until it fits and stored as a PNG; `what` names it in errors. */
function fitImage(image, limit, what) {
  const size = imageSize(image);
  if (size === null) throw new Error(`${what}: cannot read its width and height`);
  if (size.width <= limit && size.height <= limit) return { image, from: size, to: size };
  if (image.mimeType !== 'image/png') throw new Error(`${what}: ${size.width} x ${size.height} ${image.mimeType} is above maxTextureSize ${limit}, and only a PNG can be halved`);
  let pixels;
  try {
    pixels = decodePng(image.bytes);
  } catch (error) {
    throw new Error(`${what}: ${size.width} x ${size.height} is above maxTextureSize ${limit}, and it cannot be halved: ${error instanceof Error ? error.message : String(error)}`);
  }
  while (pixels.width > limit || pixels.height > limit) {
    if (pixels.width % 2 !== 0 || pixels.height % 2 !== 0) throw new Error(`${what}: ${pixels.width} x ${pixels.height} has an odd side and cannot be halved`);
    pixels = halve(pixels);
  }
  return { image: { name: image.name, mimeType: 'image/png', bytes: encodePng(pixels) }, from: size, to: { width: pixels.width, height: pixels.height } };
}

/**
 * The asset without the meshes named in `names`: each name must match exactly one mesh; the nodes that showed it keep
 * their place in the tree without a mesh or a skin; the other meshes are numbered again.
 */
function dropMeshes(asset, names, path) {
  const problems = [];
  const dropped = new Set();
  for (const name of names) {
    const matches = asset.meshes.flatMap((mesh, index) => (mesh.name === name ? [index] : []));
    if (matches.length !== 1) problems.push(`dropMeshes: "${name}" matches ${matches.length} meshes, it must match exactly one`);
    else dropped.add(matches[0]);
  }
  if (problems.length > 0) throw new Error(problems.map((problem) => `${path}: ${problem}`).join('\n'));
  const newIndex = new Map();
  const meshes = asset.meshes.filter((_, index) => {
    if (dropped.has(index)) return false;
    newIndex.set(index, newIndex.size);
    return true;
  });
  const nodes = asset.nodes.map((node) => {
    if (node.mesh === -1) return node;
    return dropped.has(node.mesh) ? { ...node, mesh: -1, skin: -1 } : { ...node, mesh: newIndex.get(node.mesh) };
  });
  return { ...asset, meshes, nodes };
}

/** Converts one recipe of the copy form: the GLB bytes and what the summary line reports. */
function convertCopy(conversion, incomingDir) {
  const loaded = loadGlbSource(conversion, incomingDir);
  const path = loaded.path;
  const dropNames = conversion.dropMeshes ?? [];
  const asset = dropNames.length === 0 ? loaded.asset : dropMeshes(loaded.asset, dropNames, path);
  const problems = [];
  asset.meshes.forEach((mesh, m) => {
    mesh.primitives.forEach((primitive, p) => {
      if (primitive.normals === null) problems.push(`mesh ${m} "${mesh.name}" primitive ${p} has no normals`);
      if (primitive.colors !== null) problems.push(`mesh ${m} "${mesh.name}" primitive ${p} has vertex colours, which the copy does not keep`);
    });
  });
  if (problems.length > 0) throw new Error(problems.map((problem) => `${path}: ${problem}`).join('\n'));

  // Images that a material shows as its base colour (and as its normal map with keepNormalMaps), in the source's
  // order, with their new numbers.
  const keepNormals = conversion.keepNormalMaps === true;
  const shown = asset.materials.flatMap((material) => [material.baseColorImage, keepNormals ? material.normalImage : -1]);
  const kept = [...new Set(shown.filter((image) => image >= 0))].sort((a, b) => a - b);
  const newIndex = new Map(kept.map((image, index) => [image, index]));
  const fitted = kept.map((image) => fitImage(asset.images[image], conversion.maxTextureSize, `${path}: image ${image}`));
  const materials = asset.materials.map((material) => ({
    ...material,
    baseColorImage: material.baseColorImage < 0 ? -1 : newIndex.get(material.baseColorImage),
    normalImage: keepNormals && material.normalImage >= 0 ? newIndex.get(material.normalImage) : -1,
    emissiveImage: -1,
  }));
  const droppedTextures = asset.materials.reduce((sum, material) => sum + (material.normalImage >= 0 && !keepNormals ? 1 : 0) + (material.emissiveImage >= 0 ? 1 : 0), 0);
  let droppedUvPrimitives = 0;
  const meshes = asset.meshes.map((mesh) => ({
    name: mesh.name,
    primitives: mesh.primitives.map((primitive) => {
      const textured = primitive.material >= 0 && (materials[primitive.material].baseColorImage >= 0 || materials[primitive.material].normalImage >= 0);
      if (!textured && primitive.uvs !== null) droppedUvPrimitives++;
      return textured ? primitive : { ...primitive, uvs: null };
    }),
  }));
  // The weapon (section 15.2): the project's boxes as skinned primitives rigid to one joint, one material per part.
  let weaponTriangles = 0;
  let weaponReport = 'none';
  if (conversion.weapon !== undefined) {
    const { kind, joint, origin, turns } = conversion.weapon;
    const jointNodes = asset.nodes.flatMap((node, index) => (node.name === joint ? [index] : []));
    if (jointNodes.length !== 1) throw new Error(`${path}: weapon.joint "${joint}" matches ${jointNodes.length} nodes, it must match exactly one`);
    if (asset.skins.length !== 1) throw new Error(`${path}: a weapon needs exactly one skin, found ${asset.skins.length}`);
    const meshNode = asset.nodes.find((node) => node.mesh !== -1 && node.skin === 0);
    if (meshNode === undefined) throw new Error(`${path}: a weapon needs a node that shows a mesh with the skin`);
    const parts = weaponParts(kind, origin, turns);
    const primitives = weaponPrimitives(asset, { joint: jointNodes[0], parts }, materials.length);
    materials.push(...parts.map(weaponMaterial));
    const mesh = meshes[meshNode.mesh];
    meshes[meshNode.mesh] = { name: mesh.name, primitives: [...mesh.primitives, ...primitives] };
    weaponTriangles = triangleCount(primitives);
    weaponReport = `${kind}, ${weaponTriangles} triangles on joint "${joint}" in mesh "${mesh.name}"`;
  }
  const bytes = writeGltfAsset(
    { ...asset, meshes, materials, images: fitted.map(({ image }) => image), warnings: [] },
    { generator: GENERATOR, copyright: copyrightOf(conversion) },
  );
  const output = parseGlb(bytes);
  if (output.warnings.length > 0) throw new Error(`the output would make the reader warn: ${output.warnings.join('; ')}`);

  const textures = fitted.map(({ image, from, to }) => (from.width === to.width ? `${from.width}x${from.height} ${image.mimeType} kept` : `${from.width}x${from.height} halved to ${to.width}x${to.height}`));
  const triangles = triangleCount(asset.meshes.flatMap((mesh) => mesh.primitives)) + weaponTriangles;
  const summary =
    `${conversion.output}: ${triangles} triangles; ${materials.length} materials; ${asset.skins.length} skins; ${asset.animations.length} animations; ` +
    `dropped meshes: ${dropNames.length === 0 ? 'none' : dropNames.map((name) => JSON.stringify(name)).join(', ')}; ` +
    (conversion.weapon === undefined ? '' : `weapon: ${weaponReport}; `) +
    `base colour textures: ${textures.length === 0 ? 'none' : textures.join(', ')}; dropped ${asset.images.length - kept.length} images, ` +
    `${droppedTextures} normal and emissive textures, the texture coordinates of ${droppedUvPrimitives} untextured primitives; ` +
    `reader warnings of the source: ${asset.warnings.length === 0 ? 'none' : asset.warnings.join('; ')}; ${bytes.length} bytes; sha256 ${sha256(bytes)}`;
  return { bytes, summary };
}

// ---------------------------------------------------------------------------------------------
// Command line

function readOptions() {
  const { values } = parseArgs({
    strict: true,
    allowPositionals: false,
    options: {
      check: { type: 'boolean', default: false },
      only: { type: 'string' },
      recipes: { type: 'string', default: join(projectRoot, 'assets', 'conversions.json') },
      incoming: { type: 'string', default: join(projectRoot, 'assets', 'incoming') },
      assets: { type: 'string', default: join(projectRoot, 'public', 'assets') },
    },
  });
  const only = values.only === undefined ? null : values.only.split(',');
  return { check: values.check, only, recipesPath: resolve(values.recipes), incomingDir: resolve(values.incoming), assetsDir: resolve(values.assets) };
}

function readRecipes(path) {
  let json;
  try {
    json = JSON.parse(readFileSync(path, 'utf8'));
  } catch (error) {
    throw new Error(`${path}: ${error instanceof Error ? error.message : String(error)}`);
  }
  return parseRecipes(json, path);
}

/** One line per GLB or ledger field on disk that is not what the recipes give. */
function differences(results, assetsDir, ledgerPath) {
  const lines = [];
  for (const { conversion, bytes } of results) {
    const path = join(assetsDir, conversion.output);
    if (!existsSync(path)) lines.push(`${conversion.output}: missing`);
    else if (!readFileSync(path).equals(bytes)) {
      lines.push(`${conversion.output}: differs from the conversion (sha256 on disk ${sha256(readFileSync(path))}, converted ${sha256(bytes)})`);
    }
  }
  const ledger = readLedgerFile(ledgerPath);
  for (const { entry } of results) {
    const existing = ledger.assets.find((asset) => asset.id === entry.id);
    if (existing === undefined) {
      lines.push(`ledger.json: no entry "${entry.id}"`);
      continue;
    }
    for (const [key, value] of Object.entries(entry)) {
      if (existing[key] !== value) lines.push(`ledger.json: "${entry.id}".${key} is ${JSON.stringify(existing[key])}, the recipe gives ${JSON.stringify(value)}`);
    }
  }
  return lines;
}

function main() {
  const { check, only, recipesPath, incomingDir, assetsDir } = readOptions();
  const recipes = readRecipes(recipesPath);
  const unknown = (only ?? []).filter((id) => !recipes.some((conversion) => conversion.id === id));
  if (unknown.length > 0) throw new Error(`--only: no recipe with the id ${unknown.map((id) => JSON.stringify(id)).join(', ')}`);
  const conversions = only === null ? recipes : recipes.filter((conversion) => only.includes(conversion.id));
  // Everything is converted before anything is written, so a failing recipe leaves the files as they were.
  const results = conversions.map((conversion) => {
    try {
      const convertOne = isSoldierRecipe(conversion) ? convertSoldier : isCopyRecipe(conversion) ? convertCopy : convertObj;
      const { bytes, summary } = convertOne(conversion, incomingDir);
      return { conversion, bytes, summary, entry: ledgerEntry(conversion, sha256(bytes)) };
    } catch (error) {
      throw new Error(`${conversion.id}: ${error instanceof Error ? error.message : String(error)}`);
    }
  });
  const ledgerPath = join(assetsDir, 'ledger.json');

  if (check) {
    const lines = differences(results, assetsDir, ledgerPath);
    if (lines.length > 0) {
      for (const line of lines) console.error(line);
      console.error(`${LOG_PREFIX}: ${lines.length} difference(s) in ${assetsDir}`);
      process.exit(1);
    }
    console.log(`${LOG_PREFIX}: OK, ${results.length} models match their recipes in ${assetsDir}`);
    return;
  }

  for (const { conversion, bytes, summary } of results) {
    mkdirSync(dirname(join(assetsDir, conversion.output)), { recursive: true });
    writeFileSync(join(assetsDir, conversion.output), bytes);
    console.log(`${LOG_PREFIX}: ${summary}`);
  }
  updateLedgerFile(ledgerPath, results.map(({ entry }) => entry));
  console.log(`${LOG_PREFIX}: ledger entries written to ${ledgerPath}`);
}

try {
  main();
} catch (error) {
  console.error(`${LOG_PREFIX} failed: ${error instanceof Error ? error.message : String(error)}`);
  process.exit(1);
}
