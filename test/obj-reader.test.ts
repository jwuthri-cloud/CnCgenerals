// OBJ and MTL reader (docs/spike/asset-spec.md, sections 11.2 and 11.6): every rule with exact values, and every
// error with its message, including each limit.
import { test } from 'node:test';
import assert from 'node:assert/strict';

type ObjTriangle = { positions: number[]; normals: (number | null)[]; material: string | null };
type ObjData = {
  positions: number[];
  normals: number[];
  triangles: ObjTriangle[];
  materialLibraries: string[];
  dropped: { textureCoordinates: number; zeroAreaTriangles: number };
};
type MtlMaterial = { name: string; diffuse: number[]; alpha: number };
type ObjReaderModule = {
  OBJ_LIMITS: { maxBytes: number; maxVertices: number; maxTriangles: number; maxMaterials: number };
  parseObj(text: string): ObjData;
  parseMtl(text: string): MtlMaterial[];
};

// The reader is plain JavaScript under tools/; load it by URL so that the type-check skips it.
const OBJ_READER_URL = new URL('../tools/lib/obj-reader.mjs', import.meta.url).href;
const { OBJ_LIMITS, parseObj, parseMtl } = (await import(OBJ_READER_URL)) as ObjReaderModule;

const lines = (...list: string[]): string => `${list.join('\n')}\n`;
/** Time budget for a 200,000-digit token: linear reading takes a few milliseconds, quadratic reading many seconds. */
const LONG_TOKEN_MILLISECONDS = 1000;
/** Three corners of a triangle in the x-z plane, and one normal. */
const TRIANGLE_VERTICES = ['v 0 0 0', 'v 1 0 0', 'v 0 0 1', 'vn 0 2 0'];

function corners(data: ObjData): number[][] {
  return data.triangles.map((triangle) => triangle.positions);
}

// ---------------------------------------------------------------------------------------------
// OBJ

test('parseObj reads positions, normals, triangles, material names and libraries', () => {
  const data = parseObj(
    lines(
      '# a comment',
      'mtllib model.mtl',
      'o Model',
      'g Group',
      's off',
      '',
      'v 1 2 3',
      'v -1.5 0.25 4e-1',
      'v 0 0 1',
      'vn 0 0 1',
      'f 1//1 2//1 3//1',
      'usemtl Paint',
      'f 3 2 1',
    ),
  );
  assert.deepEqual(data.positions, [1, 2, 3, -1.5, 0.25, 0.4, 0, 0, 1]);
  assert.deepEqual(data.normals, [0, 0, 1]);
  assert.deepEqual(data.triangles, [
    { positions: [0, 1, 2], normals: [0, 0, 0], material: null },
    { positions: [2, 1, 0], normals: [null, null, null], material: 'Paint' },
  ]);
  assert.deepEqual(data.materialLibraries, ['model.mtl']);
  assert.deepEqual(data.dropped, { textureCoordinates: 0, zeroAreaTriangles: 0 });
});

test('parseObj: a face with more than three corners is a fan from its first corner', () => {
  const data = parseObj(lines('v 0 0 0', 'v 1 0 0', 'v 1 0 1', 'v 0 0 1', 'v -1 0 1', 'f 1 2 3 4', 'f 1 2 3 4 5'));
  assert.deepEqual(corners(data), [
    [0, 1, 2],
    [0, 2, 3],
    [0, 1, 2],
    [0, 2, 3],
    [0, 3, 4],
  ]);
});

test('parseObj: negative indices count back from the last element read so far', () => {
  const data = parseObj(
    lines(...TRIANGLE_VERTICES, 'vt 0 0', 'f -3/-1/-1 -2/-1/-1 -1/-1/-1', 'v 0 1 0', 'v 1 1 0', 'v 0 1 1', 'vn 0 1 0', 'f -3//-1 -2//-2 -1//-1'),
  );
  assert.deepEqual(data.triangles, [
    { positions: [0, 1, 2], normals: [0, 0, 0], material: null },
    { positions: [3, 4, 5], normals: [1, 0, 1], material: null },
  ]);
});

