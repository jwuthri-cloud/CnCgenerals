// Accessors: typed views of buffer data. Reading is in two steps so that callers can check a count
// against the limits before any memory is allocated: describeAccessor reads only the JSON, then
// readFloats / readUints check the bytes against the buffer view and copy them out.

import { bufferViewBytes, bufferViewInfo, list, type ReadContext } from './context.ts';
import { fail, has, optionalBoolean, optionalIndex, optionalUint, requiredString, requiredUint } from './json.ts';

export const BYTE = 5120;
export const UNSIGNED_BYTE = 5121;
export const SHORT = 5122;
export const UNSIGNED_SHORT = 5123;
export const UNSIGNED_INT = 5125;
export const FLOAT = 5126;

const COMPONENT_BYTES: ReadonlyMap<number, number> = new Map([
  [BYTE, 1],
  [UNSIGNED_BYTE, 1],
  [SHORT, 2],
  [UNSIGNED_SHORT, 2],
  [UNSIGNED_INT, 4],
  [FLOAT, 4],
]);

const COMPONENT_NAMES: ReadonlyMap<number, string> = new Map([
  [BYTE, 'BYTE'],
  [UNSIGNED_BYTE, 'UNSIGNED_BYTE'],
  [SHORT, 'SHORT'],
  [UNSIGNED_SHORT, 'UNSIGNED_SHORT'],
  [UNSIGNED_INT, 'UNSIGNED_INT'],
  [FLOAT, 'FLOAT'],
]);

const TYPE_COMPONENTS: ReadonlyMap<string, number> = new Map([
  ['SCALAR', 1],
  ['VEC2', 2],
  ['VEC3', 3],
  ['VEC4', 4],
  ['MAT2', 4],
  ['MAT3', 9],
  ['MAT4', 16],
]);

export type AccessorInfo = {
  readonly where: string;
  readonly count: number;
  readonly type: string;
  /** Numbers per element (3 for VEC3). */
  readonly components: number;
  readonly componentType: number;
  readonly normalized: boolean;
  /** Index into bufferViews, or -1 for an accessor of zeros. */
  readonly bufferView: number;
  readonly byteOffset: number;
};

/** One allowed combination of element type, component type and normalized flag. */
export type AccessorFormat = { readonly type: string; readonly componentType: number; readonly normalized: boolean };

export function formats(type: string, entries: readonly (readonly [number, boolean])[]): AccessorFormat[] {
  return entries.map(([componentType, normalized]) => ({ type, componentType, normalized }));
}

/** Reads and checks the JSON of accessor `index`. Touches no buffer data. */
export function describeAccessor(ctx: ReadContext, index: number): AccessorInfo {
  const where = `accessors[${index}]`;
  const accessor = list(ctx, 'accessors')[index];
  if (has(accessor, 'sparse')) fail(where, 'is a sparse accessor, which is not supported');
  const componentType = requiredUint(accessor, 'componentType', where);
  if (!COMPONENT_BYTES.has(componentType)) fail(`${where}.componentType`, `${componentType} is not a glTF component type`);
  const type = requiredString(accessor, 'type', where);
  const components = TYPE_COMPONENTS.get(type);
  if (components === undefined) fail(`${where}.type`, `${JSON.stringify(type)} is not a glTF accessor type`);
  const count = requiredUint(accessor, 'count', where);
  if (count < 1) fail(`${where}.count`, 'must be at least 1');
  return {
    where,
    count,
    type,
    components,
    componentType,
    normalized: optionalBoolean(accessor, 'normalized', where, false),
    bufferView: optionalIndex(accessor, 'bufferView', where, list(ctx, 'bufferViews').length, 'bufferViews'),
    byteOffset: optionalUint(accessor, 'byteOffset', where, 0),
  };
}

function formatName(format: AccessorFormat): string {
  return `${format.type} ${COMPONENT_NAMES.get(format.componentType)}${format.normalized ? ' normalized' : ''}`;
}

/** Throws unless the accessor has one of the allowed formats. `use` names its role ("POSITION"). */
export function checkFormat(info: AccessorInfo, use: string, allowed: readonly AccessorFormat[]): void {
  const ok = allowed.some(
    (format) =>
      format.type === info.type && format.componentType === info.componentType && format.normalized === info.normalized,
  );
  if (!ok) {
    fail(
      info.where,
      `(${use}) is ${formatName(info)}; allowed: ${allowed.map(formatName).join(', ')}`,
    );
  }
}

