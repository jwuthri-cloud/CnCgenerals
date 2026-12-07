// Geometry of the match ground (play-spec section 11 "Terrain"): the drawn ground follows Heightfield.heightAt, which
// places units, rings, markers, picking and the camera.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createHeightfield } from '../src/play/heightfield.ts';
import { groundGeometry } from '../src/render/match/ground-geometry.ts';
import { mapRender } from './helpers/snapshots.ts';

const SIDE = 16;
// Rough ground: neighbouring tiles differ by up to 250 height steps (25 world units).
const HEIGHTS = Array.from({ length: SIDE * SIDE }, (_, i) => (i * 97 + ((i * i) % 13) * 31) % 251);
const ground = createHeightfield(mapRender(SIDE, SIDE, HEIGHTS, 0));
const geometry = groundGeometry(ground);
const FLOAT32_TOLERANCE = 1e-4;

function vertex(v: number): [number, number, number] {
  return [geometry.positions[v * 3], geometry.positions[v * 3 + 1], geometry.positions[v * 3 + 2]];
}

/** The tile's corner twist |h00 + h11 - h10 - h01|: twice the most a two-triangle split can differ from bilinear. */
function twist(tileX: number, tileY: number): number {
  const columns = SIDE + 1;
  const c = tileY * columns + tileX;
  return Math.abs(ground.corners[c] + ground.corners[c + columns + 1] - ground.corners[c + 1] - ground.corners[c + columns]);
}

/** Height of the drawn mesh at (x, z): the triangle of the tile that holds the point, interpolated. */
function meshHeightAt(x: number, z: number): number {
  const tile = Math.min(Math.floor(z), SIDE - 1) * SIDE + Math.min(Math.floor(x), SIDE - 1);
  for (let t = tile * 4; t < tile * 4 + 4; t++) {
    const [a, b, c] = [0, 1, 2].map((corner) => vertex(geometry.indices[t * 3 + corner]));
    const det = (b[0] - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (b[2] - a[2]);
    const wb = ((x - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (z - a[2])) / det;
    const wc = ((b[0] - a[0]) * (z - a[2]) - (x - a[0]) * (b[2] - a[2])) / det;
    const wa = 1 - wb - wc;
    if (wa >= -1e-9 && wb >= -1e-9 && wc >= -1e-9) return wa * a[1] + wb * b[1] + wc * c[1];
  }
  throw new Error(`no triangle of tile ${tile} holds (${x}, ${z})`);
}

test('a vertex per tile corner and per tile centre, four triangles per tile', () => {
  assert.equal(geometry.positions.length, ((SIDE + 1) ** 2 + SIDE * SIDE) * 3);
  assert.equal(geometry.normals.length, geometry.positions.length);
  assert.equal(geometry.uvs.length, (geometry.positions.length / 3) * 2);
  assert.equal(geometry.indices.length, SIDE * SIDE * 4 * 3);
});

test('every vertex lies on heightAt, and its uv is (x / width, z / height)', () => {
  for (let v = 0; v < geometry.positions.length / 3; v++) {
    const [x, y, z] = vertex(v);
    assert.ok(Math.abs(y - ground.heightAt(x, z)) < FLOAT32_TOLERANCE, `vertex ${v} at (${x}, ${z})`);
    assert.ok(Math.abs(geometry.uvs[v * 2] - x / SIDE) < 1e-6 && Math.abs(geometry.uvs[v * 2 + 1] - z / SIDE) < 1e-6);
  }
});

test('inside a tile the mesh differs from heightAt by at most a sixteenth of the corner twist; on edges not at all', () => {
  let largestShare = 0;
  for (let tileY = 0; tileY < SIDE; tileY++) {
    for (let tileX = 0; tileX < SIDE; tileX++) {
      for (let i = 0; i <= 8; i++) {
        for (let j = 0; j <= 8; j++) {
          const x = tileX + i / 8;
          const z = tileY + j / 8;
          const gap = Math.abs(meshHeightAt(x, z) - ground.heightAt(x, z));
          const limit = i === 0 || i === 8 || j === 0 || j === 8 ? 0 : twist(tileX, tileY) / 16;
          assert.ok(gap <= limit + FLOAT32_TOLERANCE, `(${x}, ${z}): gap ${gap}, limit ${limit}`);
          if (twist(tileX, tileY) > 0) largestShare = Math.max(largestShare, gap / twist(tileX, tileY));
        }
      }
    }
  }
  assert.ok(largestShare > 0.05, 'the samples reach the largest gap of a fan (1/16 of the twist)');
});

test('normals are unit length and point up; every triangle faces up like the corner order v00, v10, v11', () => {
  for (let v = 0; v < geometry.normals.length / 3; v++) {
    const [nx, ny, nz] = [geometry.normals[v * 3], geometry.normals[v * 3 + 1], geometry.normals[v * 3 + 2]];
    assert.ok(Math.abs(Math.hypot(nx, ny, nz) - 1) < 1e-5 && ny > 0, `normal ${v}`);
  }
  for (let t = 0; t < geometry.indices.length / 3; t++) {
    const [a, b, c] = [0, 1, 2].map((corner) => vertex(geometry.indices[t * 3 + corner]));
    const crossY = (b[0] - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (b[2] - a[2]);
    assert.ok(crossY > 0, `triangle ${t}`);
  }
});

test('a wrong number of corner heights throws', () => {
  assert.throws(() => groundGeometry({ width: 2, height: 2, corners: new Float32Array(8) }), /expected 9 corner heights, got 8/);
});