test('parseObj: the four corner forms v, v/vt, v//vn and v/vt/vn', () => {
  const data = parseObj(lines(...TRIANGLE_VERTICES, 'vt 0 0', 'vt 1 0', 'vt 0 1', 'f 1 2 3', 'f 1/1 2/2 3/3', 'f 1//1 2//1 3//1', 'f 1/1/1 2/2/1 3/3/1'));
  assert.deepEqual(
    data.triangles.map((triangle) => triangle.normals),
    [
      [null, null, null],
      [null, null, null],
      [0, 0, 0],
      [0, 0, 0],
    ],
  );
  assert.deepEqual(corners(data), [
    [0, 1, 2],
    [0, 1, 2],
    [0, 1, 2],
    [0, 1, 2],
  ]);
});

test('parseObj: CRLF line ends read the same as LF', () => {
  const text = lines(...TRIANGLE_VERTICES, 'usemtl Paint', 'f 1//1 2//1 3//1');
  assert.deepEqual(parseObj(text.replaceAll('\n', '\r\n')), parseObj(text));
});

test('parseObj drops texture coordinates and zero-area triangles, and counts them', () => {
  const data = parseObj(
    lines(
      ...TRIANGLE_VERTICES,
      'v 2 0 0',
      'vt 0.5',
      'vt 0.5 0.5',
      'vt 0.5 0.5 0',
      // Corners 1, 2 and 4 lie on one line; corners 1, 1 and 3 repeat a point.
      'f 1 2 4',
      'f 1 1 3',
      'f 1 2 3',
    ),
  );
  assert.deepEqual(corners(data), [[0, 1, 2]]);
  assert.deepEqual(data.dropped, { textureCoordinates: 3, zeroAreaTriangles: 2 });
});

/** Asserts that parseObj throws exactly `message`. */
function assertObjError(text: string, message: string): void {
  assert.throws(() => parseObj(text), { message });
}

test('parseObj: an unknown keyword is an error that names the line and the keyword', () => {
  assertObjError(lines('v 0 0 0', '', 'curv 0 1 1 2'), 'OBJ line 3: unknown keyword "curv"');
  assertObjError(lines('l 1 2'), 'OBJ line 1: unknown keyword "l"');
});

test('parseObj: a line with a wrong number of values is an error', () => {
  assertObjError(lines('v 1 2'), 'OBJ line 1: "v" takes 3 values, got 2');
  assertObjError(lines('v 1 2 3 1'), 'OBJ line 1: "v" takes 3 values, got 4');
  assertObjError(lines('vn 0 1'), 'OBJ line 1: "vn" takes 3 values, got 2');
  assertObjError(lines('vt 0 0 0 0'), 'OBJ line 1: "vt" takes 1 to 3 values, got 4');
  assertObjError(lines('v 0 0 0', 'v 1 0 0', 'f 1 2'), 'OBJ line 3: "f" takes at least 3 values, got 2');
  assertObjError(lines('usemtl'), 'OBJ line 1: "usemtl" takes 1 values, got 0');
  assertObjError(lines('usemtl A B'), 'OBJ line 1: "usemtl" takes 1 values, got 2');
  assertObjError(lines('mtllib a.mtl b.mtl'), 'OBJ line 1: "mtllib" takes 1 values, got 2');
  assertObjError(lines('s'), 'OBJ line 1: "s" takes 1 values, got 0');
});

test('parseObj: numbers must be finite decimals', () => {
  assertObjError(lines('v 1 nan 2'), 'OBJ line 1: "nan" is not a finite number');
  assertObjError(lines('v 1 2 1e999'), 'OBJ line 1: "1e999" is not a finite number');
  assertObjError(lines('v Infinity 0 0'), 'OBJ line 1: "Infinity" is not a finite number');
  assertObjError(lines('vn 0x10 0 0'), 'OBJ line 1: "0x10" is not a finite number');
  assertObjError(lines('vt 0.5 abc'), 'OBJ line 1: "abc" is not a finite number');
});

test('parseObj: a position coordinate must fit a 32-bit float', () => {
  assertObjError(lines('v 0 1e39 0'), 'OBJ line 1: "1e39" is outside the range of a 32-bit float');
  assertObjError(lines('v -1e200 0 0'), 'OBJ line 1: "-1e200" is outside the range of a 32-bit float');
  // The largest 32-bit float is a valid coordinate.
  assert.deepEqual(parseObj(lines('v 3.4028234663852886e38 0 0')).positions, [3.4028234663852886e38, 0, 0]);
});

