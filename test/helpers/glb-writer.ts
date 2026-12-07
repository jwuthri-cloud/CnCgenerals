// A small glTF writer for tests: builds GLB bytes and .gltf JSON from an exact description, so that a
// test states its input. The JSON is kept as a plain, freely editable object (`builder.json`), so tests
// can also write invalid documents on purpose. No Node APIs: plain typed arrays, TextEncoder and btoa.

export const BYTE = 5120;
export const UNSIGNED_BYTE = 5121;
export const SHORT = 5122;
export const UNSIGNED_SHORT = 5123;
export const UNSIGNED_INT = 5125;
export const FLOAT = 5126;

const GLB_MAGIC = 0x46546c67;
export const CHUNK_JSON = 0x4e4f534a;
export const CHUNK_BIN = 0x004e4942;

const COMPONENT_BYTES: Readonly<Record<number, number>> = {
  [BYTE]: 1,
  [UNSIGNED_BYTE]: 1,
  [SHORT]: 2,
  [UNSIGNED_SHORT]: 2,
  [UNSIGNED_INT]: 4,
  [FLOAT]: 4,
};

const TYPE_COMPONENTS: Readonly<Record<string, number>> = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 };

/** Byte written into stride gaps and before an offset accessor, so that a reader that reads them shows it. */
const FILLER = 0xee;

export type AccessorSpec = {
  type: 'SCALAR' | 'VEC2' | 'VEC3' | 'VEC4' | 'MAT4';
  componentType: number;
  /** All numbers, element after element; integers are written as they are (normalized or not). */
  values: readonly number[];
  normalized?: boolean;
  /** Bytes from the start of one element to the next; gaps get filler bytes. Default: packed. */
  byteStride?: number;
  /** Filler bytes in the buffer view before the first element (the accessor's byteOffset). */
  byteOffset?: number;
};

export type GltfFiles = { json: Record<string, unknown>; files: Map<string, Uint8Array> };

function align4(length: number): number {
  return (length + 3) & ~3;
}

export function concatBytes(parts: readonly Uint8Array[]): Uint8Array {
  const out = new Uint8Array(parts.reduce((sum, part) => sum + part.length, 0));
  let offset = 0;
  for (const part of parts) {
    out.set(part, offset);
    offset += part.length;
  }
  return out;
}

function writeComponent(view: DataView, offset: number, componentType: number, value: number): void {
  switch (componentType) {
    case BYTE:
      return view.setInt8(offset, value);
    case UNSIGNED_BYTE:
      return view.setUint8(offset, value);
    case SHORT:
      return view.setInt16(offset, value, true);
    case UNSIGNED_SHORT:
      return view.setUint16(offset, value, true);
    case UNSIGNED_INT:
      return view.setUint32(offset, value, true);
    case FLOAT:
      return view.setFloat32(offset, value, true);
    default:
      throw new Error(`glb-writer: unknown component type ${componentType}`);
  }
}

/** The bytes of an accessor's elements, laid out as the spec describes. */
export function encodeAccessor(spec: AccessorSpec): Uint8Array {
  const components = TYPE_COMPONENTS[spec.type];
  const componentBytes = COMPONENT_BYTES[spec.componentType];
  if (spec.values.length % components !== 0) throw new Error('glb-writer: values do not fill whole elements');
  const count = spec.values.length / components;
  const elementBytes = components * componentBytes;
  const stride = spec.byteStride ?? elementBytes;
  const first = spec.byteOffset ?? 0;
  const out = new Uint8Array(first + stride * (count - 1) + elementBytes).fill(FILLER);
  const view = new DataView(out.buffer);
  spec.values.forEach((value, i) => {
    const element = Math.floor(i / components);
    writeComponent(view, first + element * stride + (i % components) * componentBytes, spec.componentType, value);
  });
  return out;
}

function base64(bytes: Uint8Array): string {
  let binary = '';
  for (let i = 0; i < bytes.length; i += 0x8000) binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(binary);
}

export function dataUri(mediaType: string, bytes: Uint8Array): string {
  return `data:${mediaType};base64,${base64(bytes)}`;
}

