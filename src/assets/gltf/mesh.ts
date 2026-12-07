// Meshes: triangle lists with the vertex attributes the game uses.

import {
  checkCount,
  checkFormat,
  describeAccessor,
  FLOAT,
  formats,
  readFloats,
  readUints,
  UNSIGNED_BYTE,
  UNSIGNED_INT,
  UNSIGNED_SHORT,
  type AccessorFormat,
  type AccessorInfo,
} from './accessor.ts';
import { addToTotal, list, warn, type ReadContext } from './context.ts';
import { GLTF_LIMITS } from './limits.ts';
import {
  asObject,
  fail,
  has,
  optionalArray,
  optionalIndex,
  optionalString,
  optionalUint,
  requiredIndex,
  requiredObject,
  type JsonObject,
} from './json.ts';
import type { GltfMesh, GltfPrimitive } from './types.ts';

const TRIANGLES = 4;

// Allowed formats per attribute, from the glTF 2.0 specification (section 3.7.2.1).
const POSITION_FORMATS = formats('VEC3', [[FLOAT, false]]);
const NORMAL_FORMATS = POSITION_FORMATS;
const UNSIGNED_NORMALIZED: [number, boolean][] = [
  [FLOAT, false],
  [UNSIGNED_BYTE, true],
  [UNSIGNED_SHORT, true],
];
const TEXCOORD_FORMATS = formats('VEC2', UNSIGNED_NORMALIZED);
const COLOR_FORMATS = [...formats('VEC3', UNSIGNED_NORMALIZED), ...formats('VEC4', UNSIGNED_NORMALIZED)];
const JOINTS_FORMATS = formats('VEC4', [
  [UNSIGNED_BYTE, false],
  [UNSIGNED_SHORT, false],
]);
const WEIGHTS_FORMATS = formats('VEC4', UNSIGNED_NORMALIZED);
const INDEX_FORMATS = formats('SCALAR', [
  [UNSIGNED_BYTE, false],
  [UNSIGNED_SHORT, false],
  [UNSIGNED_INT, false],
]);

const READ_ATTRIBUTES = new Set(['POSITION', 'NORMAL', 'TEXCOORD_0', 'COLOR_0', 'JOINTS_0', 'WEIGHTS_0']);

function warnDroppedAttributes(ctx: ReadContext, attributes: JsonObject): void {
  for (const name of Object.keys(attributes)) {
    if (READ_ATTRIBUTES.has(name)) continue;
    if (/^TEXCOORD_\d+$/.test(name)) warn(ctx, 'texture coordinate sets above 0 dropped (textures that use them are not shown)');
    else warn(ctx, `vertex attribute ${name} dropped`);
  }
}

/** The accessor of an attribute, checked for format and vertex count; null when the primitive has none. */
function attribute(
  ctx: ReadContext,
  attributes: JsonObject,
  name: string,
  where: string,
  allowed: readonly AccessorFormat[],
  vertexCount: number,
): AccessorInfo | null {
  if (!has(attributes, name)) return null;
  const index = requiredIndex(attributes, name, where, list(ctx, 'accessors').length, 'accessors');
  const info = describeAccessor(ctx, index);
  checkFormat(info, name, allowed);
  checkCount(info, name, vertexCount);
  return info;
}

function readNormals(ctx: ReadContext, info: AccessorInfo): Float32Array {
  const normals = readFloats(ctx, info);
  for (let v = 0; v < info.count; v++) {
    const i = v * 3;
    const length = Math.hypot(normals[i], normals[i + 1], normals[i + 2]);
    if (length === 0) fail(info.where, `(NORMAL) vertex ${v} has a zero normal`);
    normals[i] /= length;
    normals[i + 1] /= length;
    normals[i + 2] /= length;
  }
  return normals;
}

/** RGBA colours from 0 to 1. Float colours outside that range are clamped into it, with a warning. */
function readColors(ctx: ReadContext, info: AccessorInfo): Float32Array {
  const values = readFloats(ctx, info);
  let clamped = false;
  for (let i = 0; i < values.length; i++) {
    if (values[i] < 0 || values[i] > 1) {
      values[i] = Math.min(Math.max(values[i], 0), 1);
      clamped = true;
    }
  }
  if (clamped) warn(ctx, 'vertex colours (COLOR_0) outside 0 to 1 clamped');
  if (info.components === 4) return values;
  const colors = new Float32Array(info.count * 4);
  for (let v = 0; v < info.count; v++) {
    colors[v * 4] = values[v * 3];
    colors[v * 4 + 1] = values[v * 3 + 1];
    colors[v * 4 + 2] = values[v * 3 + 2];
    colors[v * 4 + 3] = 1;
  }
  return colors;
}