test('parseObj: a long number token fails fast and its message is cut', () => {
  // The digits are followed by a letter: an ambiguous number pattern would try every split of them before it fails.
  const token = `${'1'.repeat(200_000)}x`;
  const started = performance.now();
  assertObjError(lines(`v ${token} 0 0`), `OBJ line 1: "${'1'.repeat(40)}... (200001 characters)" is not a finite number`);
  assert.ok(performance.now() - started < LONG_TOKEN_MILLISECONDS, 'a long token must be read in linear time');
});

test('parseObj: a normal of length 0 is an error', () => {
  assertObjError(lines('vn 0 0 0'), 'OBJ line 1: a normal of length 0');
});

test('parseObj: an index of 0 or outside its list is an error', () => {
  const vertices = TRIANGLE_VERTICES.slice(0, 3);
  assertObjError(lines(...vertices, 'f 0 1 2'), 'OBJ line 4: position index 0: indices start at 1');
  assertObjError(lines(...vertices, 'f 1 2 4'), 'OBJ line 4: position index 4 is outside the 3 read so far');
  assertObjError(lines(...vertices, 'f 1 2 -4'), 'OBJ line 4: position index -4 is outside the 3 read so far');
  assertObjError(lines(...vertices, 'f 1//1 2//1 3//1'), 'OBJ line 4: normal index 1 is outside the 0 read so far');
  assertObjError(lines(...vertices, 'vt 0 0', 'f 1/2 2/1 3/1'), 'OBJ line 5: texture coordinate index 2 is outside the 1 read so far');
  // A negative index counts back from what was read before the face, not from the end of the file.
  assertObjError(lines('v 0 0 0', 'v 1 0 0', 'f -3 -2 -1', 'v 0 0 1'), 'OBJ line 3: position index -3 is outside the 2 read so far');
});

test('parseObj: a face corner of another form is an error', () => {
  const vertices = TRIANGLE_VERTICES.slice(0, 3);
  for (const corner of ['1/', '1//', '1/1/1/1', 'a', '1.5', '/1']) {
    assertObjError(lines(...vertices, `f ${corner} 2 3`), `OBJ line 4: face corner "${corner}" is not of the form v, v/vt, v//vn or v/vt/vn`);
  }
});

test('parseObj: a material library must be a plain file name', () => {
  for (const name of ['../model.mtl', 'sub/model.mtl', 'sub\\model.mtl', '..', '.', 'model\u0000.mtl', 'model\u007f.mtl']) {
    assertObjError(lines(`mtllib ${name}`), `OBJ line 1: material library ${JSON.stringify(name)} is not a plain file name`);
  }
});

test('parseObj: the limits', () => {
  assert.deepEqual(OBJ_LIMITS, { maxBytes: 16 * 1024 * 1024, maxVertices: 2_000_000, maxTriangles: 2_000_000, maxMaterials: 256 });
  assertObjError(`#${' '.repeat(OBJ_LIMITS.maxBytes)}`, `OBJ: the text is larger than ${OBJ_LIMITS.maxBytes} bytes`);
  // Two UTF-8 bytes per character: the byte count is over the limit, the character count is not.
  assertObjError(`#${'é'.repeat(OBJ_LIMITS.maxBytes / 2)}`, `OBJ: the text is larger than ${OBJ_LIMITS.maxBytes} bytes`);
  assertObjError('v 0 0 0\n'.repeat(OBJ_LIMITS.maxVertices + 1), `OBJ line ${OBJ_LIMITS.maxVertices + 1}: more than ${OBJ_LIMITS.maxVertices} vertices`);
  // One fan of maxTriangles + 1 triangles: the count is checked before the corners are read.
  assertObjError(lines('v 0 0 0', `f${' 1'.repeat(OBJ_LIMITS.maxTriangles + 3)}`), `OBJ line 2: more than ${OBJ_LIMITS.maxTriangles} triangles`);
});

// ---------------------------------------------------------------------------------------------
// MTL