/** One GLB chunk: length, type, data padded to 4 bytes with `pad`. */
export function glbChunk(type: number, data: Uint8Array, pad: number): Uint8Array {
  const out = new Uint8Array(8 + align4(data.length)).fill(pad, 8 + data.length);
  const view = new DataView(out.buffer);
  view.setUint32(0, align4(data.length), true);
  view.setUint32(4, type, true);
  out.set(data, 8);
  return out;
}

/** A GLB file from ready chunks: the 12-byte header with the right total length, then the chunks. */
export function glbFromChunks(chunks: readonly Uint8Array[]): Uint8Array {
  const body = concatBytes(chunks);
  const header = new Uint8Array(12);
  const view = new DataView(header.buffer);
  view.setUint32(0, GLB_MAGIC, true);
  view.setUint32(4, 2, true);
  view.setUint32(8, 12 + body.length, true);
  return concatBytes([header, body]);
}

/** A GLB file from a JSON document and an optional binary chunk. */
export function encodeGlb(json: unknown, bin: Uint8Array | null): Uint8Array {
  const chunks = [glbChunk(CHUNK_JSON, new TextEncoder().encode(JSON.stringify(json)), 0x20)];
  if (bin !== null) chunks.push(glbChunk(CHUNK_BIN, bin, 0));
  return glbFromChunks(chunks);
}

/** Builds one document with one binary buffer. */
export class GltfBuilder {
  readonly json: Record<string, unknown> = { asset: { version: '2.0' } };
  #parts: Uint8Array[] = [];
  #length = 0;

  /** Adds an entry to a top-level list such as "nodes" and returns its index. */
  add(key: string, entry: unknown): number {
    const list = (this.json[key] ??= []) as unknown[];
    return list.push(entry) - 1;
  }

  /** Appends bytes to the buffer (at a 4-byte boundary) and adds a buffer view of them. */
  addBufferView(bytes: Uint8Array, byteStride?: number): number {
    const byteOffset = align4(this.#length);
    if (byteOffset > this.#length) this.#parts.push(new Uint8Array(byteOffset - this.#length));
    this.#parts.push(bytes);
    this.#length = byteOffset + bytes.length;
    const view: Record<string, number> = { buffer: 0, byteOffset, byteLength: bytes.length };
    if (byteStride !== undefined) view.byteStride = byteStride;
    return this.add('bufferViews', view);
  }

  /** Adds an accessor with its own buffer view. */
  addAccessor(spec: AccessorSpec): number {
    const view = this.addBufferView(encodeAccessor(spec), spec.byteStride);
    const accessor: Record<string, unknown> = {
      bufferView: view,
      componentType: spec.componentType,
      count: spec.values.length / TYPE_COMPONENTS[spec.type],
      type: spec.type,
    };
    if (spec.byteOffset !== undefined) accessor.byteOffset = spec.byteOffset;
    if (spec.normalized !== undefined) accessor.normalized = spec.normalized;
    return this.add('accessors', accessor);
  }

  /** Adds an image stored in the buffer. */
  addImage(bytes: Uint8Array, mimeType: string, name?: string): number {
    const image: Record<string, unknown> = { bufferView: this.addBufferView(bytes), mimeType };
    if (name !== undefined) image.name = name;
    return this.add('images', image);
  }

  binary(): Uint8Array {
    return concatBytes(this.#parts);
  }

  /** The JSON with a buffer list for the binary data, unless the test wrote its own. */
  #jsonWithBuffer(uri?: string): Record<string, unknown> {
    if (this.json.buffers !== undefined || this.#length === 0) return structuredClone(this.json);
    const buffer: Record<string, unknown> = { byteLength: this.#length };
    if (uri !== undefined) buffer.uri = uri;
    return { ...structuredClone(this.json), buffers: [buffer] };
  }

  toGlb(): Uint8Array {
    return encodeGlb(this.#jsonWithBuffer(), this.#length === 0 ? null : this.binary());
  }

  /** A .gltf document whose buffer is a data: URI, or a file `fileName` beside it. */
  toGltf(storage: 'data-uri' | { fileName: string }): GltfFiles {
    const files = new Map<string, Uint8Array>();
    if (storage === 'data-uri') {
      return { json: this.#jsonWithBuffer(dataUri('application/octet-stream', this.binary())), files };
    }
    files.set(storage.fileName, this.binary());
    return { json: this.#jsonWithBuffer(encodeURIComponent(storage.fileName)), files };
  }
}