/** Weights scaled so that the four of each vertex sum to 1. */
function readWeights(ctx: ReadContext, info: AccessorInfo): Float32Array {
  const weights = readFloats(ctx, info);
  for (let v = 0; v < info.count; v++) {
    const i = v * 4;
    if (weights[i] < 0 || weights[i + 1] < 0 || weights[i + 2] < 0 || weights[i + 3] < 0) {
      fail(info.where, `(WEIGHTS_0) vertex ${v} has a negative weight`);
    }
    const sum = weights[i] + weights[i + 1] + weights[i + 2] + weights[i + 3];
    if (sum === 0) fail(info.where, `(WEIGHTS_0) vertex ${v} has four zero weights`);
    for (let k = 0; k < 4; k++) weights[i + k] /= sum;
  }
  return weights;
}

function readIndices(ctx: ReadContext, prim: JsonObject, where: string, vertexCount: number): Uint32Array {
  if (!has(prim, 'indices')) {
    if (vertexCount % 3 !== 0) fail(where, `has ${vertexCount} vertices and no indices; not a multiple of 3`);
    addToTotal(ctx, 'triangles', vertexCount / 3, GLTF_LIMITS.maxTriangles, where);
    return Uint32Array.from({ length: vertexCount }, (_, i) => i);
  }
  const info = describeAccessor(ctx, requiredIndex(prim, 'indices', where, list(ctx, 'accessors').length, 'accessors'));
  checkFormat(info, 'indices', INDEX_FORMATS);
  if (info.count % 3 !== 0) fail(info.where, `(indices) has ${info.count} elements; not a multiple of 3`);
  addToTotal(ctx, 'triangles', info.count / 3, GLTF_LIMITS.maxTriangles, info.where);
  const indices = readUints(ctx, info);
  for (let i = 0; i < indices.length; i++) {
    if (indices[i] >= vertexCount) fail(info.where, `(indices) element ${i} is ${indices[i]}, past the ${vertexCount} vertices`);
  }
  return indices;
}

function readPrimitive(ctx: ReadContext, prim: JsonObject, where: string, materialCount: number): GltfPrimitive {
  const mode = optionalUint(prim, 'mode', where, TRIANGLES);
  if (mode !== TRIANGLES) fail(`${where}.mode`, `is ${mode}; only triangle lists (4) are supported`);
  if (optionalArray(prim, 'targets', where).length > 0) warn(ctx, 'morph targets dropped');
  const attributes = requiredObject(prim, 'attributes', where);
  const attributesWhere = `${where}.attributes`;
  warnDroppedAttributes(ctx, attributes);

  const positionIndex = requiredIndex(attributes, 'POSITION', attributesWhere, list(ctx, 'accessors').length, 'accessors');
  const position = describeAccessor(ctx, positionIndex);
  checkFormat(position, 'POSITION', POSITION_FORMATS);
  const vertexCount = position.count;
  addToTotal(ctx, 'vertices', vertexCount, GLTF_LIMITS.maxVertices, position.where);

  const normal = attribute(ctx, attributes, 'NORMAL', attributesWhere, NORMAL_FORMATS, vertexCount);
  const uv = attribute(ctx, attributes, 'TEXCOORD_0', attributesWhere, TEXCOORD_FORMATS, vertexCount);
  const color = attribute(ctx, attributes, 'COLOR_0', attributesWhere, COLOR_FORMATS, vertexCount);
  const joints = attribute(ctx, attributes, 'JOINTS_0', attributesWhere, JOINTS_FORMATS, vertexCount);
  const weights = attribute(ctx, attributes, 'WEIGHTS_0', attributesWhere, WEIGHTS_FORMATS, vertexCount);
  if ((joints === null) !== (weights === null)) fail(attributesWhere, 'must have both JOINTS_0 and WEIGHTS_0, or neither');

  return {
    material: optionalIndex(prim, 'material', where, materialCount, 'materials'),
    positions: readFloats(ctx, position),
    normals: normal === null ? null : readNormals(ctx, normal),
    uvs: uv === null ? null : readFloats(ctx, uv),
    colors: color === null ? null : readColors(ctx, color),
    joints: joints === null ? null : Uint16Array.from(readUints(ctx, joints)),
    weights: weights === null ? null : readWeights(ctx, weights),
    indices: readIndices(ctx, prim, where, vertexCount),
  };
}

function readMesh(ctx: ReadContext, mesh: JsonObject, index: number, materialCount: number): GltfMesh {
  const where = `meshes[${index}]`;
  const primitives = optionalArray(mesh, 'primitives', where);
  if (primitives.length === 0) fail(where, 'has no primitives');
  return {
    name: optionalString(mesh, 'name', where, ''),
    primitives: primitives.map((prim, p) => {
      const primWhere = `${where}.primitives[${p}]`;
      return readPrimitive(ctx, asObject(prim, primWhere), primWhere, materialCount);
    }),
  };
}

export function readMeshes(ctx: ReadContext, materialCount: number): GltfMesh[] {
  return list(ctx, 'meshes').map((mesh, i) => readMesh(ctx, mesh, i, materialCount));
}
