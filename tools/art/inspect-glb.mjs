// Prints what the game's own glTF reader sees in a .glb: triangles, bounds (glTF axes, at the root scale),
// node names, materials and images. Treat the input as untrusted: parseGlb enforces the reader's limits.
// Usage: node tools/art/inspect-glb.mjs FILE.glb
import { readFileSync } from 'node:fs';
import { flattenStatic, parseGlb } from '../../src/assets/gltf/index.ts';

const file = process.argv[2];
if (!file) throw new Error('usage: node tools/art/inspect-glb.mjs FILE.glb');
const bytes = readFileSync(file);
const asset = parseGlb(new Uint8Array(bytes.buffer, bytes.byteOffset, bytes.byteLength));

const parts = flattenStatic(asset, []); // one body part, in model space
let triangles = 0;
const lo = [Infinity, Infinity, Infinity];
const hi = [-Infinity, -Infinity, -Infinity];
for (const part of parts) {
  for (const prim of part.primitives) {
    triangles += prim.indices.length / 3;
    const p = prim.positions;
    for (let i = 0; i < p.length; i += 3) {
      for (let a = 0; a < 3; a++) {
        lo[a] = Math.min(lo[a], p[i + a]);
        hi[a] = Math.max(hi[a], p[i + a]);
      }
    }
  }
}
const r = (v) => v.map((x) => +x.toFixed(3));
console.log(JSON.stringify({
  file,
  bytes: bytes.byteLength,
  triangles,
  boundsMin: r(lo),
  boundsMax: r(hi),
  size: r(hi.map((h, i) => h - lo[i])),
  nodes: asset.nodes.map((n) => (n.parent >= 0 ? asset.nodes[n.parent].name + '/' : '') + n.name),
  materials: asset.materials.map((m) => ({
    name: m.name,
    baseColor: r(m.baseColor),
    baseColorImage: m.baseColorImage,
    normalImage: m.normalImage,
    metallic: m.metallic,
    roughness: m.roughness,
  })),
  images: asset.images.map((im) => ({ mimeType: im.mimeType, bytes: im.bytes?.byteLength })),
  animations: asset.animations.length,
  warnings: asset.warnings,
}, null, 1));