test('parseMtl reads name, diffuse colour and alpha in file order; other values are read and ignored', () => {
  const materials = parseMtl(
    lines(
      '# Blender MTL File',
      'newmtl Paint',
      'Ns 225.000000',
      'Ka 1.000000 1.000000 1.000000',
      'Kd 0.8 0.2 0.1',
      'Ks 0.5 0.5 0.5',
      'Ke 0 0 0',
      'Ni 1.45',
      'd 0.5',
      'illum 2',
      '',
      'newmtl Dark',
      'Kd 0 0 0',
    ).replaceAll('\n', '\r\n'),
  );
  assert.deepEqual(materials, [
    { name: 'Paint', diffuse: [0.8, 0.2, 0.1], alpha: 0.5 },
    { name: 'Dark', diffuse: [0, 0, 0], alpha: 1 },
  ]);
});

function assertMtlError(text: string, message: string): void {
  assert.throws(() => parseMtl(text), { message });
}

test('parseMtl: a texture line is an error', () => {
  for (const keyword of ['map_Kd', 'map_Bump', 'bump', 'disp', 'decal', 'refl']) {
    assertMtlError(lines('newmtl Paint', 'Kd 1 1 1', `${keyword} paint.png`), `MTL line 3: textures are not supported ("${keyword}")`);
  }
});

test('parseMtl: an unknown keyword, a repeated material and a missing Kd are errors', () => {
  assertMtlError(lines('newmtl Paint', 'Kd 1 1 1', 'Tr 0.5'), 'MTL line 3: unknown keyword "Tr"');
  assertMtlError(lines('newmtl Paint', 'Kd 1 1 1', 'newmtl Paint', 'Kd 0 0 0'), 'MTL line 3: material "Paint" appears twice');
  assertMtlError(lines('newmtl Paint', 'Kd 1 1 1', 'newmtl Dark', 'd 1'), 'MTL line 3: material "Dark" has no "Kd"');
  assertMtlError(lines('newmtl Paint', 'Kd 1 1 1', 'Kd 0 0 0'), 'MTL line 3: material "Paint" has a second "Kd"');
  assertMtlError(lines('newmtl Paint', 'Kd 1 1 1', 'd 1', 'd 1'), 'MTL line 4: material "Paint" has a second "d"');
  assertMtlError(lines('Kd 1 1 1'), 'MTL line 1: "Kd" before the first "newmtl"');
});

test('parseMtl: Kd and d take finite numbers from 0 to 1', () => {
  assertMtlError(lines('newmtl Paint', 'Kd 1 1.5 1'), 'MTL line 2: 1.5 is outside 0 to 1');
  assertMtlError(lines('newmtl Paint', 'Kd -0.1 1 1'), 'MTL line 2: -0.1 is outside 0 to 1');
  assertMtlError(lines('newmtl Paint', 'Kd 1 1 nan'), 'MTL line 2: "nan" is not a finite number');
  assertMtlError(lines('newmtl Paint', 'Kd 1 1 1', 'd 2'), 'MTL line 3: 2 is outside 0 to 1');
  assertMtlError(lines('newmtl Paint', 'Kd 1 1'), 'MTL line 2: "Kd" takes 3 values, got 2');
  assertMtlError(lines('newmtl Paint', 'Kd 1 1 1', 'Ns'), 'MTL line 3: "Ns" takes 1 values, got 0');
  assertMtlError(lines('newmtl'), 'MTL line 1: "newmtl" takes 1 values, got 0');
});

test('parseMtl: the limits', () => {
  assertMtlError(`#${' '.repeat(OBJ_LIMITS.maxBytes)}`, `MTL: the text is larger than ${OBJ_LIMITS.maxBytes} bytes`);
  const material = (index: number): string => `newmtl M${index}\nKd 1 1 1\n`;
  const atLimit = Array.from({ length: OBJ_LIMITS.maxMaterials }, (_, index) => material(index)).join('');
  assert.equal(parseMtl(atLimit).length, OBJ_LIMITS.maxMaterials);
  const overLine = OBJ_LIMITS.maxMaterials * 2 + 1;
  assertMtlError(atLimit + material(OBJ_LIMITS.maxMaterials), `MTL line ${overLine}: more than ${OBJ_LIMITS.maxMaterials} materials`);
});