/** Throws unless the accessor has exactly `count` elements. */
export function checkCount(info: AccessorInfo, use: string, count: number): void {
  if (info.count !== count) fail(info.where, `(${use}) has ${info.count} elements, expected ${count}`);
}

type Layout = { data: DataView; first: number; stride: number; componentBytes: number };

/** Where the elements lie, after checking every byte of them against the buffer view and buffer. */
function locate(ctx: ReadContext, info: AccessorInfo): Layout {
  const componentBytes = COMPONENT_BYTES.get(info.componentType) as number;
  const elementBytes = componentBytes * info.components;
  const { byteLength, byteStride } = bufferViewInfo(ctx, info.bufferView);
  const stride = byteStride === 0 ? elementBytes : byteStride;
  if (stride < elementBytes) {
    fail(info.where, `has ${elementBytes}-byte elements, more than the byteStride ${stride} of bufferViews[${info.bufferView}]`);
  }
  const span = info.byteOffset + stride * (info.count - 1) + elementBytes;
  if (span > byteLength) {
    fail(info.where, `needs ${span} bytes of bufferViews[${info.bufferView}], which has ${byteLength}`);
  }
  const bytes = bufferViewBytes(ctx, info.bufferView);
  return {
    data: new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength),
    first: info.byteOffset,
    stride,
    componentBytes,
  };
}

function readComponent(data: DataView, offset: number, componentType: number): number {
  switch (componentType) {
    case BYTE:
      return data.getInt8(offset);
    case UNSIGNED_BYTE:
      return data.getUint8(offset);
    case SHORT:
      return data.getInt16(offset, true);
    case UNSIGNED_SHORT:
      return data.getUint16(offset, true);
    case UNSIGNED_INT:
      return data.getUint32(offset, true);
    default:
      return data.getFloat32(offset, true);
  }
}

/** The glTF rule for turning a normalized integer into a float. */
function normalize(value: number, componentType: number): number {
  switch (componentType) {
    case BYTE:
      return Math.max(value / 127, -1);
    case UNSIGNED_BYTE:
      return value / 255;
    case SHORT:
      return Math.max(value / 32767, -1);
    case UNSIGNED_SHORT:
      return value / 65535;
    default:
      throw new Error(`glTF: component type ${componentType} cannot be normalized`);
  }
}

/** Where the accessor's numbers lie; null for an accessor without a buffer view (all zeros). */
function layoutOf(ctx: ReadContext, info: AccessorInfo): Layout | null {
  return info.bufferView < 0 ? null : locate(ctx, info);
}

/** Calls `store(i, value)` for every number of the accessor, in order. */
function forEachComponent(info: AccessorInfo, layout: Layout | null, store: (i: number, value: number) => void): void {
  if (layout === null) return;
  const { data, first, stride, componentBytes } = layout;
  for (let element = 0; element < info.count; element++) {
    const start = first + element * stride;
    for (let c = 0; c < info.components; c++) {
      store(element * info.components + c, readComponent(data, start + c * componentBytes, info.componentType));
    }
  }
}

/** All numbers of the accessor as floats, normalized integers converted. Throws on a non-finite float. */
export function readFloats(ctx: ReadContext, info: AccessorInfo): Float32Array {
  const layout = layoutOf(ctx, info);
  const out = new Float32Array(info.count * info.components);
  const { componentType, normalized } = info;
  forEachComponent(info, layout, (i, value) => {
    if (componentType === FLOAT) {
      if (!Number.isFinite(value)) fail(info.where, `element ${Math.floor(i / info.components)} is not a finite number`);
      out[i] = value;
    } else {
      out[i] = normalized ? normalize(value, componentType) : value;
    }
  });
  return out;
}

/** All numbers of the accessor as they are stored. For unsigned integer formats that are not normalized. */
export function readUints(ctx: ReadContext, info: AccessorInfo): Uint32Array {
  const layout = layoutOf(ctx, info);
  const out = new Uint32Array(info.count * info.components);
  forEachComponent(info, layout, (i, value) => {
    out[i] = value;
  });
  return out;
}
