// Small binary glTF (GLB 2.0) writer for the demo model generator (tools/make-demo-models.mjs).
// The caller writes the glTF JSON document; the writer packs typed arrays and image bytes into one binary buffer,
// adds the buffer views and accessors, and frames both chunks. All numbers are written little-endian, so the
// output is the same on every machine.

const GLB_MAGIC = 0x46546c67; // "glTF"
const GLB_VERSION = 2;
const CHUNK_JSON = 0x4e4f534a; // "JSON"
const CHUNK_BIN = 0x004e4942; // "BIN\0"
const HEADER_BYTES = 12;
const CHUNK_HEADER_BYTES = 8;
const ALIGNMENT = 4;

const TARGET_VERTEX_DATA = 34962; // ARRAY_BUFFER
const TARGET_INDEX_DATA = 34963; // ELEMENT_ARRAY_BUFFER

/** glTF component type, byte size and DataView setter for each typed array. */
const COMPONENT_TYPES = new Map([
  [Int8Array, { code: 5120, bytes: 1, set: 'setInt8' }],
  [Uint8Array, { code: 5121, bytes: 1, set: 'setUint8' }],
  [Int16Array, { code: 5122, bytes: 2, set: 'setInt16' }],
  [Uint16Array, { code: 5123, bytes: 2, set: 'setUint16' }],
  [Uint32Array, { code: 5125, bytes: 4, set: 'setUint32' }],
  [Float32Array, { code: 5126, bytes: 4, set: 'setFloat32' }],
]);

const COMPONENTS_PER_ELEMENT = new Map([
  ['SCALAR', 1],
  ['VEC2', 2],
  ['VEC3', 3],
  ['VEC4', 4],
  ['MAT4', 16],
]);

function padTo(length, alignment) {
  return Math.ceil(length / alignment) * alignment;
}

/** @param {Int8Array | Uint8Array | Int16Array | Uint16Array | Uint32Array | Float32Array} array */
function littleEndianBytes(array, componentType) {
  const bytes = new Uint8Array(array.length * componentType.bytes);
  const view = new DataView(bytes.buffer);
  for (let i = 0; i < array.length; i++) view[componentType.set](i * componentType.bytes, array[i], true);
  return bytes;
}

/** Per-component minimum and maximum of an accessor's elements. */
function bounds(array, components) {
  const min = Array.from(array.subarray(0, components));
  const max = [...min];
  for (let i = components; i < array.length; i++) {
    const c = i % components;
    if (array[i] < min[c]) min[c] = array[i];
    if (array[i] > max[c]) max[c] = array[i];
  }
  return { min, max };
}

/**
 * Collects binary data for one GLB file.
 * @returns {{
 *   accessor(array: ArrayLike<number> & { length: number }, type: string, options?: { target?: 'vertex' | 'index', bounds?: boolean }): number,
 *   bufferView(bytes: Uint8Array): number,
 *   write(json: Record<string, unknown>): Uint8Array,
 * }}
 */
export function createGlbWriter() {
  /** @type {Uint8Array[]} */
  const pieces = [];
  let byteLength = 0;
  const bufferViews = [];
  const accessors = [];

  function addBufferView(bytes, target) {
    const padding = padTo(byteLength, ALIGNMENT) - byteLength;
    if (padding > 0) pieces.push(new Uint8Array(padding));
    const view = { buffer: 0, byteOffset: byteLength + padding, byteLength: bytes.length };
    if (target !== undefined) view.target = target;
    pieces.push(bytes);
    byteLength += padding + bytes.length;
    bufferViews.push(view);
    return bufferViews.length - 1;
  }

  return {
    /**
     * Adds an accessor over a new, tightly packed buffer view. `bounds` writes min and max (glTF requires them for
     * POSITION and for animation key times). Returns the accessor index.
     */
    accessor(array, type, { target, bounds: withBounds = false } = {}) {
      const componentType = COMPONENT_TYPES.get(array.constructor);
      if (componentType === undefined) throw new Error(`glb-writer: unsupported array type ${array.constructor.name}`);
      const components = COMPONENTS_PER_ELEMENT.get(type);
      if (components === undefined) throw new Error(`glb-writer: unknown accessor type ${type}`);
      if (array.length === 0 || array.length % components !== 0) {
        throw new Error(`glb-writer: ${array.length} numbers do not make whole ${type} elements`);
      }
      const viewTarget = target === 'vertex' ? TARGET_VERTEX_DATA : target === 'index' ? TARGET_INDEX_DATA : undefined;
      const accessor = {
        bufferView: addBufferView(littleEndianBytes(array, componentType), viewTarget),
        componentType: componentType.code,
        count: array.length / components,
        type,
      };
      if (withBounds) Object.assign(accessor, bounds(array, components));
      accessors.push(accessor);
      return accessors.length - 1;
    },

    /** Adds raw bytes (an image) as a buffer view without a target. Returns the buffer view index. */
    bufferView(bytes) {
      return addBufferView(bytes, undefined);
    },

    /** Returns the GLB file: `json` plus the buffer, buffer views and accessors collected so far. */
    write(json) {
      for (const key of ['buffers', 'bufferViews', 'accessors']) {
        if (key in json) throw new Error(`glb-writer: the document must not set "${key}"; the writer adds it`);
      }
      const binLength = padTo(byteLength, ALIGNMENT);
      const document = { ...json, buffers: [{ byteLength: binLength }], bufferViews, accessors };
      const jsonBytes = new TextEncoder().encode(JSON.stringify(document));
      const jsonLength = padTo(jsonBytes.length, ALIGNMENT);
      const total = HEADER_BYTES + CHUNK_HEADER_BYTES + jsonLength + CHUNK_HEADER_BYTES + binLength;

      const out = new Uint8Array(total);
      const view = new DataView(out.buffer);
      view.setUint32(0, GLB_MAGIC, true);
      view.setUint32(4, GLB_VERSION, true);
      view.setUint32(8, total, true);

      let offset = HEADER_BYTES;
      view.setUint32(offset, jsonLength, true);
      view.setUint32(offset + 4, CHUNK_JSON, true);
      offset += CHUNK_HEADER_BYTES;
      out.set(jsonBytes, offset);
      // The JSON chunk is padded with spaces, the binary chunk with zeros (GLB 2.0).
      out.fill(0x20, offset + jsonBytes.length, offset + jsonLength);
      offset += jsonLength;

      view.setUint32(offset, binLength, true);
      view.setUint32(offset + 4, CHUNK_BIN, true);
      offset += CHUNK_HEADER_BYTES;
      for (const piece of pieces) {
        out.set(piece, offset);
        offset += piece.length;
      }
      return out;
    },
  };
}
